"""B13: no silent data loss, no duplicate rows, no colliding IDs,
distinct date columns, check date only for checked claims."""
import json

import openpyxl

from conftest import run

SCAN = "https://www.familysearch.org/ark:/61903/3:1:TEST-SCAN"


def probable(**kw):
    c = {"person": "Тихон Шульга", "claim": "син Николая", "source": "книга 1888", "image": "зн. 293",
         "link": SCAN, "level": "probable", "read_by": "scan-reader"}
    c.update(kw)
    return c


def add(f, data, *extra):
    return run("ledger.py", "add", f, "--json", json.dumps(data, ensure_ascii=False), *extra)


def sheet(f):
    ws = openpyxl.load_workbook(f)["Докази"]
    head = [c.value for c in ws[1]]
    return head, [dict(zip(head, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r[0]]


def test_unknown_key_is_refused(tmp_path):
    f = tmp_path / "led.xlsx"
    p = add(f, probable(imgae="зн. 5"))
    assert p.returncode != 0 and "imgae" in (p.out + p.err)


def test_ukrainian_keys_still_accepted(tmp_path):
    f = tmp_path / "led.xlsx"
    p = add(f, {"особа": "Анна", "твердження": "дочка Николая", "джерело": "книга", "рівень": "ймовірно",
                "модель читання": "Alpha"})
    assert p.returncode == 0, p.err


def test_duplicate_is_refused_unless_allowed(tmp_path):
    f = tmp_path / "led.xlsx"
    assert add(f, probable()).returncode == 0
    p = add(f, probable())
    assert p.returncode != 0 and "вже є" in (p.out + p.err)
    assert len(sheet(f)[1]) == 1
    p = add(f, [probable(claim="інше"), probable(claim="інше")])
    assert p.returncode != 0
    assert add(f, probable(), "--allow-duplicates").returncode == 0
    assert len(sheet(f)[1]) == 2


def test_ids_do_not_collide_after_a_row_is_deleted(tmp_path):
    f = tmp_path / "led.xlsx"
    add(f, [probable(claim=f"твердження {i}") for i in range(5)])
    wb = openpyxl.load_workbook(f)
    wb["Докази"].delete_rows(3)          # E002 removed by hand
    wb.save(f)
    add(f, probable(claim="нове"))
    ids = [r["ID"] for r in sheet(f)[1]]
    assert len(ids) == len(set(ids)) and "E006" in ids, ids


def test_two_date_columns_have_distinct_names(tmp_path):
    f = tmp_path / "led.xlsx"
    add(f, probable())
    head = sheet(f)[0]
    assert "Дата події" in head and "Дата перевірки" in head and "Дата" not in head


def test_check_date_only_with_checker(tmp_path):
    f = tmp_path / "led.xlsx"
    add(f, [probable(), probable(claim="перевірене", checked_by="Олена", checked_kind="людина")])
    rows = sheet(f)[1]
    assert rows[0]["Дата перевірки"] in (None, "")
    assert rows[1]["Дата перевірки"]
