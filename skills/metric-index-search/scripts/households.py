#!/usr/bin/env python3
"""Line up households across censuses and confession registers.

  households.py DIR
  households.py DIR --surname Шульга --tolerance 2
  households.py DIR --place Вибли --format json

Reads the sheet «Двори» of index workbooks (one row per person: Джерело,
Рік, Місце, № двору, Особа, Роль у дворі, Вік, Стан, Примітка, Файл —
see scan-transcribe/references/schema.md). Households of the same place in
successive years are paired by who lives in them: the same given name
(variants and cases folded: Иван = Іван = Иоанн) and an age that grew by
the years between the two lists. For each line of households the report
shows every person's age in each year, who appeared and who disappeared,
and flags a person whose age is off by more than the tolerance — reasoning
pattern 5 (ages give the birth year ±2): a larger gap means a misread digit
or another person of the same name.

A paired household is a lead (reasoning pattern 6, household continuity),
not a proof: check the scans of both lists before any claim.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict

from rodovid_common import (expand_paths, fail, match_surname, nominative_given, norm,
                            open_workbook, person_parts, tokens)

HEAD_RE = re.compile(r"голов|глав|хозя|господар|head", re.I)


def parse_age(age):
    """'40' -> 40; '4 мес.' / '3 нед.' -> 0; '?' / '' -> None."""
    a = str(age or "").strip().lower()
    m = re.match(r"(\d+)", a)
    if not m:
        return None
    if re.search(r"мес|міс|нед|тиж|дн", a):
        return 0
    return int(m.group(1))


def given_key(name: str) -> str:
    g = person_parts(name)[0]
    if not g:
        words = [t for t in tokens(name) if len(t) > 1]
        g = words[0] if words else ""
    return nominative_given(g) if g else ""


def read_households(paths):
    """{(source, year, place, number): household} from every «Двори» sheet."""
    out = {}
    for path in expand_paths(paths):
        wb = open_workbook(path)
        for ws in wb.worksheets:
            if ws.title.strip().lower() not in ("двори", "дворы"):
                continue
            header = None
            for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
                if header is None:
                    if row and any(row):
                        header = [str(c).strip() if c is not None else f"col{j}" for j, c in enumerate(row)]
                    continue
                if not row or not any(c not in (None, "") for c in row):
                    continue
                d = dict(zip(header, row))
                year = str(d.get("Рік") or "").strip()[:4]
                if not year.isdigit() or not d.get("Особа"):
                    continue
                key = (str(d.get("Джерело") or "").strip(), int(year), str(d.get("Місце") or "").strip(),
                       str(d.get("№ двору") or "").strip())
                h = out.setdefault(key, {"source": key[0], "year": key[1], "place": key[2], "no": key[3],
                                         "persons": []})
                h["persons"].append({"name": str(d["Особа"]).strip(), "role": str(d.get("Роль у дворі") or ""),
                                     "age": parse_age(d.get("Вік")), "age_raw": d.get("Вік"),
                                     "estate": d.get("Стан") or "", "file": d.get("Файл") or "",
                                     "key": given_key(str(d["Особа"])), "row": i, "workbook": path})
        wb.close()
    return out


def match_persons(a, b, years, tol):
    """Pair the people of household a (earlier) with household b (later).
    Returns (pairs, score): pairs are (pa, pb, gap or None)."""
    cands = []
    for i, pa in enumerate(a["persons"]):
        for j, pb in enumerate(b["persons"]):
            if not pa["key"] or pa["key"] != pb["key"]:
                continue
            gap = None
            if pa["age"] is not None and pb["age"] is not None:
                gap = pb["age"] - (pa["age"] + years)
            cands.append((abs(gap) if gap is not None else tol + 0.5, i, j, gap))
    cands.sort()
    used_a, used_b, pairs, score, good = set(), set(), [], 0.0, 0
    for _, i, j, gap in cands:
        if i in used_a or j in used_b:
            continue
        used_a.add(i)
        used_b.add(j)
        pa, pb = a["persons"][i], b["persons"][j]
        pairs.append((pa, pb, gap))
        if gap is not None and abs(gap) <= tol:
            score += 1
            good += 1
        else:
            score += 0.3
        if HEAD_RE.search(pa["role"]) and HEAD_RE.search(pb["role"]):
            score += 0.5
    return pairs, (score if good else 0.0)


def line_up(households, tol, min_score=1.0):
    by_place = defaultdict(lambda: defaultdict(list))
    for h in households.values():
        by_place[norm(h["place"])][(h["year"], h["source"])].append(h)
    lines, links = [], {}
    for place, snaps in by_place.items():
        order = sorted(snaps)
        for (y1, s1), (y2, s2) in zip(order, order[1:]):
            scored = []
            for a in snaps[(y1, s1)]:
                for b in snaps[(y2, s2)]:
                    pairs, score = match_persons(a, b, y2 - y1, tol)
                    if score >= min_score:
                        scored.append((score, id(a), id(b), a, b, pairs))
            scored.sort(key=lambda x: -x[0])
            taken_a, taken_b = set(), set()
            for score, ia, ib, a, b, pairs in scored:
                if ia in taken_a or ib in taken_b:
                    continue
                taken_a.add(ia)
                taken_b.add(ib)
                links[ia] = (b, pairs, score)
    later = {id(b) for b, _, _ in links.values()}
    for h in sorted(households.values(), key=lambda h: (norm(h["place"]), h["year"], h["no"])):
        if id(h) in later:
            continue
        chain, steps = [h], []
        while id(chain[-1]) in links:
            nxt, pairs, score = links[id(chain[-1])]
            steps.append((pairs, score))
            chain.append(nxt)
        lines.append((chain, steps))
    return lines


def describe(chain, steps, tol):
    """Rows of people across the chain, who appeared/disappeared, age flags."""
    people = []           # list of dicts: snapshot index -> person
    index = {}            # id(person) -> row number
    for k, h in enumerate(chain):
        for p in h["persons"]:
            if id(p) not in index:
                index[id(p)] = len(people)
                people.append({k: p})
        if k + 1 < len(chain):
            for pa, pb, gap in steps[k][0]:
                row = index[id(pa)]
                people[row][k + 1] = pb
                index[id(pb)] = row
    appeared, disappeared, flags = [], [], []
    for k in range(len(chain) - 1):
        h1, h2 = chain[k], chain[k + 1]
        matched_a = {id(pa) for pa, _, _ in steps[k][0]}
        matched_b = {id(pb) for _, pb, _ in steps[k][0]}
        disappeared += [(h1["year"], h2["year"], p) for p in h1["persons"] if id(p) not in matched_a]
        appeared += [(h1["year"], h2["year"], p) for p in h2["persons"] if id(p) not in matched_b]
        for pa, pb, gap in steps[k][0]:
            if gap is not None and abs(gap) > tol:
                expected = pa["age"] + (h2["year"] - h1["year"])
                flags.append(f"{pb['name']}: {pa['age_raw']} р. у {h1['year']} → {pb['age_raw']} р. у "
                             f"{h2['year']} (очікувалось {expected} ±{tol}; різниця {gap:+d}) — помилка "
                             "в цифрі чи інша людина з тим самим іменем?")
    return people, appeared, disappeared, flags


def label(h):
    src = f"{h['source']}, " if h["source"] else ""
    return f"{src}{h['year']}, двір {h['no'] or '?'}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="xlsx files, globs or folders")
    ap.add_argument("--surname", action="append", help="only households where someone bears this surname")
    ap.add_argument("--place", help="substring of the place name")
    ap.add_argument("--tolerance", type=int, default=2,
                    help="allowed age gap in years (reasoning pattern 5: ±2)")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    a = ap.parse_args(argv)
    households = read_households(a.paths)
    if not households:
        fail("Не знайдено аркуша «Двори» з рядками (Рік, Особа) — нема чого зіставляти.")
    if a.place:
        households = {k: h for k, h in households.items() if norm(a.place) in norm(h["place"])}
    lines = line_up(households, a.tolerance)
    if a.surname:
        lines = [(c, s) for c, s in lines
                 if any(match_surname(p["name"], q, "exact") for h in c for p in h["persons"] for q in a.surname)]
    result = []
    for chain, steps in lines:
        people, appeared, disappeared, flags = describe(chain, steps, a.tolerance)
        result.append({
            "place": chain[0]["place"], "households": [label(h) for h in chain],
            "years": [h["year"] for h in chain],
            "people": [{str(chain[k]["year"]): {"name": p["name"], "role": p["role"], "age": p["age_raw"],
                                                 "file": p["file"]} for k, p in row.items()} for row in people],
            "appeared": [{"between": f"{y1}–{y2}", "name": p["name"], "role": p["role"], "age": p["age_raw"]}
                         for y1, y2, p in appeared],
            "disappeared": [{"between": f"{y1}–{y2}", "name": p["name"], "role": p["role"], "age": p["age_raw"]}
                            for y1, y2, p in disappeared],
            "age_flags": flags})
    if a.format == "json":
        json.dump(result, sys.stdout, ensure_ascii=False, indent=1, default=str)
        sys.stdout.write("\n")
        return
    out = sys.stdout
    linked = [r for r in result if len(r["households"]) > 1]
    single = [r for r in result if len(r["households"]) == 1]
    out.write(f"# Двори між переписами\n\nЛіній дворів: {len(linked)}; без пари: {len(single)}. "
              f"Пара — за іменами й приростом віку (допуск ±{a.tolerance}); це зачіпка, не доказ: "
              "звірте скани обох списків.\n\n")
    for r in linked:
        out.write(f"## {r['place']}: " + " → ".join(r["households"]) + "\n\n")
        out.write("| Особа | " + " | ".join(str(y) for y in r["years"]) + " |\n|---|" +
                  "---|" * len(r["years"]) + "\n")
        for row in r["people"]:
            first = next(iter(row.values()))
            cells = []
            for y in r["years"]:
                p = row.get(str(y))
                cells.append(f"{p['age'] if p['age'] not in (None, '') else '?'} ({p['role'] or '—'})" if p else "—")
            out.write(f"| {first['name']} | " + " | ".join(cells) + " |\n")
        if r["appeared"]:
            out.write("\nЗ'явились: " + "; ".join(f"{x['name']} ({x['role'] or '—'}, {x['age'] or '?'}) у "
                                                   f"{x['between']}" for x in r["appeared"]) + "\n")
        if r["disappeared"]:
            out.write("Зникли: " + "; ".join(f"{x['name']} ({x['role'] or '—'}, {x['age'] or '?'}) у "
                                              f"{x['between']}" for x in r["disappeared"]) +
                      " — смерть, шлюб, перехід до іншого двору чи пропуск у списку\n")
        if r["age_flags"]:
            out.write("\n⚠ Вік не сходиться:\n" + "".join(f"- {f}\n" for f in r["age_flags"]))
        out.write("\n")
    if single:
        out.write("## Без пари в інших роках\n\n")
        for r in single:
            names = ", ".join(next(iter(row.values()))["name"] for row in r["people"])
            out.write(f"- {r['place']}: {r['households'][0]} — {names}\n")


if __name__ == "__main__":
    main()
