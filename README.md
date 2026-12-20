# Black-Hole Mathematical Knowledge Graph Universe (`v1.0`)

[![Zero-Leak & Checksum CI](https://github.com/stjordanis/black-hole-math-graph-universe/actions/workflows/verify_zero_leak_and_integrity.yml/badge.svg)](https://github.com/stjordanis/black-hole-math-graph-universe/actions/workflows/verify_zero_leak_and_integrity.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> **Author:** Stylianos Iordanis, National Technical University of Athens (NTUA) — ORCID [`0000-0002-1217-5591`](https://orcid.org/0000-0002-1217-5591) · `stjordanis@mail.ntua.gr`  
> **Companion Breakthroughs Archive:** [`stjordanis/ntua-certified-math-breakthroughs-2026`](https://github.com/stjordanis/ntua-certified-math-breakthroughs-2026) · Concept DOI [`10.5281/zenodo.25161966`](https://doi.org/10.5281/zenodo.25161966)

An open-source, sanitized **1.20-million-node / 2.87-million-edge mathematical knowledge graph**, interactive browser explorer, **100% zero-AI-token 4-engine cross-domain bridge miner**, and companion technical papers uniting formal theorem corpora across nine proof assistants with over 69,000 open mathematical problems and frontier 2026 research literature.

---

## 1. Public Graph Topology (`graph_data/MANIFEST.json`)

Exported read-only from our live Memgraph 3.12.0 instance (`1,231,535` nodes / `2,909,908` edges) with strict public sanitization removing `26,818` private/non-public nodes and `38,631` incident edges:

| Metric | Public Sanitized Count |
|---|---:|
| **Public Vertices** | **`1,204,717`** |
| **Public Directed Edges** | **`2,871,277`** |
| **Formal Theorems (Multi-Assistant)** | **`1,050,000+`** *(Lean 4 / Mathlib, Mizar, Metamath, HOL Light, Flyspeck, MM0, Agda, Coq, Isabelle)* |
| **Open Problems & Formal Conjectures** | **`71,305`** *(`62,802` `LeftToSolveProblem`, `7,136` `OpenProblem`, `1,367` `FormalConjecture`)* |
| **Formal Papers, Research Papers & Preprints** | **`26,691`** *(`24,807` `FormalPaper`, `1,124` `ResearchPaper`, `760` `OpenAIManuscript`)* |
| **Zero-AI-Token Discovered Cross-Domain Bridges** | **`30,485`** *(sanitized subset in `graph_data/discovered_bridges_sanitized.jsonl.gz`)* |
| **Registered Public Sources** | **`625`** *(see [`graph_data/SOURCES_REGISTRY.md`](graph_data/SOURCES_REGISTRY.md))* |

---

## 2. Repository Contents

- **`graph_data/`** — Compressed, GitHub-safe (`<= 11 MiB` per shard) public graph topology (`topology_nodes`, `topology_edges`), open problems, formal conjectures, papers, mathematicians, semantic edge shards (`CITES_LEMMA`, `REFERENCES_DECLARATION`, `STRUCTURAL_LEMMA_FOR`, `FORMALIZES_CONJECTURE`, `EXPRESSES_MSC_DISCIPLINE`, `PREDICTED_STRUCTURAL_LINK`, `SAME_AS`), interactive sample (`explorer_sample.json`), `MANIFEST.json`, and sanitized zero-token discovered bridges ([`DISCOVERED_BRIDGES_HIGHLIGHTS.md`](graph_data/DISCOVERED_BRIDGES_HIGHLIGHTS.md)).
- **`src/`** — Clean, dependency-minimal Python 3.12 tooling (**native Memgraph `pymgclient` only; zero Neo4j, zero `eval`/`exec`/`pickle`**):
  - [`src/zero_token_bridge_miner.py`](src/zero_token_bridge_miner.py) — **100% zero-LLM** 4-engine bridge miner (`AA_RA_2HOP` Adamic–Adar / Resource-Allocation rare-hub traversal, `PPR_WALK` local multi-hop Personalized PageRank, `CROSS_PROVER` cross-assistant proof-transfer detection, and `TFIDF_RARE` pure-Python IDF rare-concept bridging).
  - [`src/inspect_live_graph.py`](src/inspect_live_graph.py) & [`src/export_clean_graphml.py`](src/export_clean_graphml.py) — read-only Memgraph inspection and clean GraphML export.
  - [`src/zero_leak_scanner.py`](src/zero_leak_scanner.py) & [`src/verify_release.py`](src/verify_release.py) — automated zero-leak, AST security, PDF text, and SHA-256 verification.
- **`explorer/index.html`** — Standalone interactive static web explorer reading `graph_data/explorer_sample.json` directly in any modern browser.
- **`papers/`** — Two public-edition companion technical papers (PDF + LaTeX source, scanned via `pdftotext` for zero private leakage):
  - **Paper 4 (Public Edition):** [`blackhole_math_graph_universe_audit_public.pdf`](papers/paper4_graph_universe_audit_public/blackhole_math_graph_universe_audit_public.pdf)
  - **Paper 10 (Public Edition):** [`blackhole_math_graph_universe_discovery_engine_public.pdf`](papers/paper10_discovery_engine_public/blackhole_math_graph_universe_discovery_engine_public.pdf)

---

## 3. Quick Verification & Usage

See [`README_VERIFY.md`](README_VERIFY.md) for full independent reproduction commands:

```bash
# 1. Verify all SHA-256 checksums and zero-leak invariants
python src/verify_release.py

# 2. Launch the interactive static graph explorer locally
python -m http.server 8088
# Open http://127.0.0.1:8088/explorer/index.html

# 3. Run the 100% zero-AI-token 4-engine bridge miner against a local Memgraph Bolt server (:7687)
python src/zero_token_bridge_miner.py --max-cycles 5 --batch-size 12
```

---

## 4. Citation

Please cite this repository via [`CITATION.cff`](CITATION.cff):

```bibtex
@misc{iordanis2026blackholegraph,
  author       = {Stylianos Iordanis},
  title        = {Black-Hole Mathematical Knowledge Graph Universe: Sanitized 1.20M-Node Multi-Assistant Graph, Zero-LLM Bridge Miner, and Companion Audits},
  year         = {2026},
  month        = dec,
  institution  = {National Technical University of Athens (NTUA)},
  howpublished = {\url{https://github.com/stjordanis/black-hole-math-graph-universe}}
}
```
