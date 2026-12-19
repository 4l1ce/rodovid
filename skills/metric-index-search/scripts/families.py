#!/usr/bin/env python3
"""Reconstruct families (sibships) for a surname from metric-book indexes.

Births are grouped by father (given name + patronymic + surname, with name
variants folded: Яков = Иаков = Яків). For every family the report lists the
mothers named, all children with dates and scans, child deaths that name the
same father, the father's own death and his wife's death, and godparents who
recur across the children — recurring godparents and wedding witnesses are
strong evidence of kinship. Every death record with the surname appears in
the report exactly once: attached to a family, or under «Інші смерті з цим
прізвищем».

  families.py DIR --surname Третьяк
  families.py DIR --surname Бугай --mode prefix --min-children 1
  families.py DIR --surname Шульга --father Николай
  families.py DIR --surname Шульга --format json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict


from rodovid_common import (UNCERTAIN_RE, _CHILD_WORDS, _RELATION, canon_given,
                            canon_patronymic, iter_records, match_surname, nominative_given,
                            person_parts, same_surname, surname_key, tokens)



def mother_parts(cell: str):
    text = UNCERTAIN_RE.sub("", str(cell))
    text = re.sub(r"законная жена его|жена его|законная жена", "", text, flags=re.I)
    caps = [t for t in tokens(text) if t[:1].isupper() and len(t) > 1]
    if not caps:
        return "", ""
    return caps[0], caps[1] if len(caps) > 1 else ""


def parse_age_years(age):
    """'4' -> 4; '2 мес.' / '3 нед.' / '5 дн.' -> 0; unknown -> None."""
    a = str(age or "").strip().lower()
    m = re.match(r"(\d+)", a)
    if not m:
        return None
    if re.search(r"мес|нед|дн|час", a):
        return 0
    return int(m.group(1))


def age_text(age) -> str:
    """'45' -> '45 р.'; '3 нед.' stays '3 нед.'; empty -> '? р.'."""
    a = str(age if age is not None else "").strip()
    if not a:
        return "? р."
    return f"{a} р." if re.fullmatch(r"\d+(?:[.,]\d+)?", a) else a


def pkey(given, patr):
    return f"{canon_given(given)}|{canon_patronymic(patr) if patr else ''}"


def full_name(*parts):
    return " ".join(p for p in parts if p)


def new_family():
    return {"names": Counter(), "ranks": Counter(), "mothers": Counter(), "children": [],
            "deaths": [], "own_death": [], "wife_deaths": [], "godparents": Counter(),
            "mother_keys": {}, "no_patronymic": 0}


def find_families(fams, given, patr, surname, mother_key=None):
    """Families whose father matches a (possibly genitive) given name,
    patronymic and surname. Without a patronymic in the record every
    family with that name and surname is a candidate."""
    g = nominative_given(given) if given else ""
    p = canon_patronymic(patr) if patr else ""
    out = []
    for key, f in fams.items():
        kgiven, kpatr = key[0].split("|")
        if not g or kgiven != g or not same_surname(surname, key[1]):
            continue
        if p and kpatr and p != kpatr:
            continue
        out.append(key)
    if mother_key and len(out) > 1:
        by_mother = [k for k in out if mother_key in fams[k]["mother_keys"]]
        if len(by_mother) == 1:
            return by_mother
    return out


def build(args):
    def hit(cell):
        return any(match_surname(cell, q, args.mode, args.threshold) for q in args.surname)

    fams = defaultdict(new_family)
    deaths, marriages = [], []
    other_deaths = []   # (rec, why)
    born = defaultdict(set)   # (child given, father's given, surname) -> birth years
    for rec in iter_records(args.paths):
        d = rec.data
        if rec.kind == "birth" and d.get("Отец") and hit(d["Отец"]):
            g, p, s = person_parts(d["Отец"])
            if not g or (args.father and canon_given(g) != canon_given(args.father)):
                continue
            key = (pkey(g, p), surname_key(s))
            if d.get("Имя") and rec.year.isdigit():
                born[(canon_given(str(d["Имя"]).split("(")[0]), canon_given(g), surname_key(s))].add(int(rec.year))
            f = fams[key]
            f["names"][full_name(g, p, s)] += 1
            rank = str(d.get("Звание отца") or "").strip()
            if rank:
                f["ranks"][rank] += 1
            mg, mp = mother_parts(d.get("Мать") or "")
            f["mother_keys"].setdefault(pkey(mg, mp), f"{mg} {mp}".strip() or "—")
            f["mothers"][f["mother_keys"][pkey(mg, mp)]] += 1
            gp = str(d.get("Восприемники") or "")
            for part in re.split(r";| и ", gp):
                part = part.strip()
                if part:
                    gg, gpatr, gs = person_parts(part)
                    if gg:
                        f["godparents"][full_name(gg, gpatr, gs)] += 1
            f["children"].append({"year": rec.year, "date": rec.date, "name": d.get("Имя"),
                                  "sex": d.get("Пол"), "church": rec.church, "no": rec.number,
                                  "godparents": gp, "image": rec.image_label,
                                  "note": rec.get("Примечания"), "no_patronymic": not p})
        elif rec.kind == "death" and d.get("Умерший") and hit(d["Умерший"]):
            deaths.append(rec)
        elif rec.kind == "marriage" and any(hit(d.get(c) or "") for c in ("Жених", "Невеста")):
            marriages.append(rec)

    # a father written once without his patronymic («Козак Яков Третьяк») joins
    # the only family with the same given name and surname
    for key in [k for k in fams if not k[0].split("|")[1]]:
        kgiven = key[0].split("|")[0]
        cands = [k for k in fams if k != key and k[1] == key[1] and k[0].split("|")[0] == kgiven
                 and k[0].split("|")[1]]
        if len(cands) != 1:
            continue
        src, dst = fams.pop(key), fams[cands[0]]
        for c in src["children"]:
            dst["children"].append(c)
        dst["no_patronymic"] += len(src["children"])
        for fld in ("names", "ranks", "mothers", "godparents"):
            dst[fld].update(src[fld])
        for mk, label in src["mother_keys"].items():
            dst["mother_keys"].setdefault(mk, label)

    # deaths: a child of a father, the father himself, a wife — or other
    for rec in deaths:
        cell = str(rec.data["Умерший"])
        entry = {"year": rec.year, "date": rec.date, "age": rec.get("Возраст"),
                 "image": rec.image_label, "cell": cell, "church": rec.church, "note": ""}
        m = _RELATION.search(cell)
        if m:
            head, rel, dep = cell[:m.start()], m.group(1).lower(), cell[m.end():]
            g, p, s = person_parts(head)
            if not s:
                other_deaths.append((entry, "у записі немає прізвища батька/чоловіка"))
                continue
            dg, dp = mother_parts(dep)
            keys = find_families(fams, g, p, s, pkey(dg, dp) if rel not in _CHILD_WORDS else None)
            if len(keys) == 1:
                if not p:
                    entry["note"] = " (по батькові в записі нема — перевірити)"
                if rel in _CHILD_WORDS:
                    entry["name"] = dep.split()[0] if dep.split() else dep
                    fams[keys[0]]["deaths"].append(entry)
                else:
                    fams[keys[0]]["wife_deaths"].append(entry)
                continue
            if len(keys) > 1:
                names = ", ".join(sorted(fams[k]["names"].most_common(1)[0][0] for k in keys))
                other_deaths.append((entry, f"кілька можливих родин: {names}"))
            else:
                other_deaths.append((entry, "батька/чоловіка немає серед родин з народжень"))
            continue
        g, p, s = person_parts(cell)
        keys = find_families(fams, g, p, s) if (g and s) else []
        if len(keys) == 1:
            if not p:
                entry["note"] = " (по батькові в записі нема — перевірити)"
            fams[keys[0]]["own_death"].append(entry)
        elif len(keys) > 1:
            names = ", ".join(sorted(fams[k]["names"].most_common(1)[0][0] for k in keys))
            other_deaths.append((entry, f"кілька можливих родин: {names}"))
        else:
            other_deaths.append((entry, ""))

    # father's own birth year, when he appears as a child in the same indexes:
    # a father younger than 16 at a child's birth means a misread age, another
    # man of the same name, or a wrong link
    age_flags = []
    for key, f in fams.items():
        kgiven, kpatr = key[0].split("|")
        years = born.get((kgiven, kpatr, key[1])) if kpatr else None
        if not years or len(years) != 1:
            continue
        fb = next(iter(years))
        name = f["names"].most_common(1)[0][0]
        for c in f["children"]:
            if str(c["year"]).isdigit() and int(c["year"]) - fb < 16:
                age_flags.append(f"{name} (нар. {fb}): дитина {c['name']} нар. {c['year']} — "
                                 f"батькові {int(c['year']) - fb}")
        for dd in f["deaths"]:
            age = parse_age_years(dd["age"])
            if age is not None and str(dd["year"]).isdigit():
                cb = int(dd["year"]) - age
                if cb - fb < 16:
                    age_flags.append(f"{name} (нар. {fb}): {dd['name']} помер {dd['year']} у віці "
                                     f"{dd['age']} → нар. бл. {cb}, батькові було б {cb - fb} — "
                                     f"помилка у віці, інший {name.split()[0]} чи хибна прив'язка?")

    shown = [(k, f) for k, f in fams.items() if len(f["children"]) >= args.min_children]
    shown.sort(key=lambda kv: (-len(kv[1]["children"]), kv[0]))
    shown_keys = {k for k, _ in shown}
    for key, f in fams.items():
        if key in shown_keys:
            continue
        for fld in ("deaths", "own_death", "wife_deaths"):
            for e in f[fld]:
                other_deaths.append((e, f"родину {f['names'].most_common(1)[0][0]} не показано "
                                        f"(менше {args.min_children} дітей)"))

    # same mother (given + patronymic) under two different fathers with the same
    # surname usually means one of the fathers' names is misread or written
    # in another form (Григорий / Георгий, Антоний / Андрей)
    by_mother = defaultdict(list)
    for key, f in fams.items():
        for mkey in f["mother_keys"]:
            if mkey.split("|")[1]:
                by_mother[(key[1], mkey)].append(f["names"].most_common(1)[0][0])
    dupes = [(k, sorted(set(v))) for k, v in by_mother.items() if len(set(v)) > 1]

    return {"query": list(args.surname), "families": shown, "dupes": dupes, "age_flags": age_flags,
            "other_deaths": sorted(other_deaths, key=lambda x: (x[0]["year"], x[0]["date"])),
            "marriages": sorted(marriages, key=lambda r: (r.year, r.date))}


def render_md(res, out):
    q = " / ".join(res["query"])
    shown = res["families"]
    out.write(f"# Родини: {q}\n\n{len(shown)} батьків з дітьми в індексах. "
              "Групування за іменем+по батькові батька; збіг імен ≠ одна людина — "
              "перевірте матір, стан (звання) і хрещених.\n\n")
    for key, f in shown:
        name = f["names"].most_common(1)[0][0]
        out.write(f"## {name}\n")
        if len(f["names"]) > 1:
            out.write(f"- Написання: {', '.join(n for n, _ in f['names'].most_common())}\n")
        if f["ranks"]:
            out.write(f"- Стан/звання: {', '.join(f'{r} ×{c}' for r, c in f['ranks'].most_common())}\n")
        out.write(f"- Матері: {', '.join(f'{m} ×{c}' for m, c in f['mothers'].most_common())}\n")
        if len(f["mothers"]) > 1:
            out.write("  - ⚠ кілька матерів: або другий шлюб, або це різні батьки з однаковим іменем\n")
        if f["no_patronymic"]:
            out.write(f"- ⚠ {f['no_patronymic']} запис(ів) без по батькові батька приєднано за іменем і "
                      "прізвищем — перевірити на скані\n")
        out.write("\n| Рік | Дата | Дитина | Стать | Церква | № | Хрещені | Скан |\n"
                  "|---|---|---|---|---|---|---|---|\n")
        for c in sorted(f["children"], key=lambda c: (c["year"], c["date"])):
            mark = " (без по батькові батька)" if c["no_patronymic"] else ""
            out.write(f"| {c['year']} | {c['date']} | {c['name']}{mark} | {c['sex']} | {c['church']} | "
                      f"{c['no']} | {c['godparents']} | {c['image']} |\n")
        if f["deaths"]:
            out.write("\nСмерті дітей з тим самим батьком:\n")
            for dd in sorted(f["deaths"], key=lambda e: (e["year"], e["date"])):
                out.write(f"- {dd['year']} {dd['date']}: {dd['name']}, {age_text(dd['age'])} — «{dd['cell']}» "
                          f"({dd['image']}){dd['note']}\n")
        if f["own_death"]:
            out.write("\nСмерть батька:\n")
            for dd in f["own_death"]:
                out.write(f"- {dd['year']} {dd['date']}: {age_text(dd['age'])} — «{dd['cell']}» "
                          f"({dd['image']}){dd['note']}\n")
        if f["wife_deaths"]:
            out.write("\nСмерть дружини:\n")
            for dd in f["wife_deaths"]:
                out.write(f"- {dd['year']} {dd['date']}: {age_text(dd['age'])} — «{dd['cell']}» "
                          f"({dd['image']}){dd['note']}\n")
        rec_gp = [(g, c) for g, c in f["godparents"].items() if c > 1]
        if rec_gp:
            out.write("\nХрещені, що повторюються: " +
                      "; ".join(f"{g} ×{c}" for g, c in sorted(rec_gp, key=lambda x: -x[1])) + "\n")
        out.write("\n")

    if res["dupes"]:
        out.write("## ⚠ Можливо одна родина під різними іменами батька\n\n")
        for (sur, mkey), fathers in res["dupes"]:
            out.write(f"- мати «{mkey.replace('|', ' / ')}» у батьків: {', '.join(fathers)} "
                      "— звірити скани: різні люди чи різне прочитання/форма імені?\n")
        out.write("\n")

    if res["age_flags"]:
        out.write("## ⚠ Вік батька не сходиться\n\n")
        for line in res["age_flags"]:
            out.write(f"- {line}\n")
        out.write("\n")

    if res["other_deaths"]:
        out.write("## Інші смерті з цим прізвищем\n\nНе приєднано до жодної родини: "
                  "дорослі, діти батьків без народжень в індексах, неоднозначні записи.\n\n"
                  "| Рік | Дата | Церква | Запис | Вік | Скан | Чому окремо |\n"
                  "|---|---|---|---|---|---|---|\n")
        for e, why in res["other_deaths"]:
            out.write(f"| {e['year']} | {e['date']} | {e['church']} | {e['cell']} | {e['age'] or '?'} | "
                      f"{e['image']} | {why or '—'} |\n")
        out.write("\n")

    if res["marriages"]:
        out.write(f"## Шлюби з прізвищем {q}\n\n| Рік | Дата | Церква | № | Запис | Скан |\n"
                  "|---|---|---|---|---|---|\n")
        for rec in res["marriages"]:
            out.write(f"| {rec.year} | {rec.date} | {rec.church} | {rec.number} | "
                      f"{rec.summary().replace('|', '/')} | {rec.image_label} |\n")


def to_json(res):
    fams = []
    for key, f in res["families"]:
        fams.append({
            "father": f["names"].most_common(1)[0][0],
            "spellings": [n for n, _ in f["names"].most_common()],
            "ranks": dict(f["ranks"]), "mothers": dict(f["mothers"]),
            "children": f["children"], "child_deaths": f["deaths"], "own_death": f["own_death"],
            "wife_deaths": f["wife_deaths"],
            "recurring_godparents": {g: c for g, c in f["godparents"].items() if c > 1},
            "without_patronymic": f["no_patronymic"],
        })
    return {
        "query": res["query"], "families": fams,
        "same_mother_two_fathers": [{"mother": mkey.replace("|", " / "), "fathers": fathers}
                                    for (_, mkey), fathers in res["dupes"]],
        "age_flags": res["age_flags"],
        "other_deaths": [dict(e, why=why) for e, why in res["other_deaths"]],
        "marriages": [{"year": r.year, "date": r.date, "church": r.church, "no": r.number,
                       "record": r.summary(), "image": r.image_label} for r in res["marriages"]],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--surname", action="append", required=True)
    ap.add_argument("--father", help="only fathers with this given name")
    ap.add_argument("--mode", choices=["exact", "prefix", "fuzzy"], default="exact")
    ap.add_argument("--threshold", type=float, default=0.85)
    ap.add_argument("--min-children", type=int, default=1)
    ap.add_argument("--format", choices=["md", "json"], default="md")
    args = ap.parse_args(argv)
    res = build(args)
    if args.format == "json":
        json.dump(to_json(res), sys.stdout, ensure_ascii=False, indent=1, default=str)
        sys.stdout.write("\n")
    else:
        render_md(res, sys.stdout)


if __name__ == "__main__":
    main()
