#!/usr/bin/env python3
"""
zero_leak_scanner.py -- exhaustive zero-leak + integrity auditor for this repository.

What it checks (every file under --root, excluding .git/):
  1. Leak patterns   : local absolute paths (drive-letter, WSL mount, home dirs, UNC),
                       private LAN addresses, e-mail addresses on consumer webmail,
                       well-known secret/API-key formats, and a salted-SHA-256 token
                       denylist of private/internal project names.  The denylist is
                       stored only as salted hashes, so this public file never spells
                       out the names it guards against.
  2. Compressed data : *.gz files are stream-decompressed and scanned line by line.
  3. PDFs            : text is extracted with `pdftotext` (poppler) and scanned; the raw
                       PDF bytes (metadata) are scanned as well.
  4. Python hygiene  : every *.py file is parsed with `ast.parse`; calls to eval / exec /
                       compile / __import__, pickle / marshal / neo4j imports, and
                       subprocess calls with shell=True are rejected.
  5. File sizes      : every file must be <= 45 MiB (GitHub warns at 50 MiB).

Exit code 0 and verdict CLEAN_ZERO_LEAK only if all checks report zero violations.
Violations are reported by rule name + file + line, never by echoing the matched text.

Pure standard library.  No dynamic code execution.  Subprocess calls use argument lists.
"""

from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable, Iterator

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

MAX_FILE_BYTES = 45 * 1024 * 1024
SALT = "bhmgu-zero-leak-v1:"

# Salted SHA-256 (first 24 hex chars) of lower-cased denylisted tokens.
# Group A: matched as substrings of alphanumeric tokens (text split on [^a-z0-9]).
DENY_A: dict[int, frozenset[str]] = {
    12: frozenset({"dbfc6ccc9fc523ccd4d098ca"}),
    9: frozenset({"c65e58da7b0b9cda3e804ed2", "b13cc71c6b4ad12ff2ebea16"}),
    7: frozenset({"cd121659d4c04b966b194e64", "5f1f8e2a9572ce2634a8db1a"}),
}
# Group B: matched inside whitespace-delimited words after removing '_', '-', '.'.
DENY_B: dict[int, frozenset[str]] = {
    11: frozenset({"6c4bdae6d365ab677babd969"}),
    20: frozenset({"7bb37d1e07f73ecd72e461a9"}),
    14: frozenset({"88d8dc1b229d748a29c1fa8b"}),
    12: frozenset({"109b8eac176b3055ee0ff643"}),
    22: frozenset({"4d13c608dae94f4f607af18c"}),
}
_FIRST_CHARS = frozenset("jctsqoz")

# Regex leak rules (written so that this source file does not match itself).
REGEX_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("WIN_DRIVE_PATH_KNOWN_DIR", re.compile(
        r"(?i)(?<![a-z0-9])[a-z]:\\{1,2}(?:users|windows|program ?files|programdata|temp|tmp)(?![a-z])")),
    ("WIN_DRIVE_PATH_SEGMENT", re.compile(r"(?i)(?<![a-z0-9])[a-z]:\\{1,2}[a-z0-9]*[_\-.~][a-z0-9_\-.~]*")),
    ("WIN_DRIVE_PATH_FWDSLASH", re.compile(r"(?i)(?<![a-z0-9])[a-z]:/{1,2}[a-z0-9_\-.~ ]+/")),
    ("FILE_URI_DRIVE", re.compile(r"(?i)file:/{2,3}[a-z]:")),
    ("WSL_MOUNT_PATH", re.compile(r"/mn[t]/[a-z]/", re.I)),
    ("WSL_UNC_PATH", re.compile(r"(?i)\\\\ws[l](?:\$|\.localhost)")),
    ("POSIX_HOME_PATH", re.compile(r"(?<![A-Za-z0-9.])/home/[a-z_][a-z0-9_\-]*/")),
    ("LAN_IPV4_192_168", re.compile(r"(?<![0-9.])192\.168\.\d{1,3}\.\d{1,3}(?![0-9])")),
    ("CONSUMER_WEBMAIL", re.compile(r"(?i)[a-z0-9._%+\-]+@(?:gmail|googlemail|hotmail|outlook|yahoo)\.com")),
    ("AWS_ACCESS_KEY", re.compile(r"(?<![A-Z0-9])AKIA[0-9A-Z]{16}(?![A-Z0-9])")),
    ("GITHUB_TOKEN", re.compile(r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,}")),
    ("OPENAI_STYLE_KEY", re.compile(r"(?<![A-Za-z0-9])sk-(?:proj-)?[A-Za-z0-9]{32,}")),
    ("GOOGLE_API_KEY", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    ("HF_TOKEN", re.compile(r"(?<![A-Za-z0-9])hf_[A-Za-z0-9]{34,}")),
    ("SLACK_TOKEN", re.compile(r"xox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]

_TOKEN_A = re.compile(r"[a-z0-9]+")
_WORD_B = re.compile(r"[^\s\"'`<>()\[\]{},;:=|\\/]+")
_STRIP_B = re.compile(r"[_\-.]")


def _h(s: str) -> str:
    return hashlib.sha256((SALT + s).encode("utf-8")).hexdigest()[:24]


def _token_hits(token: str, table: dict[int, frozenset[str]]) -> bool:
    n = len(token)
    for length, hashes in table.items():
        if n < length:
            continue
        for i in range(n - length + 1):
            if token[i] in _FIRST_CHARS and _h(token[i:i + length]) in hashes:
                return True
    return False


class FileScan:
    """Accumulates violations for one logical file."""

    def __init__(self, rel: str) -> None:
        self.rel = rel
        self.violations: list[dict[str, object]] = []
        self._tok_a: dict[str, int] = {}
        self._tok_b: dict[str, int] = {}

    def feed_line(self, line_no: int, line: str) -> None:
        for name, rx in REGEX_RULES:
            if rx.search(line):
                self.violations.append({"file": self.rel, "line": line_no, "rule": name})
        low = line.lower()
        for t in _TOKEN_A.findall(low):
            if len(t) >= 7 and t not in self._tok_a:
                self._tok_a[t] = line_no
        for w in _WORD_B.findall(low):
            if len(w) >= 11:
                wb = _STRIP_B.sub("", w)
                if len(wb) >= 11 and wb not in self._tok_b:
                    self._tok_b[wb] = line_no

    def finish(self) -> None:
        for t, ln in self._tok_a.items():
            if _token_hits(t, DENY_A):
                self.violations.append({"file": self.rel, "line": ln, "rule": "DENYLISTED_TOKEN"})
        for t, ln in self._tok_b.items():
            if _token_hits(t, DENY_B):
                self.violations.append({"file": self.rel, "line": ln, "rule": "DENYLISTED_COMPOUND"})
        self._tok_a.clear()
        self._tok_b.clear()


def scan_lines(rel: str, lines: Iterable[str]) -> list[dict[str, object]]:
    fs = FileScan(rel)
    for i, line in enumerate(lines, 1):
        fs.feed_line(i, line)
    fs.finish()
    return fs.violations


def scan_text(rel: str, text: str) -> list[dict[str, object]]:
    return scan_lines(rel, text.splitlines())


def _iter_gz_lines(path: Path) -> Iterator[str]:
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            yield line


_PDF_STREAM = re.compile(rb">>\s*stream\r?\n")
_PDF_LITERAL = re.compile(rb"\((?:\\.|[^\\()])*\)", re.S)
_PDF_HEXSTR = re.compile(rb"<([0-9A-Fa-f\s]{4,})>")
_PDF_SKIP_DICT = re.compile(rb"/Length1|/Length2|/FontFile|/Type1C|/CIDFontType0C|/OpenType|/Subtype\s*/Image|/Type\s*/XRef|/DCTDecode|/JPXDecode")


def _pdf_unescape(lit: bytes) -> str:
    body = lit[1:-1]
    out = bytearray()
    i = 0
    while i < len(body):
        c = body[i]
        if c == 0x5C and i + 1 < len(body):  # backslash escape
            n = body[i + 1]
            if 0x30 <= n <= 0x37:
                j = i + 1
                while j < len(body) and j < i + 4 and 0x30 <= body[j] <= 0x37:
                    j += 1
                out.append(int(body[i + 1:j], 8) & 0xFF)
                i = j
                continue
            out.append({0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12}.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return _pdf_decode_bytes(bytes(out))


def _pdf_decode_bytes(b: bytes) -> str:
    if b.startswith(b"\xfe\xff"):
        return b[2:].decode("utf-16-be", errors="replace")
    return b.decode("latin-1")


def pdf_structural_text(raw: bytes) -> str:
    """Metadata-level text of a PDF: everything outside stream bodies, plus inflated
    non-font / non-image streams (object streams, outlines, annotations, page content),
    plus every decoded string literal (UTF-16 bookmarks / Info entries included).
    Embedded font programs and images are skipped: they are binary and produce random
    pattern hits without carrying any human-readable text."""
    import zlib

    chunks: list[bytes] = []
    pos = 0
    for m in _PDF_STREAM.finditer(raw):
        if m.start() < pos:
            continue  # match fell inside a previous stream body
        start = m.end()
        end = raw.find(b"endstream", start)
        if end < 0:
            break
        chunks.append(raw[pos:start])
        pos = end
        d = raw[max(0, raw.rfind(b" obj", 0, m.start())):m.start() + 2]
        if _PDF_SKIP_DICT.search(d):
            continue
        body = raw[start:end]
        if b"/FlateDecode" in d:
            try:
                body = zlib.decompressobj().decompress(body)
            except zlib.error:
                continue
        elif b"/Filter" in d:
            continue
        chunks.append(body)
    chunks.append(raw[pos:])
    blob = b"\n".join(chunks)
    parts = [blob.decode("latin-1")]
    parts += [_pdf_unescape(x) for x in _PDF_LITERAL.findall(blob)]
    for hx in _PDF_HEXSTR.findall(blob):
        h = re.sub(rb"\s", b"", hx)
        if len(h) % 2 == 0:
            try:
                parts.append(_pdf_decode_bytes(bytes.fromhex(h.decode("ascii"))))
            except ValueError:
                pass
    return "\n".join(parts)


def _pdftotext(path: Path) -> str | None:
    exe = shutil.which("pdftotext")
    if exe is None:
        return None
    proc = subprocess.run([exe, "-enc", "UTF-8", str(path), "-"], capture_output=True, check=False, timeout=600)
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


FORBIDDEN_CALLS = frozenset({"eval", "exec", "compile", "__import__"})
FORBIDDEN_MODULES = frozenset({"pickle", "cPickle", "dill", "marshal", "shelve", "neo4j", "py2neo"})


def audit_python(rel: str, source: str) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    try:
        tree = ast.parse(source, filename=rel)
    except SyntaxError as exc:
        return [{"file": rel, "line": exc.lineno or 0, "rule": "PY_SYNTAX_ERROR"}]
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            name = ""
            if isinstance(fn, ast.Name):
                name = fn.id  # bare eval(...), exec(...), compile(...), __import__(...)
            elif isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id == "builtins":
                name = fn.attr  # builtins.eval(...) etc.  (re.compile is fine)
            if name in FORBIDDEN_CALLS:
                out.append({"file": rel, "line": node.lineno, "rule": f"PY_FORBIDDEN_CALL_{name}"})
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    out.append({"file": rel, "line": node.lineno, "rule": "PY_SHELL_TRUE"})
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in FORBIDDEN_MODULES:
                    out.append({"file": rel, "line": node.lineno, "rule": f"PY_FORBIDDEN_IMPORT_{a.name}"})
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in FORBIDDEN_MODULES:
                out.append({"file": rel, "line": node.lineno, "rule": f"PY_FORBIDDEN_IMPORT_{node.module}"})
    return out


def iter_repo_files(root: Path) -> Iterator[Path]:
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(root).parts
        if rel_parts and rel_parts[0] == ".git":
            continue
        yield p


def scan_repo(root: Path, require_pdftotext: bool = True) -> dict[str, object]:
    root = root.resolve()
    violations: list[dict[str, object]] = []
    stats = {"files": 0, "bytes": 0, "gz_files": 0, "pdf_files": 0, "py_files": 0, "max_file_bytes": 0,
             "max_file": ""}
    for p in iter_repo_files(root):
        rel = p.relative_to(root).as_posix()
        size = p.stat().st_size
        stats["files"] += 1
        stats["bytes"] += size
        if size > stats["max_file_bytes"]:
            stats["max_file_bytes"], stats["max_file"] = size, rel
        if size > MAX_FILE_BYTES:
            violations.append({"file": rel, "line": 0, "rule": "FILE_TOO_LARGE"})
        # Path names themselves are scanned too.
        violations += scan_text(rel + " [path]", rel)
        suffix = p.suffix.lower()
        if suffix == ".gz":
            stats["gz_files"] += 1
            violations += scan_lines(rel, _iter_gz_lines(p))
            continue
        raw = p.read_bytes()
        if suffix == ".pdf":
            stats["pdf_files"] += 1
            violations += scan_text(rel + " [pdf-structure]", pdf_structural_text(raw))
            txt = _pdftotext(p)
            if txt is None:
                if require_pdftotext:
                    violations.append({"file": rel, "line": 0, "rule": "PDFTOTEXT_UNAVAILABLE"})
            else:
                violations += scan_text(rel + " [pdftotext]", txt)
            continue
        text = raw.decode("utf-8", errors="replace")
        violations += scan_text(rel, text)
        if suffix == ".py":
            stats["py_files"] += 1
            violations += audit_python(rel, text)
    verdict = "CLEAN_ZERO_LEAK" if not violations else "VIOLATIONS_FOUND"
    return {"verdict": verdict, "violation_count": len(violations), "violations": violations[:500], "stats": stats}


def main() -> int:
    ap = argparse.ArgumentParser(description="Zero-leak + integrity scanner")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--json", default="", help="optional path for a JSON report")
    ap.add_argument("--allow-missing-pdftotext", action="store_true")
    args = ap.parse_args()
    rep = scan_repo(Path(args.root), require_pdftotext=not args.allow_missing_pdftotext)
    st = rep["stats"]
    print(f"files={st['files']} bytes={st['bytes']} gz={st['gz_files']} pdf={st['pdf_files']} py={st['py_files']} "
          f"max_file={st['max_file']} ({st['max_file_bytes'] / 1048576:.2f} MiB)")
    for v in rep["violations"][:100]:
        print(f"  VIOLATION {v['rule']}: {v['file']}:{v['line']}")
    print(f"VERDICT: {rep['verdict']} ({rep['violation_count']} violations)")
    if args.json:
        Path(args.json).write_text(json.dumps(rep, indent=2), encoding="utf-8")
    return 0 if rep["verdict"] == "CLEAN_ZERO_LEAK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
