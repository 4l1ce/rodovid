#!/usr/bin/env python3
"""Evidence ledger: one row per claim, colour-coded by confidence.

  ledger.py init    ledger.xlsx
  ledger.py add     ledger.xlsx --from claims.json      # list of claim objects
  ledger.py add     ledger.xlsx --json '{"person": "...", "claim": "...", ...}'
  ledger.py set     ledger.xlsx --id E012 --level confirmed --checked-by "evidence-verifier" \
                    --compare-file звірка-E012.json [--read-model <model>] [--checked-model <model>]
  ledger.py update  ledger.xlsx --id E012 --tree "так, LXXX-123" [--link …] [--any-field …]
  ledger.py summary ledger.xlsx
  ledger.py export-md ledger.xlsx > table.md              # for the case note
  ledger.py check   ledger.xlsx                           # gate over every row (after Excel edits)
  ledger.py done    ledger.xlsx                           # Definition of done: what is open

Claim keys (Ukrainian or English accepted):
  person / особа, claim / твердження, event / подія, date / дата, place / місце,
  source / джерело (archive, fond-opys-sprava, book), image / зображення,
  link / посилання, transcript / транскрипція (verbatim, original spelling),
  level / рівень, reasoning / обґрунтування,
  read_by / прочитав (who read the scan), read_model / модель читання (the
  model of that reader, as passed when starting it), checked_by / перевірив
  (independent second reader: evidence-verifier agent, the person, or a
  printed edition), checked_model / модель перевірки, checked_kind / вид
  перевірки (агент / людина / друковане видання), tree / дерево

Unknown keys are rejected (a typo such as "imgae" would otherwise drop the
image silently); a claim with the same person + claim + link as an existing
row is refused unless --allow-duplicates (change the row with `update`).
IDs continue from the largest existing one. The check date is written only
together with checked_by.

Only four levels exist: confirmed, probable, hypothesis, not_found
(підтверджено, ймовірно, гіпотеза, не знайдено). "доведено" is accepted as
an alias of confirmed and goes through the same gate.

Gate for `confirmed`:
  * a scan image or a scan link (an index-only FamilySearch link ark:/61903/1:1:
    is not a scan: with it, «image» must be a real image number such as
    "зн. 293", not "індекс");
  * read_by is filled in;
  * checked_by is filled in and differs from read_by — the person who read the
    scan cannot be the one who confirms it;
  * a check by an agent needs read_model and checked_model, and they must be
    different models: a second reading by the same model is not independent
    (the model may also be given in brackets: "scan-reader (<model>)");
  * a check by an agent also needs compare_file: the comparison of the two
    readings written by scan-transcribe/scripts/compare_readings.py --out,
    without disagreements, uncertain or missing decisive fields, and with the
    same models as read_model / checked_model (taken from it when empty);
  * a check by the person or a printed edition needs no model.
If the gate fails, the claim is refused with the reason; record it as
`probable` and run the verifier.

Colours: confirmed E2EFDA, probable FFF2CC, hypothesis FCE4D6, not_found F4CCCC.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import signal
import sys
from collections import Counter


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

def fail(message: str, code: int = 2):
    """A user error: one line in Ukrainian, no traceback, exit code 2."""
    print(" ".join(str(message).split()), file=sys.stderr)
    raise SystemExit(code)


try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
except ImportError:
    fail("Потрібен пакет openpyxl: встановіть його командою «pip install openpyxl» "
         "(або «python3 -m pip install openpyxl») і запустіть скрипт ще раз.")


def read_json_arg(text=None, path=None):
    """JSON from --json text, a --from file or stdin, with a clear error."""
    try:
        if path:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        if text is not None:
            return json.loads(text)
        return json.load(sys.stdin)
    except FileNotFoundError:
        fail(f"Не знайдено файл {path}.")
    except json.JSONDecodeError as e:
        fail(f"Не вдалося прочитати JSON ({'файл ' + path if path else 'текст'}): {e.msg}, "
             f"рядок {e.lineno}, позиція {e.colno}.")
    except OSError as e:
        fail(f"Не вдалося прочитати {path}: {e.strerror}.")


def require_file(path):
    if not os.path.exists(path):
        fail(f"Не знайдено: {path} — перевірте шлях до файлу.")
    if os.path.isdir(path):
        fail(f"{path} — це тека, а потрібен файл .xlsx.")
    if str(path).lower().endswith(".xls"):
        fail(f"{path}: формат .xls (старий Excel) не читається — збережіть файл як .xlsx.")


COLUMNS = [
    ("id", "ID", 7), ("person", "Особа", 26), ("claim", "Твердження", 44),
    ("event", "Подія", 12), ("date", "Дата події", 12), ("place", "Місце / парафія", 20),
    ("source", "Джерело (архів, ф.-оп.-спр., книга)", 30), ("image", "Зображення / арк.", 14),
    ("link", "Посилання на скан", 30), ("transcript", "Транскрипція (дослівно)", 48),
    ("level", "Рівень", 14), ("reasoning", "Обґрунтування", 44),
    ("read_by", "Прочитав", 16), ("read_model", "Модель читання", 14),
    ("checked_by", "Перевірив (незалежно)", 18), ("checked_model", "Модель перевірки", 14),
    ("checked_kind", "Вид перевірки", 14), ("compare_file", "Файл звірки", 24),
    ("checked_on", "Дата перевірки", 12), ("tree", "У дереві", 14),
]
KEYS = [c[0] for c in COLUMNS]
TITLE = {k: t for k, t, _ in COLUMNS}
WIDTH = {k: w for k, _, w in COLUMNS}
# header text -> key; files from 0.6.0 have two columns titled «Дата»:
# the first is the event date, the second the date of the check
TITLE_TO_KEY = {t: k for k, t, _ in COLUMNS}
UA_KEYS = {"особа": "person", "твердження": "claim", "подія": "event", "дата": "date",
           "місце": "place", "джерело": "source", "зображення": "image", "посилання": "link",
           "транскрипція": "transcript", "рівень": "level", "обґрунтування": "reasoning",
           "прочитав": "read_by", "перевірив": "checked_by", "дерево": "tree",
           "модель читання": "read_model", "модель перевірки": "checked_model",
           "вид перевірки": "checked_kind", "файл звірки": "compare_file", "дата події": "date",
           "дата перевірки": "checked_on"}
ALLOWED_KEYS = set(KEYS) | set(UA_KEYS)
CHECK_KINDS = {"агент": "агент", "agent": "агент", "людина": "людина", "person": "людина",
               "human": "людина", "друковане видання": "друковане видання",
               "видання": "друковане видання", "edition": "друковане видання",
               "printed edition": "друковане видання"}
LEVELS = {"confirmed": ("підтверджено", "E2EFDA"), "probable": ("ймовірно", "FFF2CC"),
          "hypothesis": ("гіпотеза", "FCE4D6"), "not_found": ("не знайдено", "F4CCCC")}
ALIASES = {"підтверджено": "confirmed", "доведено": "confirmed", "proven": "confirmed",
           "ймовірно": "probable", "likely": "probable",
           "гіпотеза": "hypothesis", "не знайдено": "not_found", "not found": "not_found"}
LABEL_TO_LEVEL = {v[0]: k for k, v in LEVELS.items()}
SHEET = "Докази"
# a check that saw the index or the earlier reading cannot confirm
NOT_BLIND = re.compile(
    r"не\s*сліп|не\s*слеп|not\s*blind|бачив\s*індекс|бачила\s*індекс|saw\s*the\s*index|"
    r"знав\s*попереднє|знала\s*попереднє|не\s*незалежн|not\s*independent", re.I)


class GateError(SystemExit):
    pass


def canon_level(raw) -> str:
    lvl = str(raw or "").strip().lower()
    lvl = ALIASES.get(lvl, lvl)
    if lvl not in LEVELS:
        raise GateError(
            f"Рівень «{raw}» не існує. Дозволено лише: підтверджено / ймовірно / гіпотеза / "
            "не знайдено (confirmed / probable / hypothesis / not_found). "
            "Для суперечливих записів — «гіпотеза» з поясненням у обґрунтуванні.")
    return lvl


_INDEX_IMAGE = re.compile(r"індекс|index|1:1:", re.I)
_AGENT_WORDS = re.compile(r"verifier|верифік|агент|agent|reader|читач|scan-|evidence-|claude", re.I)
_PERSON_WORDS = re.compile(r"людин|person|human|користувач|власни|сам[аи]?\b", re.I)
_EDITION_WORDS = re.compile(r"видан|edition|друк|print", re.I)


def model_family(text) -> str:
    """'claude-xyz-5-2' / 'Xyz 5.2' / 'xyz' -> 'xyz': the model's name without
    vendor prefix and version, for comparing two readers."""
    t = str(text or "").lower()
    t = re.sub(r"claude", " ", t)
    words = re.findall(r"[a-zа-яіїєґ]+", t)
    return words[0] if words else ""


def _model_in_brackets(who) -> str:
    m = re.search(r"\(([^)]*)\)", str(who or ""))
    return m.group(1).strip() if m else ""


def check_kind(c: dict) -> str:
    raw = str(c.get("checked_kind") or "").strip().lower()
    if raw:
        if raw not in CHECK_KINDS:
            raise GateError(f"Вид перевірки «{c.get('checked_kind')}» не існує. Дозволено: агент / "
                            f"людина / друковане видання: {c.get('claim')}")
        return CHECK_KINDS[raw]
    who = str(c.get("checked_by") or "")
    if _AGENT_WORDS.search(who):
        return "агент"
    if _EDITION_WORDS.search(who):
        return "друковане видання"
    if _PERSON_WORDS.search(who):
        return "людина"
    return ""


def is_scan_image(image) -> bool:
    img = str(image or "").strip()
    return bool(img) and not _INDEX_IMAGE.search(img)


def _load_compare(c, base_dir):
    ref = str(c.get("compare_file") or "").strip()
    if not ref:
        raise GateError(f"Перевірка агентом без файлу звірки: порівняйте два читання "
                        f"(compare_readings.py … --out <файл>.json) і вкажіть compare_file: {c.get('claim')}")
    cands = [ref] if os.path.isabs(ref) else [os.path.join(base_dir or ".", ref), ref]
    path = next((p for p in cands if os.path.exists(p)), None)
    if not path:
        raise GateError(f"Файл звірки «{ref}» не знайдено (шукали поруч із реєстром і в поточній теці): "
                        f"{c.get('claim')}")
    try:
        with open(path, encoding="utf-8") as fh:
            res = json.load(fh)
    except (OSError, ValueError) as e:
        raise GateError(f"Файл звірки «{ref}» не читається як JSON ({type(e).__name__}): {c.get('claim')}")
    if not isinstance(res, dict) or "ok" not in res or "disagreements" not in res:
        raise GateError(f"«{ref}» — не файл звірки compare_readings.py: {c.get('claim')}")
    return res


def gate(c: dict, base_dir=None):
    """Raise if a claim may not carry its level. Fills read_model /
    checked_model / checked_kind when they can be read from the other fields
    or the comparison file."""
    lvl = c["level"]
    link = str(c.get("link") or "")
    image = str(c.get("image") or "")
    if lvl == "confirmed":
        has_scan = "/3:1:" in link or (is_scan_image(image) and
                                       ("/1:1:" not in link or re.search(r"\d", image)))
        if not has_scan:
            if "/1:1:" in link:
                why = (" (посилання 1:1: веде на індекс, а не на скан: потрібен номер знімка "
                       "в «зображенні» або посилання 3:1:)")
            elif image and not is_scan_image(image):
                why = f" («{image}» — це індекс, а не знімок)"
            else:
                why = ""
            raise GateError(f"«підтверджено» без скану неможливе{why}: {c.get('claim')}")
        if not c.get("read_by"):
            raise GateError(f"«підтверджено» без поля «прочитав»: {c.get('claim')}")
        if not c.get("checked_by"):
            raise GateError(f"«підтверджено» без незалежної перевірки — запишіть «ймовірно» "
                            f"і запустіть evidence-verifier: {c.get('claim')}")
        if str(c["checked_by"]).strip().lower() == str(c["read_by"]).strip().lower():
            raise GateError(f"Перевіряти має не той, хто читав ({c['read_by']}): {c.get('claim')}")
        if NOT_BLIND.search(str(c["checked_by"])):
            raise GateError(f"Перевірка не сліпа або не незалежна («{c['checked_by']}») — максимум "
                            f"«ймовірно»: {c.get('claim')}")
        kind = check_kind(c)
        if not kind:
            raise GateError(f"Не видно, хто перевіряв: вкажіть checked_kind (агент / людина / "
                            f"друковане видання): {c.get('claim')}")
        c["checked_kind"] = kind
        if kind == "агент":
            cmp = None
            rm = c.get("read_model") or _model_in_brackets(c.get("read_by"))
            cm = c.get("checked_model") or _model_in_brackets(c.get("checked_by"))
            if (not rm or not cm) and c.get("compare_file"):
                cmp = _load_compare(c, base_dir)
                rm, cm = rm or cmp.get("first_model"), cm or cmp.get("second_model")
            if not rm or not cm:
                miss = " і ".join(x for x, v in (("read_model", rm), ("checked_model", cm)) if not v)
                raise GateError(f"Перевірка агентом без моделі ({miss}): незалежність читань не "
                                f"видно. Вкажіть моделі, з якими запускали читачів: {c.get('claim')}")
            c["read_model"], c["checked_model"] = rm, cm
            if model_family(rm) == model_family(cm):
                raise GateError(f"Обидва читання зробила та сама модель ({rm} / {cm}) — це не "
                                f"незалежна перевірка, максимум «ймовірно». Потрібне друге читання "
                                f"іншою моделлю або людиною: {c.get('claim')}")
            cmp = cmp or _load_compare(c, base_dir)
            for mine, theirs, what in ((rm, cmp.get("first_model"), "першого"),
                                       (cm, cmp.get("second_model"), "другого")):
                if theirs and model_family(mine) != model_family(theirs):
                    raise GateError(f"Модель {what} читання в реєстрі ({mine}) не та, що у файлі звірки "
                                    f"({theirs}): {c.get('claim')}")
            if cmp.get("disagreements") or cmp.get("uncertain") or cmp.get("missing") or not cmp.get("ok"):
                n = len(cmp.get("disagreements") or [])
                raise GateError(f"Файл звірки «{c.get('compare_file')}» не без розбіжностей "
                                f"(розбіжностей: {n}; з «(?)»: {len(cmp.get('uncertain') or [])}; прочитано "
                                f"не обома: {len(cmp.get('missing') or [])}) — максимум «ймовірно», "
                                f"покажіть розбіжності людині: {c.get('claim')}")
    if lvl in ("probable", "hypothesis", "not_found") and not c.get("source"):
        raise GateError(f"Потрібне джерело (де шукали / на чому тримається): {c.get('claim')}")


def _style_header(cell, width=None):
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="44546A")
    cell.alignment = Alignment(wrap_text=True, vertical="top")
    if width:
        cell.parent.column_dimensions[cell.column_letter].width = width


def init(path):
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    for i, (_, title, width) in enumerate(COLUMNS, start=1):
        _style_header(ws.cell(row=1, column=i, value=title), width)
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{ws.cell(row=1, column=len(COLUMNS)).column_letter}1"
    legend = wb.create_sheet("Легенда")
    legend.append(["Рівень", "Коли ставити"])
    rules = [
        ("підтверджено", "Прочитано на скані першоджерела; прочитання незалежно перевірив "
                         "інший читач (evidence-verifier або людина). Без цього — «ймовірно»."),
        ("ймовірно", "Скан прочитав один читач, або є невпевнене слово (?), або тотожність "
                     "особи спирається на кілька незалежних непрямих збігів. Лише індекс — "
                     "максимум «ймовірно»."),
        ("гіпотеза", "Висновок методом виключення, за одним збігом або коли записи "
                     "суперечать одне одному. У дерево — лише з позначкою «гіпотеза»."),
        ("не знайдено", "Шукали — не знайшли. Записати, де саме і чи джерело повне."),
    ]
    for name, rule in rules:
        legend.append([name, rule])
        legend.cell(row=legend.max_row, column=1).fill = PatternFill(
            "solid", fgColor=LEVELS[LABEL_TO_LEVEL[name]][1])
    legend.column_dimensions["A"].width = 16
    legend.column_dimensions["B"].width = 100
    wb.save(path)


def _header_map(ws) -> dict:
    """key -> column number, found by header text (files of any version)."""
    cmap = {}
    for col in range(1, ws.max_column + 1):
        title = str(ws.cell(row=1, column=col).value or "").strip()
        key = TITLE_TO_KEY.get(title)
        if title == "Дата":
            key = "date" if "date" not in cmap else "checked_on"
        if key and key not in cmap:
            cmap[key] = col
    return cmap


def _ensure_columns(ws) -> dict:
    """Add the columns a file made by an older version lacks (at the end) and
    rename the two old «Дата» headers to «Дата події» / «Дата перевірки»."""
    cmap = _header_map(ws)
    for key in ("date", "checked_on"):
        if key in cmap and ws.cell(row=1, column=cmap[key]).value == "Дата":
            ws.cell(row=1, column=cmap[key], value=TITLE[key])
    for key in KEYS:
        if key not in cmap:
            col = ws.max_column + 1
            _style_header(ws.cell(row=1, column=col, value=TITLE[key]), WIDTH[key])
            cmap[key] = col
    return cmap


def _open(path):
    if not os.path.exists(path):
        init(path)
    wb = _load(path)
    if SHEET not in wb.sheetnames:
        fail(f"У файлі {path} немає аркуша «{SHEET}» — це не реєстр доказів.")
    ws = wb[SHEET]
    return wb, ws, _ensure_columns(ws)


def _load(path, **kw):
    try:
        return load_workbook(path, **kw)
    except Exception as e:
        fail(f"Не вдалося відкрити {path} як книгу Excel (.xlsx): {type(e).__name__}.")


def _norm_claim(obj):
    if not isinstance(obj, dict):
        raise GateError(f"Кожне твердження — це об'єкт JSON з полями, а не {type(obj).__name__}: {obj}")
    bad = sorted(k for k in obj if str(k).strip().lower() not in ALLOWED_KEYS)
    if bad:
        raise GateError(f"Невідомі поля {bad} — нічого не додано, щоб друкарська помилка не "
                        f"загубила дані. Дозволено: {', '.join(KEYS)} (або українські назви: "
                        f"{', '.join(sorted(UA_KEYS))})")
    out = {UA_KEYS.get(str(k).strip().lower(), str(k).strip().lower()): v for k, v in obj.items()}
    out["level"] = canon_level(out.get("level", "hypothesis"))
    if out.get("checked_by"):
        out.setdefault("checked_on", dt.date.today().isoformat())
    else:
        out.pop("checked_on", None)
    return out


def _dup_key(c) -> tuple:
    return tuple(" ".join(str(c.get(k) or "").lower().split()) for k in ("person", "claim", "link"))


def _next_id(ws, cmap) -> int:
    top = 0
    for row in range(2, ws.max_row + 1):
        m = re.fullmatch(r"E(\d+)", str(ws.cell(row=row, column=cmap["id"]).value or "").strip())
        if m:
            top = max(top, int(m.group(1)))
    return top + 1


def _paint(ws, row, level, cmap):
    label, colour = LEVELS[level]
    fill = PatternFill("solid", fgColor=colour)
    for col in range(1, ws.max_column + 1):
        cell = ws.cell(row=row, column=col)
        cell.fill = fill
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.cell(row=row, column=cmap["level"], value=label)


def _row_dict(ws, row, cmap):
    return {k: ws.cell(row=row, column=c).value for k, c in cmap.items()}


def _write_row(ws, row, c, cmap):
    for key, col in cmap.items():
        if key in c:
            val = c.get(key)
            cell = ws.cell(row=row, column=col)
            cell.value = val if val != "" else None      # ws.cell(value=None) would not clear it
            if key == "link" and val:
                cell.hyperlink = str(val)


def _level_key(label) -> str:
    return LABEL_TO_LEVEL.get(str(label or "").strip().lower(), canon_level(label))


def add(path, claims, allow_duplicates=False):
    claims = [_norm_claim(c) for c in claims]
    errors = []
    for c in claims:
        if not c.get("claim"):
            errors.append(f"Без тексту твердження: {c}")
            continue
        try:
            gate(c, os.path.dirname(os.path.abspath(path)))
        except GateError as e:
            errors.append(str(e))
    if errors:
        raise GateError("Не додано нічого. Виправте:\n- " + "\n- ".join(errors))
    wb, ws, cmap = _open(path)
    existing_ids, existing = set(), {}
    for row in range(2, ws.max_row + 1):
        r = _row_dict(ws, row, cmap)
        if r.get("id"):
            existing_ids.add(str(r["id"]).strip())
            existing.setdefault(_dup_key(r), str(r["id"]))
    seen = {}
    for c in claims:
        k = _dup_key(c)
        if k in existing and not allow_duplicates:
            errors.append(f"Таке твердження вже є ({existing[k]}): {c.get('person')}: {c.get('claim')} — "
                          f"змініть його через `update --id {existing[k]}` або додайте --allow-duplicates")
        elif k in seen and not allow_duplicates:
            errors.append(f"Двічі в одному наборі: {c.get('person')}: {c.get('claim')}")
        seen[k] = True
        if c.get("id") and str(c["id"]).strip() in existing_ids:
            errors.append(f"ID {c['id']} уже зайнятий")
    if errors:
        raise GateError("Не додано нічого. Виправте:\n- " + "\n- ".join(errors))
    next_id = _next_id(ws, cmap)
    added = []
    for c in claims:
        cid = c.get("id") or f"E{next_id:03d}"
        if not c.get("id"):
            next_id += 1
        row = ws.max_row + 1
        c["id"] = cid
        _write_row(ws, row, {k: c.get(k, "") for k in KEYS}, cmap)
        _paint(ws, row, c["level"], cmap)
        added.append(cid)
    wb.save(path)
    print(f"Додано {len(added)}: {', '.join(added)}")


def _find_row(ws, cmap, cid):
    for row in range(2, ws.max_row + 1):
        if str(ws.cell(row=row, column=cmap["id"]).value or "").strip() == cid:
            return row
    raise GateError(f"{cid} не знайдено")


def set_level(path, cid, level, checked_by, extra=None):
    wb, ws, cmap = _open(path)
    level = canon_level(level)
    row = _find_row(ws, cmap, cid)
    c = _row_dict(ws, row, cmap)
    c["level"] = level
    if checked_by:
        c["checked_by"] = checked_by
        c["checked_on"] = dt.date.today().isoformat()
    for k, v in (extra or {}).items():
        if v is not None:
            c[k] = v
    gate(c, os.path.dirname(os.path.abspath(path)))
    _write_row(ws, row, c, cmap)
    _paint(ws, row, level, cmap)
    wb.save(path)
    print(f"{cid} → {LEVELS[level][0]}")


# fields the gate looks at: changing one of them re-checks the row strictly
GATE_FIELDS = {"level", "image", "link", "read_by", "read_model", "checked_by", "checked_model",
               "checked_kind", "source", "compare_file"}


def update(path, cid, changes: dict):
    """Change any fields of one row; the row must pass the gate again."""
    changes = {k: v for k, v in changes.items() if v is not None}
    if not changes:
        raise GateError("Нічого змінювати: вкажіть хоча б одне поле (--tree, --link, …)")
    wb, ws, cmap = _open(path)
    row = _find_row(ws, cmap, cid)
    old = _row_dict(ws, row, cmap)
    c = dict(old)
    c["level"] = _level_key(old.get("level"))
    for k, v in changes.items():
        c[k] = canon_level(v) if k == "level" else v
    if "checked_by" in changes and str(changes["checked_by"]) != str(old.get("checked_by") or ""):
        c["checked_on"] = dt.date.today().isoformat() if changes["checked_by"] else None
    try:
        gate(c, os.path.dirname(os.path.abspath(path)))
    except GateError as e:
        if GATE_FIELDS & set(changes):
            raise GateError(f"{cid} не змінено: {e}")
        print(f"⚠ {cid}: рядок не проходить гейт і до цієї зміни — {e}. Виправте його "
              f"(update) або понизьте рівень; `ledger.py check` покаже всі такі рядки.")
    _write_row(ws, row, c, cmap)
    _paint(ws, row, c["level"], cmap)
    wb.save(path)
    print(f"{cid} оновлено: {', '.join(sorted(changes))}")


def _rows(path):
    wb = _load(path, read_only=True)
    if SHEET not in wb.sheetnames:
        fail(f"У файлі {path} немає аркуша «{SHEET}» — це не реєстр доказів.")
    ws = wb[SHEET]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        return []
    cmap = {}
    for i, title in enumerate(rows[0]):
        title = str(title or "").strip()
        key = TITLE_TO_KEY.get(title)
        if title == "Дата":
            key = "date" if "date" not in cmap else "checked_on"
        if key and key not in cmap:
            cmap[key] = i
    out = []
    for r in rows[1:]:
        if not r or not r[cmap.get("id", 0)]:
            continue
        out.append({k: (r[cmap[k]] if k in cmap and cmap[k] < len(r) else None) for k in KEYS})
    return out


def summary(path):
    rows = _rows(path)
    lv = Counter(r["level"] for r in rows)
    print(f"Тверджень: {len(rows)} — " + ", ".join(f"{k}: {v}" for k, v in lv.items()))
    people = Counter(r["person"] for r in rows)
    print("За особами: " + "; ".join(f"{p} ({n})" for p, n in people.most_common(15)))
    waiting = [r for r in rows if r["level"] == "ймовірно" and r.get("read_by") and not r.get("checked_by")
               and not _index_only(r) and (r.get("image") or "/3:1:" in str(r.get("link") or ""))]
    if waiting:
        print("\nЧекають верифікатора (скан прочитав один читач):")
        for r in waiting:
            print(f"  {r['id']} {r['person']}: {r['claim']}  [{r.get('image') or r.get('link')}]")
    weak = [r for r in rows if r["level"] == "гіпотеза" and str(r.get("tree") or "").lower() not in ("", "ні", "no")]
    if weak:
        print("\n⚠ Гіпотези, внесені в дерево — переконатися, що позначені як гіпотеза:")
        for r in weak:
            print(f"  {r['id']} {r['person']}: {r['claim']}")
    noimg = [r for r in rows if r["level"] == "ймовірно" and not (r.get("image") or r.get("link"))]
    if noimg:
        print("\n⚠ «ймовірно» без посилання на скан чи індекс:")
        for r in noimg:
            print(f"  {r['id']} {r['person']}: {r['claim']}")
    idx = [r for r in rows if _index_only(r)]
    if idx:
        print("\nЛише індекс — скан ще не відкривали (щонайбільше «ймовірно»; відкрийте скан і "
              "`update --link … --image …`):")
        for r in idx:
            print(f"  {r['id']} {r['person']}: {r['claim']}  [{r.get('link') or r.get('image')}]")
    bad = [(r, why) for r in rows for why in [_gate_problem(r, os.path.dirname(os.path.abspath(path)))] if why]
    if bad:
        print(f"\n⚠ Не проходять гейт ({len(bad)}) — `ledger.py check` покаже причини.")


def _index_only(r) -> bool:
    """Seen only in an online index: a 1:1: link or «індекс» as the image,
    and no scan (3:1: link or a real image number)."""
    link, image = str(r.get("link") or ""), str(r.get("image") or "")
    if "/3:1:" in link:
        return False
    if image and is_scan_image(image) and re.search(r"\d", image):
        return False
    return "/1:1:" in link or bool(image and not is_scan_image(image))


def _duplicate_ids(rows):
    """IDs used by more than one row (a 0.6.0 ledger could get them after a
    row was deleted)."""
    seen = Counter(str(r.get("id") or "").strip() for r in rows if r.get("id"))
    return sorted(i for i, n in seen.items() if n > 1)


def check(path) -> int:
    """Run the gate over every row, e.g. after edits by hand in Excel.
    Exit code 1 if a row fails or an ID is used twice."""
    rows = _rows(path)
    base = os.path.dirname(os.path.abspath(path))
    bad = [(r, why) for r in rows for why in [_gate_problem(r, base)] if why]
    dups = _duplicate_ids(rows)
    if dups:
        print(f"ID використано двічі або більше: {', '.join(dups)} — дайте одному з рядків новий ID "
              "в Excel, щоб `update --id` змінював той рядок, який треба.")
    if not bad and not dups:
        print(f"Усі {len(rows)} рядків проходять гейт.")
        return 0
    if not bad:
        return 1
    print(f"Не проходять гейт ({len(bad)} з {len(rows)}):")
    for r, why in bad:
        print(f"  - {r.get('id')} [{r.get('level')}] {why}")
    print("Виправте поля (`update --id …`) або понизьте рівень (`update --id … --level ймовірно`).")
    return 1


def _gate_problem(r, base_dir=None):
    """Why a stored row does not pass the gate now, or None."""
    c = dict(r)
    label = str(r.get("level") or "").strip().lower()
    try:
        c["level"] = LABEL_TO_LEVEL.get(label) or canon_level(label)
    except GateError as e:
        return str(e)
    try:
        gate(c, base_dir)
    except GateError as e:
        return str(e)
    return None


_TREE_NO = {"", "ні", "no", "-", "—", "не внесено", "none"}


def done(path) -> int:
    """Definition of done, checked on the ledger: print what is not met.
    Exit code 1 if anything is open, 0 if everything is met."""
    rows = _rows(path)
    open_items = []
    for r in rows:
        cid, who = r.get("id"), f"{r.get('person') or ''}: {r.get('claim') or ''}".strip(": ")
        label = str(r.get("level") or "").strip().lower()
        level = LABEL_TO_LEVEL.get(label) or ALIASES.get(label) or (label if label in LEVELS else None)
        if level is None:
            open_items.append(f"{cid} {who} — рівень «{r.get('level')}» не з чотирьох дозволених")
            continue
        if level == "confirmed":
            why = _gate_problem(r, os.path.dirname(os.path.abspath(path)))
            if why:
                open_items.append(f"{cid} {who} — «підтверджено» без незалежної перевірки: {why}")
        if level == "not_found" and not str(r.get("source") or "").strip():
            open_items.append(f"{cid} {who} — «не знайдено», але не сказано, де шукали (джерело)")
        tree = str(r.get("tree") or "").strip().lower()
        if level == "hypothesis" and tree not in _TREE_NO and not re.search(r"гіпотез|hypothes", tree):
            open_items.append(f"{cid} {who} — гіпотеза в дереві без позначки «гіпотеза» "
                              f"(«У дереві»: {r.get('tree')})")
    for cid in _duplicate_ids(rows):
        open_items.append(f"{cid} — ID використано двічі або більше: дайте одному з рядків новий ID")
    waiting = [r for r in rows if str(r.get("level") or "").strip().lower() == "ймовірно"
               and r.get("read_by") and not r.get("checked_by")]
    if open_items:
        print(f"Не виконано ({len(open_items)}):")
        for line in open_items:
            print(f"  - {line}")
    else:
        print(f"Реєстр: усі {len(rows)} тверджень проходять перевірки Definition of done.")
    if waiting:
        print(f"\nЧекають сліпої перевірки ({len(waiting)}) — запропонуйте її першим наступним кроком:")
        for r in waiting:
            print(f"  - {r.get('id')} {r.get('person')}: {r.get('claim')}")
    return 1 if open_items else 0


def export_md(path):
    rows = _rows(path)
    print("| ID | Твердження | Рівень | На чому тримається | Скан | Прочитав / перевірив |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        claim = f"{r['person']}: {r['claim']}" if r.get("person") else r["claim"]
        basis = r.get("reasoning") or r.get("source") or ""
        scan = r.get("link") or r.get("image") or "—"
        if r.get("link"):
            kind = "скан" if "/3:1:" in r["link"] else ("лише індекс" if "/1:1:" in r["link"] else "посилання")
            scan = f"[{r.get('image') or kind}]({r['link']})"
        who = " / ".join(x for x in (r.get("read_by"), r.get("checked_by")) if x) or "—"
        cells = [r["id"], claim, f"**{r['level']}**", basis, scan, who]
        print("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in cells) + " |")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("file")
    p = sub.add_parser("add"); p.add_argument("file")
    p.add_argument("--json"); p.add_argument("--from", dest="src")
    p.add_argument("--allow-duplicates", action="store_true",
                   help="add a claim even if the same person+claim+link is already there")
    p = sub.add_parser("set"); p.add_argument("file"); p.add_argument("--id", required=True)
    p.add_argument("--level", required=True); p.add_argument("--checked-by")
    p.add_argument("--checked-model"); p.add_argument("--checked-kind"); p.add_argument("--read-model")
    p.add_argument("--compare-file", help="comparison of the two readings (compare_readings.py --out)")
    p = sub.add_parser("update", help="change any fields of one row; the gate runs again")
    p.add_argument("file"); p.add_argument("--id", required=True)
    for key in KEYS:
        if key not in ("id", "checked_on"):
            p.add_argument("--" + key.replace("_", "-"), dest="u_" + key, metavar="TEXT")
    p = sub.add_parser("summary"); p.add_argument("file")
    p = sub.add_parser("export-md"); p.add_argument("file")
    p = sub.add_parser("check", help="run the gate over every row, e.g. after edits in Excel (exit 1 if any fails)")
    p.add_argument("file")
    p = sub.add_parser("done", help="Definition of done: list what is still open (exit 1 if any)")
    p.add_argument("file")
    a = ap.parse_args(argv)
    if a.cmd not in ("init", "add"):
        require_file(a.file)
    elif os.path.exists(a.file):
        require_file(a.file)
    if a.cmd == "init":
        init(a.file); print(f"Створено {a.file}")
    elif a.cmd == "add":
        data = read_json_arg(a.json, a.src)
        add(a.file, data if isinstance(data, list) else [data], a.allow_duplicates)
    elif a.cmd == "set":
        set_level(a.file, a.id, a.level, a.checked_by,
                  {"checked_model": a.checked_model, "checked_kind": a.checked_kind,
                   "read_model": a.read_model, "compare_file": a.compare_file})
    elif a.cmd == "update":
        update(a.file, a.id, {k[2:]: v for k, v in vars(a).items() if k.startswith("u_")})
    elif a.cmd == "check":
        raise SystemExit(check(a.file))
    elif a.cmd == "done":
        raise SystemExit(done(a.file))
    elif a.cmd == "summary":
        summary(a.file)
    else:
        export_md(a.file)


if __name__ == "__main__":
    main()
