#!/usr/bin/env python3
"""
inspect_live_graph.py -- read-only topology inspector for a Memgraph knowledge graph.

Connects over Bolt with the native `pymgclient` driver (no Neo4j driver), runs a handful
of aggregate read queries and prints (or writes as JSON) node / edge totals and the label
and relationship-type distributions.

    python src/inspect_live_graph.py --host 127.0.0.1 --port 7687 --top 25 --json stats.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import mgclient

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WRITE_KEYWORDS = re.compile(r"(?i)\b(CREATE|MERGE|SET|DELETE|DETACH|REMOVE|DROP|LOAD|CALL|FOREACH|FREE)\b")


def read_query(cur: Any, cypher: str) -> list[tuple[Any, ...]]:
    if WRITE_KEYWORDS.search(cypher):
        raise PermissionError("read-only inspector: write keyword rejected")
    cur.execute(cypher)
    return cur.fetchall()


def inspect(host: str, port: int, top: int) -> dict[str, Any]:
    conn = mgclient.connect(host=host, port=port)
    conn.autocommit = True
    cur = conn.cursor()
    try:
        nodes = int(read_query(cur, "MATCH (n) RETURN count(n)")[0][0])
        edges = int(read_query(cur, "MATCH ()-[r]->() RETURN count(r)")[0][0])
        labels = read_query(cur, "MATCH (n) RETURN labels(n) AS l, count(*) AS c ORDER BY c DESC")
        rels = read_query(cur, "MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS c ORDER BY c DESC")
    finally:
        conn.close()
    return {
        "endpoint": f"bolt://{host}:{port}",
        "nodes": nodes,
        "edges": edges,
        "label_combinations": [{"labels": sorted(l), "count": int(c)} for l, c in labels],
        "relationship_types": [{"type": t, "count": int(c)} for t, c in rels],
        "top": top,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only Memgraph topology inspector")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7687)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--json", default="", help="optional JSON output path")
    args = ap.parse_args()
    try:
        st = inspect(args.host, args.port, args.top)
    except mgclient.Error as exc:
        print(f"Memgraph connection/query failed: {exc}")
        return 2
    print(f"Connected to {st['endpoint']} via pymgclient (read-only).")
    print(f"  Nodes: {st['nodes']:,}")
    print(f"  Edges: {st['edges']:,}")
    print(f"\nTop {args.top} label combinations:")
    for row in st["label_combinations"][: args.top]:
        print(f"  :{':'.join(row['labels']) or 'NoLabel'} -> {row['count']:,}")
    print(f"\nTop {args.top} relationship types:")
    for row in st["relationship_types"][: args.top]:
        print(f"  [:{row['type']}] -> {row['count']:,}")
    if args.json:
        Path(args.json).write_text(json.dumps(st, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
