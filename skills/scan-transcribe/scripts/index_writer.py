#!/usr/bin/env python3
"""Create or extend a metric-book index workbook in the standard schema.

  index_writer.py init   "Борзнянський повіт 1893 рік метрики.xlsx"
  index_writer.py add    FILE --sheet birth    --from rows.json
  index_writer.py add    FILE --sheet marriage --json '[{...}, ...]'
  index_writer.py add    FILE --sheet birth    --from-agent-file notes-121-140.md
  index_writer.py add    FILE --sheet household --from rows.json      # sheet «Двори»
  index_writer.py update FILE --sheet birth --church Троицкая --year 1893 --number 12 \
                         --name Афанасий --set '{"Файл": "https://…/ark:/61903/3:1:…"}'

Rows are JSON objects keyed by the column names below (Russian, as in the
metric books; Ukrainian for the household sheet «Двори», which is added to
a workbook when its first rows are written). Unknown keys are rejected so a typo cannot silently drop data.
Dates are YYYY-MM-DD (YYYY-MM or YYYY when the day or month is not known),
sex is М or Ж. A row already in the sheet (same place, church, numbers,
date and names) is refused unless --allow-duplicates; change an existing
row with `update` instead — e.g. put the scan link into «Файл» once the
scan has been opened. Uncertain readings stay in the text with "(?)";
illegible parts are written as "[неразборчиво]"; the reasoning goes to
«Примечания».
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


SCHEMA = {
    "birth": ("Рождения", ["Город/Село", "Церковь", "№ (м)", "№ (ж)", "Дата рождения", "Месяц",
                           "День рожд.", "День крещ.", "Имя", "Пол", "Звание отца", "Отец", "Мать",
                           "Вероисповедание", "Восприемники", "Файл", "Примечания"]),
    "marriage": ("Браки", ["Город/Село", "Церковь", "№", "Дата", "Месяц", "День", "Звание жениха",
                           "Жених", "Возраст жениха", "Браком (жених)", "Звание невесты", "Невеста",
                           "Возраст невесты", "Браком (невеста)", "Поручители по женихе",
                           "Поручители по невесте", "Файл", "Примечания"]),
    "death": ("Смерти", ["Город/Село", "Церковь", "№ (м)", "№ (ж)", "Дата смерти", "Месяц",
                         "День смерти", "День погреб.", "Умерший", "Пол", "Возраст",
                         "Причина смерти", "Файл", "Примечания"]),
    # household sources: confession registers, revision lists, the Rumyantsev
    # Description, Cossack lists — one row per person of a household
    "household": ("Двори", ["Джерело", "Рік", "Місце", "№ двору", "Особа", "Роль у дворі", "Вік",
                            "Стан", "Примітка", "Файл"]),
}
# columns that identify a record: the same values twice = the same record
KEY_COLUMNS = {
    "birth": ["Город/Село", "Церковь", "№ (м)", "№ (ж)", "Дата рождения", "Месяц", "День рожд.",
              "Имя", "Отец"],
    "marriage": ["Город/Село", "Церковь", "№", "Дата", "Месяц", "День", "Жених", "Невеста"],
    "death": ["Город/Село", "Церковь", "№ (м)", "№ (ж)", "Дата смерти", "Месяц", "День смерти",
              "Умерший"],
    "household": ["Джерело", "Рік", "Місце", "№ двору", "Особа", "Роль у дворі"],
}
# columns that `update` searches, per kind: place, church, year/date, number, names
FIND_COLUMNS = {
    "household": {"place": ("Місце",), "church": (), "date": ("Рік",), "number": ("№ двору",),
                  "names": ("Особа",)},
}
FIND_DEFAULT = {"place": ("Город/Село",), "church": ("Церковь",),
                "date": ("Дата рождения", "Дата", "Дата смерти"), "number": ("№ (м)", "№ (ж)", "№"),
                "names": ("Имя", "Отец", "Мать", "Жених", "Невеста", "Умерший")}
DATE_COLUMNS = ("Дата рождения", "Дата", "Дата смерти")
NUMBER_COLUMNS = ("№ (м)", "№ (ж)", "№")
NAME_COLUMNS = ("Имя", "Отец", "Мать", "Жених", "Невеста", "Умерший")
UNCERTAIN_FILL = PatternFill("solid", fgColor="FFF2CC")
DATE_RE = re.compile(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?")


class WriterError(SystemExit):
    pass


def _norm(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return " ".join(str(v).lower().replace("ё", "е").split())


def check_date(value) -> str | None:
    """None if the value is a valid YYYY-MM-DD / YYYY-MM / YYYY date
    (Julian calendar: 29 February in every fourth year), else the reason."""
    m = DATE_RE.fullmatch(str(value).strip())
    if not m:
        return "дата має бути у вигляді РРРР-ММ-ДД (напр. 1890-03-05)"
    y, mo, d = m.group(1), m.group(2), m.group(3)
    if mo and not 1 <= int(mo) <= 12:
        return f"місяць {mo} поза 01–12"
    if d:
        days = [31, 29 if int(y) % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][int(mo) - 1]
        if not 1 <= int(d) <= days:
            return f"день {d} поза 01–{days}"
    return None


def validate(kind, r, cols, need_file=True) -> list:
    """Problems of one row, as Ukrainian messages."""
    problems = []
    if not isinstance(r, dict):
        return [f"рядок має бути об'єктом JSON, а не {type(r).__name__}: {r}"]
    bad = set(r) - set(cols)
    if bad:
        problems.append(f"невідомі стовпчики {sorted(bad)}; дозволено: {cols}")
    if need_file and not r.get("Файл"):
        problems.append("кожен запис має посилатися на знімок («Файл»)")
    for col in DATE_COLUMNS:
        if col in r and r[col] not in (None, ""):
            why = check_date(r[col])
            if why:
                problems.append(f"«{col}» = «{r[col]}»: {why}")
    if "Рік" in r and r["Рік"] not in (None, "") and not re.fullmatch(r"\d{4}", str(r["Рік"]).strip()):
        problems.append(f"«Рік» = «{r['Рік']}»: потрібен рік чотирма цифрами (напр. 1767)")
    if "Пол" in r and r["Пол"] not in (None, ""):
        sex = str(r["Пол"]).strip().upper()
        if sex not in ("М", "Ж"):
            problems.append(f"«Пол» = «{r['Пол']}»: лише М або Ж (кирилицею)")
        else:
            r["Пол"] = sex
    return problems


def init(path, kinds=("birth", "marriage", "death")):
    wb = Workbook()
    wb.remove(wb.active)
    for _, (title, cols) in ((k, SCHEMA[k]) for k in kinds):
        ws = wb.create_sheet(title)
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True)
            c.alignment = Alignment(wrap_text=True)
        ws.freeze_panes = "A2"
    wb.save(path)


def _sheet(wb, kind):
    title, cols = SCHEMA[kind]
    if title not in wb.sheetnames:
        ws = wb.create_sheet(title)
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True)
            c.alignment = Alignment(wrap_text=True)
        ws.freeze_panes = "A2"
    ws = wb[title]
    header = {}
    for col in range(1, ws.max_column + 1):
        v = ws.cell(row=1, column=col).value
        if v not in (None, ""):
            header.setdefault(str(v).strip(), col)
    for name in cols:                      # an older or foreign sheet may lack a column
        if name not in header:
            col = ws.max_column + 1
            ws.cell(row=1, column=col, value=name).font = Font(bold=True)
            header[name] = col
    return ws, header


def _row_values(ws, header, row):
    return {name: ws.cell(row=row, column=col).value for name, col in header.items()}


def _key(kind, values) -> tuple:
    return tuple(_norm(values.get(c)) for c in KEY_COLUMNS[kind])


def _mark_uncertain(ws, row, header):
    for col in header.values():
        cell = ws.cell(row=row, column=col)
        if cell.value and ("(?)" in str(cell.value) or "неразборчиво" in str(cell.value)):
            cell.fill = UNCERTAIN_FILL


def _open(path):
    if not os.path.exists(path):
        init(path)
    require_file(path)
    try:
        return load_workbook(path)
    except Exception as e:  # not an xlsx, damaged file
        fail(f"Не вдалося відкрити {path} як книгу Excel (.xlsx): {type(e).__name__}.")


def add(path, kind, rows, allow_duplicates=False):
    title, cols = SCHEMA[kind]
    problems = []
    for i, r in enumerate(rows, start=1):
        problems += [f"рядок {i}: {p}" for p in validate(kind, r, cols)]
    if problems:
        raise WriterError("Нічого не додано. Виправте:\n- " + "\n- ".join(problems))
    wb = _open(path)
    ws, header = _sheet(wb, kind)
    existing = {}
    for row in range(2, ws.max_row + 1):
        vals = _row_values(ws, header, row)
        if any(v not in (None, "") for v in vals.values()):
            existing.setdefault(_key(kind, vals), row)
    if not allow_duplicates:
        dups, seen = [], set()
        for i, r in enumerate(rows, start=1):
            k = _key(kind, r)
            if k in existing:
                dups.append(f"рядок {i} уже є в аркуші (рядок {existing[k]}): {_label(r)}")
            elif k in seen:
                dups.append(f"рядок {i} повторюється в цьому наборі: {_label(r)}")
            seen.add(k)
        if dups:
            raise WriterError("Нічого не додано — ці записи вже є:\n- " + "\n- ".join(dups) +
                              "\nЩоб змінити наявний рядок, скористайтеся `update`; "
                              "справжній другий запис — з --allow-duplicates.")
    for r in rows:
        row = ws.max_row + 1
        for name, val in r.items():
            ws.cell(row=row, column=header[name], value=val)
        _mark_uncertain(ws, row, header)
    wb.save(path)
    print(f"{title}: додано {len(rows)}, усього {ws.max_row - 1}")


def _label(r) -> str:
    return "; ".join(f"{c}: {r[c]}" for c in ("Церковь", "№ (м)", "№ (ж)", "№", "Имя", "Жених",
                                               "Умерший", "Рік", "№ двору", "Особа", "Файл")
                     if r.get(c) not in (None, ""))


def find_rows(ws, header, place=None, church=None, year=None, number=None, name=None, kind=None):
    cols = FIND_COLUMNS.get(kind, FIND_DEFAULT)
    out = []
    for row in range(2, ws.max_row + 1):
        v = _row_values(ws, header, row)
        if not any(x not in (None, "") for x in v.values()):
            continue
        if place and not any(_norm(place) in _norm(v.get(c)) for c in cols["place"]):
            continue
        if church and not any(_norm(church) in _norm(v.get(c)) for c in cols["church"]):
            continue
        if year:
            d = next((str(v[c]) for c in cols["date"] if v.get(c) not in (None, "")), "")
            if d[:4] != str(year):
                continue
        if number is not None and str(number).strip() not in {
                _norm(v.get(c)) for c in cols["number"] if v.get(c) not in (None, "")}:
            continue
        if name and not any(_norm(name) in _norm(v.get(c)) for c in cols["names"]):
            continue
        out.append(row)
    return out


def update(path, kind, changes, **where):
    title, cols = SCHEMA[kind]
    if not any(where.values()):
        raise WriterError("Вкажіть, який рядок змінити: --place, --church, --year, --number, --name")
    problems = validate(kind, changes, cols, need_file=False)
    if "Файл" in changes and not changes["Файл"]:
        problems.append("«Файл» не можна стерти: кожен запис посилається на знімок")
    if problems:
        raise WriterError("Нічого не змінено:\n- " + "\n- ".join(problems))
    require_file(path)
    wb = _open(path)
    if title not in wb.sheetnames:
        raise WriterError(f"У {path} немає аркуша «{title}»")
    ws, header = _sheet(wb, kind)
    rows = find_rows(ws, header, kind=kind, **where)
    crit = ", ".join(f"{k}={v}" for k, v in where.items() if v)
    if not rows:
        raise WriterError(f"У аркуші «{title}» немає рядка з {crit}")
    if len(rows) > 1:
        found = "\n- ".join(f"рядок {r}: {_label(_row_values(ws, header, r))}" for r in rows[:10])
        raise WriterError(f"Під умову {crit} підходить {len(rows)} рядків — уточніть "
                          f"(--number, --name, --year):\n- {found}")
    row = rows[0]
    for name, val in changes.items():
        ws.cell(row=row, column=header[name]).value = val if val != "" else None
    _mark_uncertain(ws, row, header)
    wb.save(path)
    print(f"{title}, рядок {row}: змінено {', '.join(changes)}")


def _load_json(a):
    return read_json_arg(getattr(a, "json", None), getattr(a, "src", None))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("file")
    p = sub.add_parser("add"); p.add_argument("file")
    p.add_argument("--sheet", choices=list(SCHEMA), required=True)
    p.add_argument("--json"); p.add_argument("--from", dest="src")
    p.add_argument("--from-agent-file", dest="agent_file",
                   help="an agent notes file (schema.md, «Agent notes file»): its «Поля» rows "
                        "grouped by image and entry become index rows")
    p.add_argument("--keep-letters", action="store_true",
                   help="with --from-agent-file: keep pre-reform letters (default: modern spelling)")
    p.add_argument("--allow-duplicates", action="store_true",
                   help="add rows even if the same record is already in the sheet")
    p = sub.add_parser("update", help="change fields of one existing row")
    p.add_argument("file")
    p.add_argument("--sheet", choices=list(SCHEMA), required=True)
    p.add_argument("--place"); p.add_argument("--church"); p.add_argument("--year")
    p.add_argument("--number"); p.add_argument("--name", help="part of a name in the row")
    p.add_argument("--set", dest="json", help='JSON object of new values, e.g. {"Файл": "…"}')
    p.add_argument("--set-from", dest="src", help="the same from a file")
    a = ap.parse_args(argv)
    if a.cmd == "init":
        init(a.file); print(f"Створено {a.file}")
        return
    if a.cmd == "add" and a.agent_file:
        import agent_notes
        try:
            notes = agent_notes.read_notes(a.agent_file)
        except agent_notes.NotesError as e:
            fail(str(e))
        data = agent_notes.rows_for_index(notes, a.keep_letters)
        if not data:
            fail(f"У {a.agent_file} немає рядків у таблиці «Поля» — нічого додавати.")
        add(a.file, a.sheet, data, a.allow_duplicates)
        return
    data = _load_json(a)
    if a.cmd == "update":
        if not isinstance(data, dict):
            raise WriterError("--set має бути одним об'єктом JSON: {\"Файл\": \"…\"}")
        update(a.file, a.sheet, data, place=a.place, church=a.church, year=a.year,
               number=a.number, name=a.name)
        return
    add(a.file, a.sheet, data if isinstance(data, list) else [data], a.allow_duplicates)


if __name__ == "__main__":
    main()
