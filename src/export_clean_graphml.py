#!/usr/bin/env python3
"""
export_clean_graphml.py -- write a validated GraphML file either

  (a) offline, from the published sanitized topology shards in graph_data/  (default), or
  (b) live, from a Memgraph instance over Bolt via `pymgclient` (read-only, --live).

Illegal XML 1.0 control characters are stripped, text is escaped with xml.sax.saxutils,
and the output is re-parsed with xml.etree.ElementTree.iterparse to verify that the node
and edge counts match what was written.  The file is written to a temp name and atomically
renamed on success.

    python src/export_clean_graphml.py --out graph_universe.graphml
    python src/export_clean_graphml.py --live --host 127.0.0.1 --port 7687 --out live.graphml
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
import xml.sax.saxutils
from pathlib import Path
from typing import Iterator

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
GRAPH_DATA = REPO_ROOT / "graph_data"
ILLEGAL_XML_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def xml_text(val: object) -> str:
    if val is None:
        return ""
    return xml.sax.saxutils.escape(ILLEGAL_XML_CHARS.sub("", str(val)), entities={'"': "&quot;", "'": "&apos;"})


def iter_jsonl_gz(paths: list[Path]) -> Iterator[dict]:
    for p in paths:
        with gzip.open(p, "rt", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    yield json.loads(line)


def offline_source(graph_data: Path) -> tuple[Iterator[tuple[int, str]], Iterator[tuple[int, int, str]]]:
    manifest = json.loads((graph_data / "MANIFEST.json").read_text(encoding="utf-8"))
    node_files = [graph_data / s["file"] for s in manifest["shards"] if s["kind"] == "topology_nodes"]
    edge_files = [graph_data / s["file"] for s in manifest["shards"] if s["kind"] == "topology_edges"]
    nodes = ((int(r["i"]), ":".join(r["l"])) for r in iter_jsonl_gz(node_files))
    edges = ((int(r["s"]), int(r["t"]), str(r["r"])) for r in iter_jsonl_gz(edge_files))
    return nodes, edges


def live_source(host: str, port: int) -> tuple[Iterator[tuple[int, str]], Iterator[tuple[int, int, str]]]:
    import mgclient  # imported lazily so the offline mode needs no driver

    def stream(cypher: str) -> Iterator[tuple]:
        conn = mgclient.connect(host=host, port=port)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(cypher)
        while True:
            rows = cur.fetchmany(10000)
            if not rows:
                break
            yield from rows
        conn.close()

    nodes = ((int(i), ":".join(sorted(l))) for i, l in stream("MATCH (n) RETURN id(n), labels(n)"))
    edges = ((int(a), int(b), str(t)) for a, b, t in stream("MATCH (a)-[r]->(b) RETURN id(a), id(b), type(r)"))
    return nodes, edges


def export_graphml(nodes: Iterator[tuple[int, str]], edges: Iterator[tuple[int, int, str]], target: Path) -> dict:
    t0 = time.time()
    tmp = target.with_suffix(".tmp.graphml")
    n_nodes = n_edges = 0
    with tmp.open("w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<graphml xmlns="http://graphml.graphdrawing.org/xmlns">\n')
        f.write('  <key id="label" for="node" attr.name="label" attr.type="string"/>\n')
        f.write('  <key id="rel" for="edge" attr.name="relation" attr.type="string"/>\n')
        f.write('  <graph id="BlackHoleMathGraphUniverse" edgedefault="directed">\n')
        for nid, label in nodes:
            f.write(f'    <node id="n{nid}"><data key="label">{xml_text(label)}</data></node>\n')
            n_nodes += 1
        for s, t, rel in edges:
            f.write(f'    <edge id="e{n_edges}" source="n{s}" target="n{t}"><data key="rel">{xml_text(rel)}</data></edge>\n')
            n_edges += 1
        f.write("  </graph>\n</graphml>\n")
    parsed_n = parsed_e = 0
    for _ev, elem in ET.iterparse(str(tmp), events=("end",)):
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag == "node":
            parsed_n += 1
            elem.clear()
        elif tag == "edge":
            parsed_e += 1
            elem.clear()
    if (parsed_n, parsed_e) != (n_nodes, n_edges):
        raise RuntimeError(f"GraphML validation mismatch: wrote {n_nodes}/{n_edges}, parsed {parsed_n}/{parsed_e}")
    tmp.replace(target)
    return {"nodes": n_nodes, "edges": n_edges, "bytes": target.stat().st_size, "valid_xml": True,
            "seconds": round(time.time() - t0, 2)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Validated GraphML exporter (offline shards or live Memgraph)")
    ap.add_argument("--out", default="graph_universe.graphml")
    ap.add_argument("--graph-data", default=str(GRAPH_DATA))
    ap.add_argument("--live", action="store_true", help="read from a live Memgraph instead of graph_data/")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7687)
    args = ap.parse_args()
    nodes, edges = live_source(args.host, args.port) if args.live else offline_source(Path(args.graph_data))
    res = export_graphml(nodes, edges, Path(args.out).resolve())
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
