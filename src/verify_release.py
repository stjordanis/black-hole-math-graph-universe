#!/usr/bin/env python3
"""
verify_release.py -- integrity verifier for this repository (pure standard library).

Checks
  1. SHA256SUMS.txt lists every file in the working tree (except itself and .git/) and
     every listed digest matches.
  2. graph_data/MANIFEST.json: every shard exists, its size / SHA-256 match, it is
     <= 40 MiB, it decompresses cleanly, and its JSONL record count matches the manifest.
  3. Topology consistency: the number of topology node / edge records equals the manifest
     totals and every edge endpoint appears in the node shards.
  4. Every file in the repository is <= 45 MiB.

    python src/verify_release.py            # from the repository root
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_FILE = 45 * 1024 * 1024
MAX_SHARD = 40 * 1024 * 1024


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def repo_files() -> list[str]:
    out = []
    for p in sorted(ROOT.rglob("*")):
        if p.is_file():
            rel = p.relative_to(ROOT).as_posix()
            if rel.split("/")[0] == ".git" or rel == "SHA256SUMS.txt":
                continue
            out.append(rel)
    return out


def check_sums(errors: list[str]) -> int:
    listed: dict[str, str] = {}
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split("  ", 1)
        listed[rel.lstrip("*")] = digest
    files = repo_files()
    missing = sorted(set(files) - set(listed))
    stale = sorted(set(listed) - set(files))
    for rel in missing:
        errors.append(f"not in SHA256SUMS.txt: {rel}")
    for rel in stale:
        errors.append(f"listed but missing: {rel}")
    for rel in sorted(set(files) & set(listed)):
        if sha256(ROOT / rel) != listed[rel]:
            errors.append(f"sha256 mismatch: {rel}")
        if (ROOT / rel).stat().st_size > MAX_FILE:
            errors.append(f"file > 45 MiB: {rel}")
    return len(files)


def check_graph_data(errors: list[str]) -> dict[str, int]:
    gd = ROOT / "graph_data"
    man = json.loads((gd / "MANIFEST.json").read_text(encoding="utf-8"))
    node_ids: set[int] = set()
    n_nodes = n_edges = 0
    bad_endpoints = 0
    edge_records: list[Path] = []
    for s in man["shards"]:
        p = gd / s["file"]
        if not p.is_file():
            errors.append(f"manifest shard missing: {s['file']}")
            continue
        if p.stat().st_size != s["bytes"]:
            errors.append(f"size mismatch: {s['file']}")
        if sha256(p) != s["sha256"]:
            errors.append(f"sha256 mismatch: {s['file']}")
        if p.stat().st_size > MAX_SHARD:
            errors.append(f"shard > 40 MiB: {s['file']}")
        if not s["file"].endswith(".jsonl.gz"):
            continue
        count = 0
        with gzip.open(p, "rt", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                rec = json.loads(line)
                count += 1
                if s["kind"] == "topology_nodes":
                    node_ids.add(int(rec["i"]))
        if count != s["records"]:
            errors.append(f"record count mismatch: {s['file']} ({count} != {s['records']})")
        if s["kind"] == "topology_nodes":
            n_nodes += count
        elif s["kind"] == "topology_edges":
            n_edges += count
            edge_records.append(p)
    for p in edge_records:
        with gzip.open(p, "rt", encoding="utf-8") as fh:
            for line in fh:
                rec = json.loads(line)
                if int(rec["s"]) not in node_ids or int(rec["t"]) not in node_ids:
                    bad_endpoints += 1
    if n_nodes != man["public_topology"]["nodes"]:
        errors.append(f"topology node total {n_nodes} != manifest {man['public_topology']['nodes']}")
    if n_edges != man["public_topology"]["edges"]:
        errors.append(f"topology edge total {n_edges} != manifest {man['public_topology']['edges']}")
    if bad_endpoints:
        errors.append(f"{bad_endpoints} topology edges reference unknown nodes")
    return {"nodes": n_nodes, "edges": n_edges, "shards": len(man["shards"])}


def main() -> int:
    errors: list[str] = []
    n_files = check_sums(errors)
    g = check_graph_data(errors)
    print(f"files checked: {n_files}; topology nodes={g['nodes']:,} edges={g['edges']:,}; manifest entries={g['shards']}")
    for e in errors[:200]:
        print("  ERROR", e)
    print("VERIFY:", "PASS" if not errors else f"FAIL ({len(errors)} errors)")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
