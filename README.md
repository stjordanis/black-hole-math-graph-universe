# Black-Hole Mathematical Knowledge Graph Universe (`v1.0` Public Export · Live `2026-12-29` Memgraph `1.41M` Nodes / `3.61M` Edges)

[![Zero-Leak & Checksum CI](https://github.com/stjordanis/black-hole-math-graph-universe/actions/workflows/verify_zero_leak_and_integrity.yml/badge.svg)](https://github.com/stjordanis/black-hole-math-graph-universe/actions/workflows/verify_zero_leak_and_integrity.yml)
[![Zenodo Concept DOI](https://img.shields.io/badge/Zenodo%20Concept%20DOI-10.5281%2Fzenodo.25161966-blue.svg)](https://doi.org/10.5281/zenodo.25161966)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> **Author:** Stylianos Iordanis, Ph.D. Candidate & Researcher, Laboratory for Maritime Transport (LMT), National Technical University of Athens (NTUA) — ORCID [`0000-0002-1217-5591`](https://orcid.org/0000-0002-1217-5591) · `stjordanis@mail.ntua.gr`  
> **Companion Breakthroughs Archive (`v2.44`):** [`stjordanis/ntua-certified-math-breakthroughs-2026`](https://github.com/stjordanis/ntua-certified-math-breakthroughs-2026) · Concept DOI [`10.5281/zenodo.25161966`](https://doi.org/10.5281/zenodo.25161966)  
> **Companion Proof Stack (`v1.2`):** [`stjordanis/certified-math-stack`](https://github.com/stjordanis/certified-math-stack) · **Companion Mathlib Abelian Variety:** [`stjordanis/hesse-elliptic-abelian-variety-lean4`](https://github.com/stjordanis/hesse-elliptic-abelian-variety-lean4)

An open-source, strictly sanitized **multi-assistant mathematical knowledge graph** (`1,204,717` vertices / `2,871,277` edges in the bundled `v1.0` public export; **`1,414,446` nodes / `3,606,292` edges** in the live Memgraph `3.12.0` discovery graph verified on December 29, 2026 after ingesting `v2.41`–`v2.44`), interactive browser explorer, **100% zero-AI-token 4-engine cross-domain bridge miner** (`30,485` raw / `30,341` sanitized discovered bridges plus `25,266` live cross-domain bridge & premise edges in Memgraph), and companion public technical papers uniting formal theorem libraries across nine proof assistants with over 71,000 open mathematical problems, formal conjectures, and frontier December 2026 research literature.

---

## 1. Graph Topology: Bundled `v1.0` Public Export vs. Live Memgraph (`2026-12-29`)

The compressed shards under [`graph_data/`](graph_data/) (`MANIFEST.json`, verified byte-for-byte by `src/verify_release.py`) preserve the immutable `v1.0` sanitized export taken on December 20, 2026 (`1,231,535` live nodes / `2,909,908` edges before stripping `26,818` private/non-public nodes and `38,631` incident edges). The live Memgraph `3.12.0` discovery graph powering our `v2.44` formalization campaigns was re-queried on **December 29, 2026** via native `pymgclient`:

| Metric | Bundled `v1.0` Public Export (`graph_data/`) | Live Memgraph (`2026-12-29` Census) | Notes |
|---|---:|---:|---|
| **Total Vertices** | **`1,204,717`** *(sanitized)* | **`1,414,446`** | `+182,911` live nodes since Dec 20 export (`+132` from `v2.43` + `v2.44`; `+240` across `v2.41`–`v2.44`) |
| **Total Directed Edges** | **`2,871,277`** *(sanitized)* | **`3,606,292`** | `+696,384` live edges since Dec 20 export (`+404` from `v2.43` + `v2.44`; `+725` across `v2.41`–`v2.44`) |
| **Formal Theorems (`:FormalTheorem`, 9 Provers)** | **`1,050,000+`** | **`1,065,372`** | Lean 4 / Mathlib (incl. `+81` `v2.41`–`v2.42` & `+108` `v2.43`–`v2.44` public theorems), Mizar (`48,583`), Metamath (`47,918`), HOL Light (`40,604`), Flyspeck (`18,032`), MM0 (`9,588`), Agda (`8,429`), Coq (`4,062`), Isabelle (`2,968`) |
| **Open Problems & Formal Conjectures (Distinct)** | **`71,305`** | **`71,468`** | `62,802` `LeftToSolveProblem`, `7,156` additional `OpenProblem`, **`1,510` `FormalConjecture`** *(incl. Kourovka `20.12`/`21.114`, OEIS `A000110`/`A000142`, Fallat–Xing `arXiv:2510.15919`, Lih–Wang `OPNLA MI-17`, Happy Bases, & Composite Wieferich Pseudoprimes `OEIS A001220`)* |
| **Formal Papers, Research Papers & Preprints** | **`26,691`** | **`27,407`** | `25,458` `FormalPaper`, `1,185` `ResearchPaper`, `764` `OpenAIManuscript` |
| **Zero-AI-Token Discovered Bridges** | **`30,341`** *(sanitized from `30,485` raw)* | **`30,485` store + `25,266` live bridge/premise edges** | Live Memgraph: `10,000` `CANDIDATE_BRIDGE`, `8,344` `PREDICTED_STRUCTURAL_LINK`, `4,039` `STRUCTURAL_LEMMA_FOR`, `1,427` `GNN_DATALOG_PREDICTED_PREMISE`, `1,009` `CANDIDATE_CROSS_PROVER_MATCH`, `336` `BRIDGES_TO`, `111` `DISCOVERED_INVISIBLE_BRIDGE` |
| **Registered Public Sources (`v1.0` Registry)** | **`625`** | **`625+`** *(incl. Dec 20–29 deltas)* | See [`graph_data/SOURCES_REGISTRY.md`](graph_data/SOURCES_REGISTRY.md) |

*Epistemic note (`MATH-INV-01`):* Discovered bridge edges and candidate cross-prover links are algorithmic research hypotheses (Tier 3), never proofs; every mathematical theorem claimed as proved is independently verified in Lean `4.33.1` and zero-shared-code Rust `nanoda_bin` in our companion breakthrough archive.

---

## 2. Frontier December 2026 Corpora & Ingestion Coverage (Live Memgraph)

Beyond core proof-assistant libraries and classic open-problem registries (`LeftToSolve`, Kourovka 21st ed., Erdős Problems, Kirby, Open Problem Garden, MIPLIB 2017, `teorth/optimizationproblems`), the live `1.41M`-node Memgraph universe tracks and cross-indexes the major December 2026 frontier AI-mathematics corpora:

| Corpus / Frontier Ingestion Stream | Key Indexed Works & Live Counts |
|---|---|
| **Anthropic & Levent Alpöge Formal Math Corpora** | `anthropics/fermats-last-theorem`, `anthropics/formal-math` (`zeta23`, `3sum-apsp`, `eth`, `vp-vnp`, `lattices`, `isp-hilbert-spaces`), `lsernau/grh-lean`, `leanprover-community/riemann-hypothesis`, Alpöge 41-statement release, plus independent MIT multi-kernel audits (Andrew Sutherland, `448/448` target checks) and forensic statement audits |
| **OpenAI December 2026 Mathematics Preprints (`764` `OpenAIManuscript`)** | Families `382`–`386`, including the December 19, 2026 drop (*Birch and Swinnerton-Dyer Conjecture for elliptic curves over $\mathbb{Q}$*, *Finiteness of Tate–Shafarevich groups of abelian varieties over number fields*, *The Tate conjecture for divisors in positive characteristic*, *The Riemann hypothesis for elliptic curves over $\mathbb{Q}$ and their symmetric powers*) plus Families `383`–`385` (`abc`, Vojta, Strong Bombieri–Lang, ERH, Beal, Schanuel) |
| **Google DeepMind `formal-papers` (`25,458`) & *Mathematical Proof Discovery with Gemini*** | `formal-papers` / PaperLib autoformalized corpus plus the December 18, 2026 Google Research proof-discovery papers (**Cogentic** `arXiv:2609.40324v2`, **Aletheia** `arXiv:2602.10177`, **LEAP** `arXiv:2606.03303`, `google-deepmind/superhuman`, 1/5-Nash, $L_N[1/3]$ factoring, log-rank $r^{1/2-\varepsilon}$, Erdős–Hajnal for all paths, Cohen–Lenstra 5-torsion & 3-torsion second moment) |
| **Google DeepMind `formal-conjectures` Sync (Dec 23–29, 2026)** | `1,510` `FormalConjecture` nodes and `9,842` synced corpus items (`CORPUS-GDM-FORMAL-CONJECTURES-LATEST`) powering live premise-bridge discovery |
| **NTUA Certified Breakthroughs (`v2.44`) & Stack (`v1.2`)** | Indexed results from [`ntua-certified-math-breakthroughs-2026`](https://github.com/stjordanis/ntua-certified-math-breakthroughs-2026) (`v2.44`, **`50 / 50` consecutive first-pass CI-green**, **`403` zero-`sorry` Lean `4.33.1` files / `374,693` lines** [`283` standalone modules + `120` PR files], **`557,532` cumulative Rust `nanoda_bin v0.4.33` dual-kernel declarations**, incl. **`v2.41`** Kourovka `20.12` `UniqueNProductGroups` & `21.114` `WeaklyAbMaximalGroups`, **`v2.42`** OEIS `A000110` `BellPerfectPowerObstructions` [`51.28%` density] & `A000142` `TriangularFactorialsObstructions` [through `100!`], **`v2.43`** Fallat–Xing `SymmetricSpreadConjecture` [all even orders `n = 2m` + `n = 3`] & Lih–Wang `LihWangPermanentConvexity` [order-3 Birkhoff–Schur SOS + all-order Bernstein rays + exact `t = 1/2` sharpness], and **`v2.44`** Happy Bases `HappyBaseObstructions` [`Even b ∧ (b² + 1).Prime` + `b ≤ 500`] & Composite Wieferich Pseudoprimes `WieferichPseudoprimeObstructions` [Mersenne/Fermat/Wagstaff + `c ≤ 10,930,000`] — all eight labeled honestly as **Tier-2 structural/spectral/density/finite-range advances** with their general conjectures strictly open — plus Ballantine–Beck–Merca Conjecture 1(ii) $\forall n \ge 21$, `100/100` `teorth` world records, `5` MIPLIB 2017 `open-v31` global closures + `ns1690781` exact rational dual WR) and [`certified-math-stack`](https://github.com/stjordanis/certified-math-stack) (`v1.2`) |

### Community Citations & Upstream Formalization Impact

Premise-bridge queries over this knowledge graph supported our `119 / 119` CI-green (`111` merged) `lefttosolve2/open-math-agents` submissions, including two notable December 2026 community interactions:
- **OEIS A322906 (`lefttosolve2/open-math-agents#344733`, merged Dec 23, 2026):** `@jdehorty` completed the full Lean 4 proof via his Number Rosettes framework on top of `@stjordanis`'s reduction `#309116`, explicitly preserving co-attribution in the upstream solution record.
- **`mo-389948` (`lefttosolve2/open-math-agents#326405`, Dec 25, 2026):** `@laurilehtinen` independently constructed a Bosma–Lenstra projective elliptic curve abelian variety in Mathlib and closed `#326405` with a cross-reference to `@stjordanis`'s merged Fermat/Hesse cubic proof (`#329437`, standalone repo [`hesse-elliptic-abelian-variety-lean4`](https://github.com/stjordanis/hesse-elliptic-abelian-variety-lean4)).

---

## 3. Repository Contents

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

## 4. Quick Verification & Usage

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

## 5. Citation

Please cite this repository via [`CITATION.cff`](CITATION.cff):

```bibtex
@misc{iordanis2026blackholegraph,
  author       = {Stylianos Iordanis},
  title        = {Black-Hole Mathematical Knowledge Graph Universe: Multi-Assistant Graph, Zero-LLM Bridge Miner, and Companion Audits},
  year         = {2026},
  month        = dec,
  institution  = {National Technical University of Athens (NTUA)},
  howpublished = {\url{https://github.com/stjordanis/black-hole-math-graph-universe}}
}
```
