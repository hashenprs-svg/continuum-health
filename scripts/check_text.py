"""Founder rule and I24 wording check.

Scans created .md, .html, .js, .css, .json and .py files for the em dash character, scans
documents (.md) for two hyphens in a row outside code blocks, and scans documents, interface
files and evaluation output for wording that over claims (instant, real time, delivered, received).
Exit code 1 if anything is found. Run from the project root: python scripts/check_text.py
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GIVEN = {"OPUS_EXECUTION_DIRECTIVE.md", "EXECUTION_ADDENDUM_002.md"}  # supplied to us, not created here
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "data", "dist", ".pytest_cache"}
WORDING_EXEMPT = {"DIRECTIVE_003.md"}  # founder's verbatim text: still scanned for em dash and double hyphens
EXT = (".md", ".html", ".js", ".css", ".json", ".py")
EM = chr(0x2014)
WORDING = re.compile(r"\b(instant(ly)?|real[ -]?time|delivered|received)\b", re.I)


def files():
    for d, dirs, fs in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in fs:
            if f.endswith(EXT) and f not in GIVEN:
                yield os.path.join(d, f)


def main():
    em = dbl = word = 0
    scanned = 0
    for p in files():
        rel = os.path.relpath(p, ROOT)
        scanned += 1
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        n = text.count(EM)
        if n:
            em += n
            print(f"EM DASH x{n}: {rel}")
        if p.endswith(".md"):
            in_code = False
            for i, line in enumerate(text.splitlines(), 1):
                if line.strip().startswith("```"):
                    in_code = not in_code
                    continue
                stripped = re.sub(r"`[^`]*`", "", line)
                if not in_code and "--" in stripped:
                    dbl += 1
                    print(f"DOUBLE HYPHEN: {rel}:{i}")
        if p.endswith((".md", ".html", ".js")) and rel != os.path.join("scripts", "check_text.py") and rel not in WORDING_EXEMPT:
            for i, line in enumerate(text.splitlines(), 1):
                if WORDING.search(line):
                    word += 1
                    print(f"WORDING: {rel}:{i}: {line.strip()[:120]}")
    print(f"Scanned {scanned} files. Em dash characters: {em}. Double hyphens in documents: {dbl}. Over claiming wording hits: {word}.")
    return 1 if (em or dbl or word) else 0


if __name__ == "__main__":
    sys.exit(main())
