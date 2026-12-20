#!/usr/bin/env python3
"""Which church / book / month is actually covered by the indexes?

Run before concluding that a person is "not there": a missing month or a
missing church means the index cannot answer the question.

  coverage.py DIR
  coverage.py DIR --kind народження --church Троиц
  coverage.py DIR --format json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict

from rodovid_common import iter_records, month_number, parse_kinds


KIND_UA = {"birth": "народження", "marriage": "шлюби", "death": "смерті"}


def month_of(rec):
    m = month_number(rec.get("Месяц"))
    if m:
        return m
    d = str(rec.get("Дата рождения", "Дата", "Дата смерти") or "")
    if len(d) >= 7 and d[5:7].isdigit():
        return int(d[5:7])
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--kind", action="append",
                    help="народження / шлюби / смерті (рождения / браки / смерти, birth / marriage / death)")
    ap.add_argument("--church")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    args = ap.parse_args(argv)

    counts = defaultdict(lambda: defaultdict(int))
    unknown = defaultdict(int)
    labels = {}
    kinds = parse_kinds(args.kind)
    for rec in iter_records(args.paths, kinds):
        if rec.kind not in KIND_UA:      # household lists and other sheets have no months
            continue
        church = rec.church or "?"
        if args.church and args.church.lower() not in church.lower():
            continue
        key = (rec.year, KIND_UA[rec.kind], rec.church_key)
        labels.setdefault(rec.church_key, church)
        m = month_of(rec)
        if m:
            counts[key][m] += 1
        else:
            unknown[key] += 1

    rows = []
    for key in sorted(set(counts) | set(unknown)):
        row = counts[key]
        rows.append({"year": key[0], "kind": key[1], "church": labels[key[2]],
                     "months": {i: row[i] for i in range(1, 13) if i in row},
                     "no_month": unknown.get(key, 0),
                     "missing": [i for i in range(1, 13) if i not in row]})
    if args.format == "json":
        json.dump(rows, sys.stdout, ensure_ascii=False, indent=1, default=str)
        sys.stdout.write("\n")
        return
    out = sys.stdout
    out.write("# Покриття індексів (записів за місяць)\n\n")
    out.write("| Рік | Книга | Церква | " + " | ".join(str(i) for i in range(1, 13)) +
              " | без міс. | Пропущені місяці |\n|" + "---|" * 17 + "\n")
    for r in rows:
        cells = [str(r["months"].get(i, "·")) for i in range(1, 13)]
        miss = ", ".join(str(i) for i in r["missing"]) if r["missing"] else "—"
        if r["kind"] == "шлюби" and r["missing"]:
            miss += " (у шлюбах пропуски в піст — норма)"
        out.write(f"| {r['year']} | {r['kind']} | {r['church']} | " + " | ".join(cells) +
                  f" | {r['no_month'] or '·'} | {miss} |\n")
    out.write("\nЦерква без місяців народжень/смертей — найчастіше втрачені аркуші або "
              "непрочитані знімки, а не відсутність подій. Шлюби не вінчали у пости "
              "(березень, грудень часто порожні).\n")


if __name__ == "__main__":
    main()
