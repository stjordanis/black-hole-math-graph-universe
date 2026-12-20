# How to verify this release

Everything below uses only the Python standard library, coreutils and (for PDFs) poppler's
`pdftotext`. No network access, Memgraph instance or credentials are needed.

## 1. Byte-level integrity

```bash
sha256sum --strict -c SHA256SUMS.txt          # Linux / macOS (coreutils)
python src/verify_release.py                  # any OS
```

`SHA256SUMS.txt` lists **every** file of the repository except itself and `.git/`.
`verify_release.py` additionally checks that the list is complete (no unlisted and no
missing files), that every `graph_data/` shard matches the size, SHA-256 and record count
recorded in `graph_data/MANIFEST.json`, that every shard is at most 40 MiB and every file at
most 45 MiB, and that every topology edge points at a node that exists in the topology
node shards.

`.gitattributes` disables end-of-line conversion (`* -text`), so a checkout on Windows,
macOS or Linux reproduces the hashed bytes exactly.

## 2. Zero-leak scan

```bash
python src/zero_leak_scanner.py --root . --json zero_leak_report.json
```

Prints `VERDICT: CLEAN_ZERO_LEAK (0 violations)` and exits with status 0 when the tree is
clean. It scans:

| Layer | How |
|---|---|
| every text file | line-by-line regex rules + salted-hash token denylist |
| every `*.jsonl.gz` shard | stream-decompressed and scanned like text |
| every PDF | `pdftotext` output **and** the PDF's structural text (dictionaries, Info, outlines / bookmarks incl. UTF-16 strings, inflated non-font streams) |
| every `*.py` | `ast.parse`; rejects `eval` / `exec` / `compile` / `__import__` calls, `pickle` / `marshal` / `neo4j` imports and `shell=True` |
| every file | size <= 45 MiB; the file path itself is scanned too |

Rule classes: drive-letter, WSL-mount, home-directory, UNC and `file://` local paths; private
LAN addresses; consumer-webmail addresses; AWS / GitHub / OpenAI-style / Google / Hugging Face /
Slack key formats and PEM private-key blocks; and a denylist of internal project and
directory names that is stored **only as salted SHA-256 digests**, so the scanner itself never
spells out what it guards against. Violations are reported as rule + file + line, never by
echoing the matched text.

Embedded font programs and images inside PDFs are binary; they are skipped in the structural
layer because random bytes would otherwise produce meaningless pattern hits. All human-readable
PDF text is covered by the `pdftotext` layer.

## 3. Continuous integration

`.github/workflows/verify_zero_leak_and_integrity.yml` runs, on every push and pull request:
`sha256sum -c`, `verify_release.py`, `zero_leak_scanner.py` (with poppler installed), a
`py_compile` pass over `src/`, and an offline GraphML round-trip
(`export_clean_graphml.py`, which re-parses its output and checks node / edge counts).

## 4. Rebuilding the papers

```bash
cd papers/paper4_graph_universe_audit_public
pdflatex blackhole_math_graph_universe_audit_public.tex   # run 3x
cd ../paper10_discovery_engine_public
pdflatex blackhole_math_graph_universe_discovery_engine_public.tex   # run 3x
```

Both public editions compile with zero errors and zero undefined references; pdfTeX output is
not bit-reproducible (timestamps / IDs), so compare text (`pdftotext`) rather than PDF bytes.

## 5. Re-running the miner against your own graph

```bash
pip install pymgclient
python src/inspect_live_graph.py --host 127.0.0.1 --port 7687
python src/zero_token_bridge_miner.py --host 127.0.0.1 --port 7687 --max-cycles 4 --out-dir miner_output
```

Both tools are read-only by construction (a keyword guard rejects any write or admin Cypher
before it is sent) and use the native Memgraph driver only.
