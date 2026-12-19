#!/usr/bin/env python3
"""Write the shared «Common rules» block into every SKILL.md.

The block's only source is tools/common-rules.md. Each SKILL.md holds a
copy between the markers below; edit the source and run

  python3 tools/sync_common.py          # rewrite the copies
  python3 tools/sync_common.py --check  # exit 1 if a copy differs (tests, CI)

A SKILL.md without markers gets them around its existing
«## Common rules (all rodovid-agent skills)» section on the first run.
This tool is for maintainers; it is not part of the installed plugin.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "tools", "common-rules.md")
START = ("<!-- common-rules:start — generated from tools/common-rules.md by "
         "tools/sync_common.py; edit the source, not this copy -->")
END = "<!-- common-rules:end -->"
HEADING = "## Common rules (all rodovid-agent skills)"
BLOCK_RE = re.compile(re.escape("<!-- common-rules:start") + r".*?" + re.escape(END), re.S)


def source_block() -> str:
    with open(SOURCE, encoding="utf-8") as fh:
        return fh.read().strip("\n")


def wrapped(block: str) -> str:
    return f"{START}\n{block}\n{END}"


def skill_files():
    return sorted(glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md")))


def copy_in(text: str):
    """The block currently in a SKILL.md (between markers), or None."""
    m = BLOCK_RE.search(text)
    if not m:
        return None
    inner = m.group(0)
    inner = inner[inner.index("\n") + 1:]
    return inner[: inner.rindex(END)].strip("\n")


def legacy_span(text: str):
    """Start and end of an unmarked «Common rules» section: the heading and
    the bullet list under it."""
    i = text.find(HEADING)
    if i < 0:
        return None
    lines = text[i:].split("\n")
    end = 1
    for n, line in enumerate(lines[1:], start=1):
        if line.startswith("- ") or line.startswith("  ") or not line.strip():
            end = n + 1
            continue
        break
    while end > 1 and not lines[end - 1].strip():
        end -= 1
    return i, i + len("\n".join(lines[:end]))


def sync(check=False) -> int:
    block = source_block()
    bad = []
    for path in skill_files():
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        if BLOCK_RE.search(text):
            new = BLOCK_RE.sub(lambda m: wrapped(block), text, count=1)
        else:
            span = legacy_span(text)
            if not span:
                bad.append(f"{os.path.relpath(path, ROOT)}: немає блоку «Common rules»")
                continue
            new = text[:span[0]] + wrapped(block) + text[span[1]:]
        if new != text:
            if check:
                bad.append(f"{os.path.relpath(path, ROOT)}: блок відрізняється від tools/common-rules.md")
            else:
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(new)
                print(f"оновлено {os.path.relpath(path, ROOT)}")
    for line in bad:
        print(line, file=sys.stderr)
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="only compare, change nothing")
    a = ap.parse_args(argv)
    raise SystemExit(sync(a.check))


if __name__ == "__main__":
    main()
