#!/usr/bin/env python3
"""Reading log built from agent notes files, and the size of a planned run.

  readlog.py summary notes-121-140.md notes-141-160.md notes-293-verify.md
  readlog.py plan --from 121 --to 320                 # entries: blocks of 20
  readlog.py plan --from 121 --to 320 --kind headings # mapping: blocks of 50

`summary` reads the agent notes files (references/schema.md, «Agent notes
file») — readers keep them, so the log does not depend on what an agent
says in its report: which images were read, which only partly, which are
left, and by which model. The lines «Перше читання: …» and «Друге
читання: …» for the transcription report come from here.

`plan` says how many images a run has, how many blocks that is (one agent
per block, one after another), and whether it is over the 30-image limit
that needs the person's yes first (rodovid-case, step 3).
"""
from __future__ import annotations

import argparse
import json
import math
import signal
import sys
from collections import OrderedDict


def setup_console():
    """UTF-8 output on any console (Windows cp1252/cp866 included) and quiet
    exit on a closed pipe where the platform has SIGPIPE (not on Windows)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)


setup_console()

import agent_notes  # noqa: E402  (same folder)

BLOCK = {"entries": 20, "headings": 50}
LIMIT = 30


def fail(message: str, code: int = 2):
    print(" ".join(str(message).split()), file=sys.stderr)
    raise SystemExit(code)


def ranges(nums) -> str:
    """[121, 122, 123, 125] -> '121–123, 125'."""
    nums = sorted(set(n for n in nums if n is not None))
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append(f"{start}–{prev}" if prev != start else str(start))
            start = prev = n
    if start is not None:
        out.append(f"{start}–{prev}" if prev != start else str(start))
    return ", ".join(out) or "—"


def file_summary(n: agent_notes.Notes) -> dict:
    read = [i["number"] for i in n.images if i["status"] == "read"]
    partly = [i["number"] for i in n.images if i["status"] == "partly"]
    not_read = [i["number"] for i in n.images if i["status"] == "not_read"]
    declared = n.declared_range()
    done = set(read) | set(partly)
    left = set(not_read) | set(agent_notes.expand_ranges(n.left))
    if declared:
        left |= {x for x in range(declared[0], declared[1] + 1) if x not in done}
    return {"file": n.path, "source": n.header.get("source", ""), "dgs": n.header.get("dgs", ""),
            "range": n.header.get("images", ""), "kind": agent_notes.KIND_UA.get(n.kind, n.kind or "?"),
            "kind_code": n.kind, "model": n.model, "agent": n.header.get("agent", ""),
            "read": sorted(set(read)), "partly": sorted(set(partly)), "not_read": sorted(set(not_read)),
            "left": sorted(left - done), "fields": len(n.fields)}


def summary(paths) -> dict:
    files = []
    for p in paths:
        try:
            files.append(file_summary(agent_notes.read_notes(p)))
        except agent_notes.NotesError as e:
            fail(str(e))
    by_source = OrderedDict()
    for f in files:
        s = by_source.setdefault(" ".join((f["source"] or "?").split()),
                                 {"first": {}, "second": {}, "other": {}, "partly": set(), "left": set(),
                                  "done": set()})
        role = "first" if f["kind_code"] in ("first", "surname", "full", "mapping") else (
            "second" if f["kind_code"] == "second" else "other")
        model = f["model"] or "модель не вказано"
        s[role].setdefault(model, set()).update(f["read"] + f["partly"])
        s["partly"].update(f["partly"])
        s["done"].update(f["read"] + f["partly"])
        s["left"].update(f["left"])
    sources = []
    for name, s in by_source.items():
        first_models = sorted(s["first"])
        second_models = sorted(s["second"])
        fam = agent_notes.model_family
        same = bool({fam(m) for m in first_models} & {fam(m) for m in second_models})
        sources.append({
            "source": name,
            "first_reading": {m: ranges(v) for m, v in s["first"].items()},
            "second_reading": {m: ranges(v) for m, v in s["second"].items()},
            "partly": sorted(s["partly"]), "left": sorted(s["left"] - s["done"]),
            "not_independent": same,
            "line_first": "Перше читання: " + ("; ".join(f"{m} (зн. {ranges(s['first'][m])})"
                                                        for m in first_models) or "не робилось"),
            "line_second": "Друге читання: " + ("; ".join(f"{m} (зн. {ranges(s['second'][m])})"
                                                         for m in second_models) or "не робилось")
                           + (" — не незалежне" if same else ""),
        })
    return {"files": files, "sources": sources}


def render_summary(res, out):
    out.write("# Журнал читання\n\n| Файл | Вид читання | Модель | Прочитано | Частково | Не прочитано | Лишилося |\n"
              "|---|---|---|---|---|---|---|\n")
    for f in res["files"]:
        out.write(f"| {f['file']} | {f['kind']} | {f['model'] or '—'} | {ranges(f['read'])} | "
                  f"{ranges(f['partly'])} | {ranges(f['not_read'])} | {ranges(f['left'])} |\n")
    for s in res["sources"]:
        out.write(f"\n## {s['source']}\n\n{s['line_first']}\n{s['line_second']}\n")
        if s["partly"]:
            out.write(f"Частково читається (у «Що лишилося»): зн. {ranges(s['partly'])}\n")
        out.write(f"Лишилося прочитати: {ranges(s['left'])}\n")


def plan(first, last, kind="entries", block=None) -> dict:
    if last < first:
        fail(f"--to ({last}) менше за --from ({first}).")
    size = block or BLOCK[kind]
    images = last - first + 1
    blocks = [(a, min(a + size - 1, last)) for a in range(first, last + 1, size)]
    return {"from": first, "to": last, "images": images, "kind": kind, "block": size,
            "blocks": len(blocks), "ranges": [f"{a}–{b}" if a != b else str(a) for a, b in blocks],
            "over_limit": images > LIMIT}


def render_plan(res, out):
    what = "лише заголовки" if res["kind"] == "headings" else "записи"
    out.write(f"Знімків: {res['images']} (зн. {res['from']}–{res['to']}), читаються {what}.\n")
    out.write(f"Блоків по {res['block']}: {math.ceil(res['images'] / res['block'])} — "
              f"{', '.join(res['ranges'])}. Один агент на блок, блоки по черзі, один читач на браузер.\n")
    if res["over_limit"]:
        out.write(f"Понад {LIMIT} знімків: спершу скажіть людині обсяг, крок драбини читання, що він може "
                  "дати і дешевшу альтернативу — і дочекайтеся «так» (rodovid-case, крок 3).\n")
    else:
        out.write(f"Не більше {LIMIT} знімків: окремої згоди на обсяг не треба.\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("summary", help="what was read, partly read and left, by which model")
    p.add_argument("files", nargs="+", help="agent notes files")
    p.add_argument("--format", choices=["md", "json"], default="md")
    p = sub.add_parser("plan", help="size of a planned run: images, blocks, over 30?")
    p.add_argument("--from", dest="first", type=int, required=True)
    p.add_argument("--to", dest="last", type=int, required=True)
    p.add_argument("--kind", choices=list(BLOCK), default="entries",
                   help="entries (blocks of 20) or headings (mapping, blocks of 50)")
    p.add_argument("--block", type=int, help="block size, if not the default")
    p.add_argument("--format", choices=["md", "json"], default="md")
    a = ap.parse_args(argv)
    if a.cmd == "summary":
        res = summary(a.files)
        render = render_summary
    else:
        if a.block is not None and a.block < 1:
            fail("--block має бути додатним числом.")
        res = plan(a.first, a.last, a.kind, a.block)
        render = render_plan
    if a.format == "json":
        json.dump(res, sys.stdout, ensure_ascii=False, indent=1)
        sys.stdout.write("\n")
    else:
        render(res, sys.stdout)


if __name__ == "__main__":
    main()
