#!/usr/bin/env python3
"""
zero_token_bridge_miner.py -- Zero-AI-token, purely algorithmic cross-domain bridge miner
for a Memgraph mathematical knowledge graph (public, self-contained edition).

Guarantees
- ZERO LLM / AI API calls: every score is a closed-form graph or lexical statistic.
- ZERO Neo4j: talks to Memgraph over Bolt through the native `pymgclient` driver (`mgclient`).
- 100% READ-ONLY: every Cypher statement passes through `ReadOnlyCursor`, which rejects any
  statement containing a write / admin keyword before it is sent.
- ZERO eval / exec / pickle; parameterised Cypher; label names checked against whitelists.
- Resumable: SQLite store (WAL) + append-only JSONL + auto-refreshed Markdown report.

Four complementary discovery engines (one cycle runs all four):
  1. AA_RA_2HOP   Adamic-Adar + Resource-Allocation 2-hop rare-hub bridges.
  2. PPR_WALK     Local 2-3 hop Personalized PageRank (alpha = 0.25) on an extracted ego-graph.
  3. CROSS_PROVER Theorems already proved in Isabelle / Coq / Mizar / HOL Light / Flyspeck / Agda
                  that share a low-degree hub with an open problem / conjecture / Lean 4
                  declaration but have no direct edge to it.
  4. TFIDF_RARE   IDF-weighted rare-concept overlap between open problems and distant
                  papers / monographs / theorems, emitted only if Memgraph has NO direct edge.

Every emitted bridge is a *hypothesis* (epistemic Tier 3: a candidate link with a numeric
score), never a proof.

Usage
    python src/zero_token_bridge_miner.py --host 127.0.0.1 --port 7687 --max-cycles 4
"""

from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import math
import os
import re
import signal
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

import mgclient

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent

CONTAINER_RELS = ("BELONGS_TO_CORPUS", "IN_CORPUS", "LOCATED_IN", "IN_COLLECTION")
MAX_BRIDGE_HUB_DEGREE = 1200  # ultra-generic hubs make bridges trivial; skip them
SEED_LABELS = ("OpenProblem", "FormalConjecture", "LeftToSolveProblem", "InformalTheorem")
TARGET_LABELS = (
    "FormalTheorem", "FormalPaper", "MathematicalMonograph", "InformalTheorem", "ProofModule",
    "OpenProblem", "FormalConjecture", "Lean4Declaration", "IsabelleTheorem", "CoqTheorem",
    "MizarTheorem", "HOLLightTheorem",
)
PROVER_LABELS = ("IsabelleTheorem", "CoqTheorem", "MizarTheorem", "HOLLightTheorem", "FlyspeckTheorem", "AgdaTheorem")
LEXICAL_TARGET_LABELS = ("FormalPaper", "MathematicalMonograph", "InformalTheorem", "Lean4Declaration")

STOPWORDS = frozenset("""
the and for that with from this have are was were been not but all any can may one two three every each
some such there exists exist let given where when then than into over under between within without about
which whose their these those only also more most other same different number numbers integer integers
positive negative real complex natural set sets function functions theorem lemma conjecture problem open
proof prove proved show shown true false value values case cases form using used based via new first
second large small finite infinite sequence sequences series bound bounds upper lower order size length
degree count sum product does find determine whether defined define satisfies satisfying holds hold equal
equals less greater least best known unknown paper book chapter section page math mathematics mathematical
theory study analysis introduction notes part vol volume edition university press springer arxiv oeis lean
mathlib formal statement main prop type nat int rat finset
""".split())

TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_\-]{3,32}")
WRITE_KEYWORDS = re.compile(
    r"(?i)\b(CREATE|MERGE|SET|DELETE|DETACH|REMOVE|DROP|LOAD|CALL|FOREACH|FREE|STORAGE|TRIGGER|INDEX|CONSTRAINT|"
    r"STREAM|SNAPSHOT|DUMP|REPLICA|LOCK|UNLOCK|USER|ROLE|GRANT|REVOKE|DENY)\b"
)
RUNNING = True


class ReadOnlyCursor:
    """Thin wrapper that refuses to send anything that is not a pure read query."""

    def __init__(self, conn: mgclient.Connection) -> None:
        self._cur = conn.cursor()

    def execute(self, cypher: str, params: dict[str, Any] | None = None) -> None:
        if WRITE_KEYWORDS.search(cypher):
            raise PermissionError("ReadOnlyCursor: write/admin keyword rejected")
        self._cur.execute(cypher, params or {})

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self._cur.fetchall()

    def fetchone(self) -> tuple[Any, ...] | None:
        return self._cur.fetchone()


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Paths:
    def __init__(self, out_dir: Path) -> None:
        self.out = out_dir
        self.db = out_dir / "bridges.sqlite"
        self.jsonl = out_dir / "discovered_bridges.jsonl"
        self.status = out_dir / "status.json"
        self.report = out_dir / "BRIDGE_REPORT.md"
        self.log = out_dir / "miner.log"


PATHS: Paths = Paths(REPO_ROOT / "miner_output")


def log(msg: str) -> None:
    line = f"[{utc_now()}] {msg}"
    print(line, flush=True)
    try:
        PATHS.out.mkdir(parents=True, exist_ok=True)
        with PATHS.log.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def _handle_signal(signum: int, _frame: Any) -> None:
    global RUNNING
    RUNNING = False
    log(f"Received signal {signum}; finishing current step cleanly before exit.")


def node_title(props: dict[str, Any], labels: list[str] | set[str], mg_id: int) -> str:
    for k in ("name", "title", "id", "problem_id", "decl_name", "module_name", "slug", "label"):
        val = props.get(k)
        if val and isinstance(val, str) and val.strip():
            return val.strip()[:140]
    lbl = ":".join(sorted(labels)) if labels else "Node"
    return f"{lbl}#{mg_id}"


def node_domain(props: dict[str, Any], labels: list[str] | set[str]) -> str:
    for k in ("domain", "msc2020", "msc", "category", "corpus", "prover", "assistant"):
        val = props.get(k)
        if val and isinstance(val, str) and val.strip():
            return val.strip()[:80]
    lbls = sorted(labels) if labels else []
    return ":".join(lbls[:2]) if lbls else "Unknown"


def node_text(props: dict[str, Any]) -> str:
    parts: list[str] = []
    for k in ("name", "title", "domain", "msc2020", "statement", "formulation", "description", "abstract",
              "summary", "tags", "keywords", "id"):
        v = props.get(k)
        if isinstance(v, str) and v.strip():
            parts.append(v[:600])
        elif isinstance(v, list):
            parts.append(" ".join(str(x) for x in v[:15]))
    return " ".join(parts)


def extract_terms(text: str) -> list[str]:
    out: list[str] = []
    for tok in TOKEN_RE.findall(text):
        t = tok.lower().strip("_-")
        if len(t) < 4 or t in STOPWORDS or t.isdigit():
            continue
        out.append(t)
    return out


class BridgeStore:
    def __init__(self, paths: Paths) -> None:
        paths.out.mkdir(parents=True, exist_ok=True)
        self.paths = paths
        self.conn = sqlite3.connect(str(paths.db))
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS bridges (
                bridge_key TEXT PRIMARY KEY, engine TEXT NOT NULL,
                src_mg_id INTEGER NOT NULL, src_label TEXT NOT NULL, src_title TEXT NOT NULL, src_domain TEXT NOT NULL,
                dst_mg_id INTEGER NOT NULL, dst_label TEXT NOT NULL, dst_title TEXT NOT NULL, dst_domain TEXT NOT NULL,
                score REAL NOT NULL, hop_count INTEGER NOT NULL, via_summary TEXT NOT NULL,
                evidence_json TEXT NOT NULL, discovered_utc TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_bridges_score ON bridges(score DESC);
            CREATE INDEX IF NOT EXISTS idx_bridges_engine_score ON bridges(engine, score DESC);
            CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT NOT NULL);
            """
        )
        self.conn.commit()

    def get_state(self, key: str, default: str = "0") -> str:
        row = self.conn.execute("SELECT v FROM state WHERE k = ?", (key,)).fetchone()
        return row[0] if row else default

    def set_state(self, key: str, val: str) -> None:
        self.conn.execute("INSERT OR REPLACE INTO state (k, v) VALUES (?, ?)", (key, val))
        self.conn.commit()

    def upsert_bridges(self, rows: list[dict[str, Any]]) -> int:
        inserted = 0
        new_records: list[dict[str, Any]] = []
        cur = self.conn.cursor()
        for r in rows:
            bkey = hashlib.sha256(f"{r['engine']}|{r['src_mg_id']}|{r['dst_mg_id']}".encode()).hexdigest()[:24]
            ev = json.dumps(r["evidence"], ensure_ascii=False)[:1500]
            existing = cur.execute("SELECT score FROM bridges WHERE bridge_key = ?", (bkey,)).fetchone()
            if existing is None:
                cur.execute(
                    "INSERT INTO bridges VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (bkey, r["engine"], r["src_mg_id"], r["src_label"], r["src_title"], r["src_domain"],
                     r["dst_mg_id"], r["dst_label"], r["dst_title"], r["dst_domain"], float(r["score"]),
                     int(r["hop_count"]), r["via_summary"][:400], ev, r["discovered_utc"]),
                )
                inserted += 1
                new_records.append(dict(r, bridge_key=bkey))
            elif float(r["score"]) > float(existing[0]) + 1e-6:
                cur.execute(
                    "UPDATE bridges SET score = ?, via_summary = ?, evidence_json = ?, discovered_utc = ? WHERE bridge_key = ?",
                    (float(r["score"]), r["via_summary"][:400], ev, r["discovered_utc"], bkey),
                )
        self.conn.commit()
        if new_records:
            with self.paths.jsonl.open("a", encoding="utf-8") as fh:
                for rec in new_records:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return inserted

    def counts_by_engine(self) -> dict[str, int]:
        return {k: int(v) for k, v in self.conn.execute("SELECT engine, COUNT(*) FROM bridges GROUP BY engine")}

    def total_bridges(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) FROM bridges").fetchone()[0])

    def top_bridges(self, engine: str, limit: int) -> list[tuple[Any, ...]]:
        return self.conn.execute(
            "SELECT src_label, src_title, src_domain, dst_label, dst_title, dst_domain, score, hop_count, via_summary "
            "FROM bridges WHERE engine = ? ORDER BY score DESC LIMIT ?",
            (engine, limit),
        ).fetchall()

    def close(self) -> None:
        self.conn.close()


def mg_connect(host: str, port: int) -> mgclient.Connection:
    conn = mgclient.connect(host=host, port=port)
    conn.autocommit = True
    return conn


def label_count(cur: ReadOnlyCursor, label: str) -> int:
    if label not in SEED_LABELS:
        raise ValueError(f"Disallowed label: {label}")
    cur.execute(f"MATCH (n:{label}) RETURN count(n)")
    row = cur.fetchone()
    return int(row[0]) if row else 0


def fetch_seed_batch(cur: ReadOnlyCursor, label: str, offset: int, limit: int) -> list[tuple[int, list[str], dict[str, Any]]]:
    if label not in SEED_LABELS:
        raise ValueError(f"Disallowed label: {label}")
    cur.execute(f"MATCH (n:{label}) RETURN id(n), labels(n), properties(n) SKIP $off LIMIT $lim",
                {"off": int(offset), "lim": int(limit)})
    return [(int(nid), sorted(lbls), dict(props or {})) for nid, lbls, props in cur.fetchall()]


def engine_aa_ra_2hop(cur: ReadOnlyCursor, seeds: list[tuple[int, list[str], dict[str, Any]]],
                      max_per_seed: int = 8) -> list[dict[str, Any]]:
    """Engine 1: Adamic-Adar (1/log deg) + Resource-Allocation (1/deg) over rare 2-hop hubs."""
    results: list[dict[str, Any]] = []
    now = utc_now()
    for sid, slbls, sprops in seeds:
        stitle, sdom, slbl_str = node_title(sprops, slbls, sid), node_domain(sprops, slbls), ":".join(slbls[:2])
        cur.execute(
            """
            MATCH (s)-[r1]-(h)
            WHERE id(s) = $sid AND NOT type(r1) IN $container
            WITH h, type(r1) AS r1t, degree(h) AS deg
            WHERE deg >= 2 AND deg <= $max_deg
            RETURN id(h), labels(h), properties(h), r1t, deg
            ORDER BY deg ASC LIMIT 28
            """,
            {"sid": sid, "max_deg": MAX_BRIDGE_HUB_DEGREE, "container": list(CONTAINER_RELS)},
        )
        hubs = cur.fetchall()
        if not hubs:
            continue
        cur.execute("MATCH (s)--(nbr) WHERE id(s) = $sid RETURN id(nbr) LIMIT 400", {"sid": sid})
        direct = {int(r[0]) for r in cur.fetchall()} | {sid}

        cand_aa: dict[int, float] = collections.defaultdict(float)
        cand_ra: dict[int, float] = collections.defaultdict(float)
        cand_vias: dict[int, list[str]] = collections.defaultdict(list)
        cand_meta: dict[int, tuple[list[str], dict[str, Any]]] = {}
        for hid, hlbls, hprops, r1t, deg in hubs:
            hid, deg = int(hid), max(2, int(deg))
            htitle = node_title(hprops or {}, hlbls, hid)
            aa_w, ra_w = 1.0 / math.log(2.0 + deg), 1.0 / float(deg)
            cur.execute(
                """
                MATCH (h)-[r2]-(t)
                WHERE id(h) = $hid AND id(t) <> $sid AND NOT type(r2) IN $container
                RETURN id(t), labels(t), properties(t), type(r2) LIMIT 35
                """,
                {"hid": hid, "sid": sid, "container": list(CONTAINER_RELS)},
            )
            for tid, tlbls, tprops, r2t in cur.fetchall():
                tid = int(tid)
                tl = sorted(tlbls)
                if tid in direct or not any(x in tl for x in TARGET_LABELS):
                    continue
                cand_aa[tid] += aa_w
                cand_ra[tid] += ra_w
                if len(cand_vias[tid]) < 4:
                    cand_vias[tid].append(f"{htitle[:48]} (deg={deg}, {r1t}/{r2t})")
                cand_meta[tid] = (tl, dict(tprops or {}))

        scored: list[tuple[float, int]] = []
        for tid, aa in cand_aa.items():
            tl, tp = cand_meta[tid]
            tdom = node_domain(tp, tl)
            cross = 1.65 if (tdom != sdom and set(tl) != set(slbls)) else (1.25 if tdom != sdom else 0.9)
            multi = 1.0 + 0.35 * (len(cand_vias[tid]) - 1)
            score = (aa + 2.5 * cand_ra[tid]) * cross * multi
            if score >= 0.25:
                scored.append((score, tid))
        scored.sort(key=lambda x: x[0], reverse=True)
        for score, tid in scored[:max_per_seed]:
            tl, tp = cand_meta[tid]
            results.append({
                "engine": "AA_RA_2HOP", "src_mg_id": sid, "src_label": slbl_str, "src_title": stitle,
                "src_domain": sdom, "dst_mg_id": tid, "dst_label": ":".join(tl[:2]),
                "dst_title": node_title(tp, tl, tid), "dst_domain": node_domain(tp, tl),
                "score": round(score, 5), "hop_count": 2, "via_summary": " | ".join(cand_vias[tid]),
                "evidence": {"aa": round(cand_aa[tid], 5), "ra": round(cand_ra[tid], 5),
                             "hub_count": len(cand_vias[tid]), "vias": cand_vias[tid]},
                "discovered_utc": now,
            })
    return results


def engine_ppr_multihop(cur: ReadOnlyCursor, seeds: list[tuple[int, list[str], dict[str, Any]]],
                        alpha: float = 0.25, iters: int = 12, max_per_seed: int = 6) -> list[dict[str, Any]]:
    """Engine 2: exact sparse power-iteration Personalized PageRank on a capped 3-hop ego graph."""
    results: list[dict[str, Any]] = []
    now = utc_now()
    for sid, slbls, sprops in seeds:
        stitle, sdom, slbl_str = node_title(sprops, slbls, sid), node_domain(sprops, slbls), ":".join(slbls[:2])
        adj: dict[int, list[int]] = collections.defaultdict(list)
        meta: dict[int, tuple[list[str], dict[str, Any]]] = {sid: (slbls, sprops)}
        dist: dict[int, int] = {sid: 0}
        parent: dict[int, int] = {}
        frontier = [sid]
        for hop in (1, 2, 3):
            nxt_frontier: list[int] = []
            cap = 22 if hop == 1 else (12 if hop == 2 else 6)
            for u in frontier[:24]:
                cur.execute(
                    """
                    MATCH (u)-[r]-(v)
                    WHERE id(u) = $uid AND NOT type(r) IN $container
                    WITH v, degree(v) AS deg WHERE deg <= $max_deg
                    RETURN id(v), labels(v), properties(v), deg ORDER BY deg ASC LIMIT $cap
                    """,
                    {"uid": u, "max_deg": MAX_BRIDGE_HUB_DEGREE, "cap": cap, "container": list(CONTAINER_RELS)},
                )
                for vid, vlbls, vprops, _deg in cur.fetchall():
                    vid = int(vid)
                    adj[u].append(vid)
                    adj[vid].append(u)
                    if vid not in dist:
                        dist[vid], parent[vid] = hop, u
                        meta[vid] = (sorted(vlbls), dict(vprops or {}))
                        nxt_frontier.append(vid)
            frontier = nxt_frontier
            if not frontier or len(meta) > 450:
                break
        if len(meta) < 6:
            continue
        for u in list(adj):
            adj[u] = list(set(adj[u]))
        pr: dict[int, float] = {sid: 1.0}
        for _ in range(iters):
            nxt: dict[int, float] = {sid: alpha}
            for u, mass in pr.items():
                nbrs = adj.get(u)
                if not nbrs:
                    nxt[sid] = nxt.get(sid, 0.0) + (1.0 - alpha) * mass
                    continue
                share = (1.0 - alpha) * mass / float(len(nbrs))
                for v in nbrs:
                    nxt[v] = nxt.get(v, 0.0) + share
            pr = nxt
        scored: list[tuple[float, int]] = []
        for vid, mass in pr.items():
            h = dist.get(vid, 0)
            if h < 2:
                continue
            vl, vp = meta[vid]
            if node_domain(vp, vl) == sdom and set(vl) == set(slbls):
                continue
            score = (mass * 100.0) / math.sqrt(float(max(1, len(adj.get(vid, []))))) * (1.35 if h == 3 else 1.0)
            if score >= 0.20:
                scored.append((score, vid))
        scored.sort(key=lambda x: x[0], reverse=True)
        for score, vid in scored[:max_per_seed]:
            vl, vp = meta[vid]
            path_titles: list[str] = []
            cur_v, guard = vid, 0
            while cur_v in parent and cur_v != sid and guard < 5:
                cur_v = parent[cur_v]
                if cur_v != sid and cur_v in meta:
                    pl, pp = meta[cur_v]
                    path_titles.append(node_title(pp, pl, cur_v)[:50])
                guard += 1
            path_titles.reverse()
            results.append({
                "engine": "PPR_WALK", "src_mg_id": sid, "src_label": slbl_str, "src_title": stitle,
                "src_domain": sdom, "dst_mg_id": vid, "dst_label": ":".join(vl[:2]),
                "dst_title": node_title(vp, vl, vid), "dst_domain": node_domain(vp, vl),
                "score": round(score, 5), "hop_count": dist.get(vid, 2),
                "via_summary": " -> ".join(path_titles) if path_titles else "local-ppr-walk",
                "evidence": {"ppr_mass": round(pr[vid], 6), "local_subgraph_nodes": len(meta), "path": path_titles},
                "discovered_utc": now,
            })
    return results


def engine_cross_prover_transfer(cur: ReadOnlyCursor, offset: int, limit: int = 40) -> list[dict[str, Any]]:
    """Engine 3: proved theorem in another assistant -- low-degree hub -- open target, no direct edge."""
    results: list[dict[str, Any]] = []
    now = utc_now()
    prover = PROVER_LABELS[(offset // max(1, limit)) % len(PROVER_LABELS)]
    if prover not in PROVER_LABELS:
        raise ValueError("Disallowed prover label")
    sub_off = (offset * 7) % 2500
    cur.execute(
        f"""
        MATCH (p:{prover})-[r1]-(h)-[r2]-(o)
        WHERE (o:OpenProblem OR o:FormalConjecture OR o:Lean4Declaration)
          AND id(p) <> id(o) AND NOT (p)--(o)
          AND NOT type(r1) IN $container AND NOT type(r2) IN $container
        WITH p, h, o, type(r1) AS r1t, type(r2) AS r2t, degree(h) AS hdeg
        WHERE hdeg >= 2 AND hdeg <= $max_deg
        RETURN id(o), labels(o), properties(o), id(p), labels(p), properties(p),
               id(h), labels(h), properties(h), r1t, r2t, hdeg
        SKIP $off LIMIT $lim
        """,
        {"max_deg": MAX_BRIDGE_HUB_DEGREE, "off": int(sub_off), "lim": int(limit), "container": list(CONTAINER_RELS)},
    )
    for oid, olbls, oprops, pid, plbls, pprops, hid, hlbls, hprops, r1t, r2t, hdeg in cur.fetchall():
        oid, pid, hid, hdeg = int(oid), int(pid), int(hid), max(2, int(hdeg))
        ol, pl = sorted(olbls), sorted(plbls)
        score = (2.2 / math.log(2.0 + hdeg)) + (4.0 / float(hdeg))
        if "OpenProblem" in ol or "FormalConjecture" in ol:
            score *= 1.4
        htitle = node_title(dict(hprops or {}), hlbls, hid)
        results.append({
            "engine": "CROSS_PROVER", "src_mg_id": oid, "src_label": ":".join(ol[:2]),
            "src_title": node_title(dict(oprops or {}), ol, oid), "src_domain": node_domain(dict(oprops or {}), ol),
            "dst_mg_id": pid, "dst_label": ":".join(pl[:2]), "dst_title": node_title(dict(pprops or {}), pl, pid),
            "dst_domain": prover, "score": round(score, 5), "hop_count": 2,
            "via_summary": f"{htitle[:65]} (deg={hdeg}, {r2t}/{r1t})",
            "evidence": {"prover_source": prover, "hub_id": hid, "hub_degree": hdeg, "r1": r1t, "r2": r2t},
            "discovered_utc": now,
        })
    return results


class RareTermLexicalIndex:
    """Engine 4: pure-Python IDF rare-concept index (no neural model, no tokens)."""

    def __init__(self) -> None:
        self.corpus_loaded = False
        self.target_docs: dict[int, tuple[str, str, str, set[str]]] = {}
        self.inv_index: dict[str, list[int]] = collections.defaultdict(list)
        self.idf: dict[str, float] = {}

    def refresh_target_slice(self, cur: ReadOnlyCursor, slice_seed: int, target_limit: int = 8000) -> None:
        self.target_docs.clear()
        self.inv_index.clear()
        self.idf.clear()
        specs = [("FormalPaper", (slice_seed * 1700) % 20000, target_limit // 3),
                 ("MathematicalMonograph", (slice_seed * 1300) % 10000, target_limit // 4),
                 ("InformalTheorem", (slice_seed * 900) % 4500, target_limit // 4),
                 ("Lean4Declaration", (slice_seed * 1100) % 9000, target_limit // 6)]
        for lbl, off, lim in specs:
            if lbl not in LEXICAL_TARGET_LABELS:
                continue
            cur.execute(f"MATCH (n:{lbl}) RETURN id(n), labels(n), properties(n) SKIP $off LIMIT $lim",
                        {"off": int(off), "lim": int(lim)})
            for nid, lbls, props in cur.fetchall():
                nid, p, ls = int(nid), dict(props or {}), sorted(lbls)
                terms = set(extract_terms(node_text(p)))
                if len(terms) < 2:
                    continue
                self.target_docs[nid] = (":".join(ls[:2]), node_title(p, ls, nid), node_domain(p, ls), terms)
                for t in terms:
                    self.inv_index[t].append(nid)
        n_docs = max(1, len(self.target_docs))
        for t in list(self.inv_index):
            df = len(self.inv_index[t])
            if df > 180:
                del self.inv_index[t]
            else:
                self.idf[t] = math.log((n_docs + 1.0) / (df + 1.0)) + 1.0
        self.corpus_loaded = True
        log(f"TFIDF_RARE: indexed {n_docs:,} targets, {len(self.inv_index):,} rare terms.")

    def query_seeds(self, cur: ReadOnlyCursor, seeds: list[tuple[int, list[str], dict[str, Any]]],
                    max_per_seed: int = 4) -> list[dict[str, Any]]:
        if not self.corpus_loaded or not self.inv_index:
            return []
        results: list[dict[str, Any]] = []
        now = utc_now()
        for sid, slbls, sprops in seeds:
            sterms = set(extract_terms(node_text(sprops)))
            informative = [t for t in sterms if t in self.inv_index]
            if len(informative) < 3:
                continue
            stitle, sdom, slbl_str = node_title(sprops, slbls, sid), node_domain(sprops, slbls), ":".join(slbls[:2])
            scores: dict[int, float] = collections.defaultdict(float)
            matched: dict[int, list[str]] = collections.defaultdict(list)
            for t in informative:
                w = self.idf[t]
                for tid in self.inv_index[t]:
                    if tid == sid:
                        continue
                    scores[tid] += w * w
                    if len(matched[tid]) < 8:
                        matched[tid].append(t)
            cands = []
            for tid, raw in scores.items():
                mt = matched[tid]
                if len(mt) < 3:
                    continue
                tlbl, ttitle, tdom, tterms = self.target_docs[tid]
                if ttitle.lower() == stitle.lower():
                    continue
                norm = (raw / max(3.0, math.sqrt(float(len(sterms) * len(tterms))))) * (1.3 if tdom != sdom else 0.95)
                if norm >= 3.2:
                    cands.append((norm, tid, mt))
            cands.sort(key=lambda x: x[0], reverse=True)
            emitted = 0
            for norm, tid, mt in cands[: max_per_seed * 3]:
                cur.execute("MATCH (a)-[r]-(b) WHERE id(a) = $a AND id(b) = $b RETURN count(r)", {"a": sid, "b": tid})
                row = cur.fetchone()
                if row and int(row[0]) > 0:
                    continue
                tlbl, ttitle, tdom, _ = self.target_docs[tid]
                results.append({
                    "engine": "TFIDF_RARE", "src_mg_id": sid, "src_label": slbl_str, "src_title": stitle,
                    "src_domain": sdom, "dst_mg_id": tid, "dst_label": tlbl, "dst_title": ttitle, "dst_domain": tdom,
                    "score": round(norm, 5), "hop_count": 0,
                    "via_summary": "shared rare concepts: " + ", ".join(sorted(mt)[:7]),
                    "evidence": {"shared_terms": sorted(mt), "shared_count": len(mt)}, "discovered_utc": now,
                })
                emitted += 1
                if emitted >= max_per_seed:
                    break
        return results


def write_report_and_status(store: BridgeStore, cycle: int, seeds_scanned: int, started: str,
                            endpoint: str, graph_nodes: int, graph_edges: int, last_error: str | None = None) -> None:
    counts, total = store.counts_by_engine(), store.total_bridges()
    status = {
        "status": "RUNNING" if RUNNING else "STOPPED", "pid": os.getpid(), "ai_tokens_used": 0,
        "memgraph_endpoint": endpoint, "memgraph_read_only": True, "graph_nodes": graph_nodes,
        "graph_edges": graph_edges, "started_utc": started, "updated_utc": utc_now(),
        "cycles_completed": cycle, "seeds_scanned": seeds_scanned, "total_unique_bridges": total,
        "bridges_by_engine": counts, "last_error": last_error,
    }
    store.paths.status.write_text(json.dumps(status, indent=2), encoding="utf-8")
    lines = [
        "# Zero-AI-Token Bridge Discovery Report", "",
        f"> Updated (UTC): `{status['updated_utc']}` | AI tokens used: **0** | Memgraph: READ-ONLY "
        f"(`{graph_nodes:,}` nodes / `{graph_edges:,}` edges)",
        f"> `{cycle}` cycles | `{seeds_scanned:,}` seeds scanned | **`{total:,}` unique candidate bridges** "
        f"(epistemic Tier 3: hypotheses, not proofs)", "",
    ]
    for eng, n in (("AA_RA_2HOP", 40), ("PPR_WALK", 30), ("CROSS_PROVER", 30), ("TFIDF_RARE", 40)):
        lines += [f"## {eng} (count {counts.get(eng, 0):,})", "",
                  "| # | Score | Hops | Source | Target | Evidence |", "|---:|---:|---:|---|---|---|"]
        for i, (sl, st, sd, dl, dt, dd, sc, hop, via) in enumerate(store.top_bridges(eng, n), 1):
            lines.append(f"| {i} | `{sc:.3f}` | {hop} | **{st}** (`{sl}`, {sd}) | **{dt}** (`{dl}`, {dd}) | {via} |")
        lines.append("")
    store.paths.report.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    global PATHS
    ap = argparse.ArgumentParser(description="Zero-AI-token Memgraph bridge miner (read-only)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7687)
    ap.add_argument("--out-dir", default=str(REPO_ROOT / "miner_output"))
    ap.add_argument("--max-cycles", type=int, default=0, help="0 = run until stopped")
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--sleep-sec", type=float, default=6.0)
    args = ap.parse_args()

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    PATHS = Paths(Path(args.out_dir).resolve())
    endpoint = f"bolt://{args.host}:{args.port}"
    store = BridgeStore(PATHS)
    lexical = RareTermLexicalIndex()
    started = utc_now()
    cycle = int(store.get_state("cycle", "0"))
    seeds_scanned = int(store.get_state("seeds_scanned", "0"))
    offs = {lbl: int(store.get_state(f"off_{lbl}", "0")) for lbl in SEED_LABELS[:3]}
    graph_nodes = graph_edges = 0
    sizes: dict[str, int] = {}
    conn: mgclient.Connection | None = None
    cur: ReadOnlyCursor | None = None
    log(f"Starting zero-token bridge miner (resume cycle={cycle}, bridges={store.total_bridges():,}).")

    while RUNNING:
        try:
            if conn is None or cur is None:
                conn = mg_connect(args.host, args.port)
                cur = ReadOnlyCursor(conn)
                cur.execute("MATCH (n) RETURN count(n)")
                graph_nodes = int(cur.fetchone()[0])
                cur.execute("MATCH ()-[r]->() RETURN count(r)")
                graph_edges = int(cur.fetchone()[0])
                sizes = {lbl: max(1, label_count(cur, lbl)) for lbl in SEED_LABELS[:3]}
                log(f"Connected READ-ONLY to {endpoint} ({graph_nodes:,} nodes, {graph_edges:,} edges).")
            t0 = time.time()
            if not lexical.corpus_loaded or cycle % 8 == 0:
                lexical.refresh_target_slice(cur, slice_seed=cycle, target_limit=7200)
            per_label = {"OpenProblem": args.batch_size, "FormalConjecture": max(4, args.batch_size // 2),
                         "LeftToSolveProblem": args.batch_size}
            batches = {}
            for lbl, k in per_label.items():
                batches[lbl] = fetch_seed_batch(cur, lbl, offs[lbl] % sizes[lbl], k)
                offs[lbl] = (offs[lbl] + k) % sizes[lbl]
            all_seeds = batches["OpenProblem"] + batches["FormalConjecture"] + batches["LeftToSolveProblem"]
            seeds_scanned += len(all_seeds)
            n1 = store.upsert_bridges(engine_aa_ra_2hop(cur, all_seeds[: args.batch_size + 4], max_per_seed=6))
            n2 = store.upsert_bridges(engine_ppr_multihop(
                cur, batches["OpenProblem"][:6] + batches["FormalConjecture"][:4], max_per_seed=5))
            n3 = store.upsert_bridges(engine_cross_prover_transfer(cur, offset=cycle * 40, limit=40))
            n4 = store.upsert_bridges(lexical.query_seeds(cur, all_seeds, max_per_seed=4))
            cycle += 1
            store.set_state("cycle", str(cycle))
            store.set_state("seeds_scanned", str(seeds_scanned))
            for lbl, v in offs.items():
                store.set_state(f"off_{lbl}", str(v))
            write_report_and_status(store, cycle, seeds_scanned, started, endpoint, graph_nodes, graph_edges)
            log(f"Cycle {cycle} in {time.time() - t0:.1f}s | +{n1 + n2 + n3 + n4} "
                f"(AA={n1}, PPR={n2}, XPROVER={n3}, TFIDF={n4}) | total={store.total_bridges():,} | AI tokens=0")
            if args.max_cycles > 0 and cycle >= args.max_cycles:
                break
            end = time.time() + args.sleep_sec
            while RUNNING and time.time() < end:
                time.sleep(0.5)
        except PermissionError:
            raise
        except Exception as exc:  # network hiccups / transaction timeouts: reconnect and continue
            err = f"{type(exc).__name__}: {exc}"
            log(f"WARN cycle error ({err}); reconnecting in 15s...")
            try:
                write_report_and_status(store, cycle, seeds_scanned, started, endpoint, graph_nodes, graph_edges, err)
            except Exception:
                pass
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
            conn = cur = None
            time.sleep(15)

    write_report_and_status(store, cycle, seeds_scanned, started, endpoint, graph_nodes, graph_edges)
    if conn is not None:
        conn.close()
    store.close()
    log("Bridge miner exited cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
