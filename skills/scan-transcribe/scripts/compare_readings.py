#!/usr/bin/env python3
"""Compare two readings of the same entries, field by field.

  compare_readings.py first-121-140.md second-293.md
  compare_readings.py first.md second.md --decisive Отец,Мать --out справа-звірка-E007.json

Both files are agent notes files (references/schema.md, «Agent notes
file»): the first reading and the blind second reading. Fields are matched
by image, entry and field name. Before comparing, ѣ/е, і/и, ѳ/ф, ѵ/и, ё/е,
a final ъ and letter case are folded, so modern and old spelling do not
count as a disagreement; numbers are compared as numbers (020 = 20).

Decisive fields are the ones named with --decisive, or by default every
field the second reader read (the blind reader is given only the fields a
conclusion rests on). The comparison is «без розбіжностей» only when every
decisive field was read by both, the values agree, neither reading marks
it «(?)», and the two readings were made by different models. The JSON
written with --out is the comparison file that the evidence ledger asks for
(`compare_file`) before it accepts «підтверджено» checked by an agent.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import sys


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

FORMAT_VERSION = 1
_FOLD = str.maketrans({"ѣ": "е", "і": "и", "ї": "и", "ѳ": "ф", "ѵ": "и", "ё": "е"})
_UNCERTAIN = re.compile(r"\(\?\)|\[\?\]")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def fail(message: str, code: int = 2):
    print(" ".join(str(message).split()), file=sys.stderr)
    raise SystemExit(code)


def fold(value) -> str:
    """Comparable form of a reading."""
    t = _UNCERTAIN.sub(" ", str(value or "")).lower().translate(_FOLD)
    t = re.sub(r"ъ\b", "", t)
    t = re.sub(r"[«»\"'’ʼ.,;:]+", " ", t)
    t = " ".join(t.split())
    return "" if t in ("—", "-", "–") else t


def same(a, b) -> bool:
    fa, fb = fold(a), fold(b)
    if _NUMBER.fullmatch(fa.replace(" ", "")) and _NUMBER.fullmatch(fb.replace(" ", "")):
        return float(fa.replace(" ", "").replace(",", ".")) == float(fb.replace(" ", "").replace(",", "."))
    return fa == fb


def model_family(text) -> str:
    """'claude-xyz-5-2' / 'Xyz 5.2' / 'xyz' -> 'xyz'."""
    t = re.sub(r"claude", " ", str(text or "").lower())
    words = re.findall(r"[a-zа-яіїєґ]+", t)
    return words[0] if words else ""


def _key(f):
    img = f["number"] if f["number"] is not None else f["image"].strip()
    return (str(img), " ".join(f["entry"].lower().split()), " ".join(f["field"].lower().split()))


def compare(first: agent_notes.Notes, second: agent_notes.Notes, decisive=None) -> dict:
    a = {_key(f): f for f in first.fields}
    b = {_key(f): f for f in second.fields}
    wanted = {d.strip().lower() for d in decisive} if decisive else None
    keys = [k for k in b if wanted is None or k[2] in wanted]
    if wanted is not None:
        keys += [k for k in a if k[2] in wanted and k not in b]
    agreed, differ, uncertain, missing = [], [], [], []
    for k in keys:
        fa, fb = a.get(k), b.get(k)
        place = {"image": k[0], "entry": (fa or fb)["entry"], "field": (fa or fb)["field"]}
        if fa is None or fb is None:
            missing.append(dict(place, first=fa["value"] if fa else None, second=fb["value"] if fb else None))
            continue
        if not same(fa["value"], fb["value"]):
            differ.append(dict(place, first=fa["value"], second=fb["value"],
                               obstacle=" / ".join(x for x in (fa["obstacle"], fb["obstacle"])
                                                   if x and x not in ("—", "-"))))
            continue
        if _UNCERTAIN.search(fa["value"]) or _UNCERTAIN.search(fb["value"]):
            uncertain.append(dict(place, first=fa["value"], second=fb["value"]))
            continue
        agreed.append(dict(place, value=fb["value"]))
    m1, m2 = first.model, second.model
    independent = bool(m1 and m2 and model_family(m1) != model_family(m2))
    ok = independent and not differ and not uncertain and not missing and bool(agreed)
    return {"format": FORMAT_VERSION, "first": first.path, "second": second.path,
            "first_model": m1, "second_model": m2, "independent": independent,
            "second_kind": agent_notes.KIND_UA.get(second.kind, second.kind),
            "decisive": sorted({k[2] for k in keys}), "agreed": agreed, "disagreements": differ,
            "uncertain": uncertain, "missing": missing, "ok": ok}


def render_md(res, out):
    out.write(f"Перше читання: {res['first_model'] or 'модель не вказано'}\n")
    out.write(f"Друге читання: {res['second_model'] or 'модель не вказано'}"
              f"{'' if res['independent'] else ' — не незалежне'}\n\n")
    if res["disagreements"]:
        out.write("## Розбіжності\n\n| Поле | Читання 1 | Читання 2 | Знімок | Запис | Що заважало читати |\n"
                  "|---|---|---|---|---|---|\n")
        for d in res["disagreements"]:
            out.write(f"| {d['field']} | {d['first']} | {d['second']} | {d['image']} | {d['entry']} | "
                      f"{d['obstacle'] or '—'} |\n")
        out.write("\nНе вибирайте прочитання самі: покажіть таблицю людині, поле лишається «(?)», "
                  "доки його не вирішить людина або нове збільшене читання.\n\n")
    if res["uncertain"]:
        out.write("## Збігаються, але з «(?)»\n\n")
        for d in res["uncertain"]:
            out.write(f"- {d['field']} (зн. {d['image']}, запис {d['entry']}): «{d['first']}» / «{d['second']}»\n")
        out.write("\n")
    if res["missing"]:
        out.write("## Прочитано лише в одному з читань\n\n")
        for d in res["missing"]:
            out.write(f"- {d['field']} (зн. {d['image']}, запис {d['entry']}): "
                      f"«{d['first'] or '—'}» / «{d['second'] or '—'}»\n")
        out.write("\n")
    total = len(res["agreed"]) + len(res["disagreements"]) + len(res["uncertain"]) + len(res["missing"])
    out.write(f"Збіглося вирішальних полів: {len(res['agreed'])} з {total}.\n")
    if res["ok"]:
        out.write("Висновок: без розбіжностей у вирішальних полях, читали різні моделі.\n")
    else:
        why = []
        if not res["independent"]:
            why.append("та сама модель або модель не вказано")
        if res["disagreements"]:
            why.append(f"розбіжностей: {len(res['disagreements'])}")
        if res["uncertain"]:
            why.append(f"з «(?)»: {len(res['uncertain'])}")
        if res["missing"]:
            why.append(f"прочитано не обома: {len(res['missing'])}")
        if not res["agreed"]:
            why.append("немає жодного спільного поля")
        out.write("Висновок: для «підтверджено» не досить — " + "; ".join(why) + ".\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("first", help="notes file of the first reading")
    ap.add_argument("second", help="notes file of the blind second reading")
    ap.add_argument("--decisive", help="comma-separated field names a conclusion rests on "
                                       "(default: every field of the second reading)")
    ap.add_argument("--out", help="write the comparison file (JSON) for the ledger's compare_file")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    a = ap.parse_args(argv)
    try:
        first, second = agent_notes.read_notes(a.first), agent_notes.read_notes(a.second)
    except agent_notes.NotesError as e:
        fail(str(e))
    if not first.fields or not second.fields:
        fail(f"У {a.first if not first.fields else a.second} немає таблиці «Поля» — нема чого порівнювати.")
    res = compare(first, second, a.decisive.split(",") if a.decisive else None)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
    if a.format == "json":
        json.dump(res, sys.stdout, ensure_ascii=False, indent=1)
        sys.stdout.write("\n")
    else:
        render_md(res, sys.stdout)
        if a.out:
            sys.stdout.write(f"Файл звірки: {a.out}\n")


if __name__ == "__main__":
    main()
