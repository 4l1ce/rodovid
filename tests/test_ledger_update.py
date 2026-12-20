"""B12: any field of a ledger row can be updated; the gate runs again."""
import json

import openpyxl

from conftest import make_compare, run

SCAN = "https://www.familysearch.org/ark:/61903/3:1:TEST-SCAN"
INDEX = "https://www.familysearch.org/ark:/61903/1:1:TEST-IDX"


def make(tmp_path):
    f = tmp_path / "led.xlsx"
    make_compare(tmp_path)
    rows = [
        {"person": "Тихон Шульга", "claim": "син Николая", "source": "книга 1888", "image": "зн. 293",
         "link": SCAN, "level": "confirmed", "read_by": "scan-reader", "read_model": "Alpha",
         "checked_by": "evidence-verifier", "checked_model": "Beta", "compare_file": "cmp.json"},
        {"person": "Анна Шульга", "claim": "дочка Николая", "source": "індекс FS", "link": INDEX,
         "level": "probable"},
    ]
    p = run("ledger.py", "add", f, "--json", json.dumps(rows, ensure_ascii=False))
    assert p.returncode == 0, p.err
    return f


def row(f, cid):
    ws = openpyxl.load_workbook(f)["Докази"]
    head = [c.value for c in ws[1]]
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0] == cid:
            return dict(zip(head, r))


def test_update_tree(tmp_path):
    f = make(tmp_path)
    p = run("ledger.py", "update", f, "--id", "E001", "--tree", "так, LTEST-001")
    assert p.returncode == 0, p.err
    assert row(f, "E001")["У дереві"] == "так, LTEST-001"


def test_update_link_after_the_scan_was_opened(tmp_path):
    f = make(tmp_path)
    p = run("ledger.py", "update", f, "--id", "E002", "--link", SCAN, "--image", "зн. 12")
    assert p.returncode == 0, p.err
    r = row(f, "E002")
    assert r["Посилання на скан"] == SCAN and r["Зображення / арк."] == "зн. 12"


def test_update_that_breaks_the_gate_is_refused(tmp_path):
    f = make(tmp_path)
    p = run("ledger.py", "update", f, "--id", "E001", "--link", INDEX, "--image", "індекс")
    assert p.returncode != 0
    assert row(f, "E001")["Посилання на скан"] == SCAN
    p = run("ledger.py", "update", f, "--id", "E001", "--checked-model", "Alpha")
    assert p.returncode != 0


def test_update_level_goes_through_the_gate(tmp_path):
    f = make(tmp_path)
    p = run("ledger.py", "update", f, "--id", "E002", "--level", "confirmed")
    assert p.returncode != 0
    p = run("ledger.py", "update", f, "--id", "E001", "--level", "гіпотеза")
    assert p.returncode == 0, p.err
    assert row(f, "E001")["Рівень"] == "гіпотеза"


def test_update_unknown_id(tmp_path):
    f = make(tmp_path)
    p = run("ledger.py", "update", f, "--id", "E099", "--tree", "так")
    assert p.returncode != 0 and "E099" in (p.out + p.err)


def test_update_can_clear_a_field(tmp_path):
    f = make(tmp_path)
    assert run("ledger.py", "update", f, "--id", "E001", "--tree", "так").returncode == 0
    p = run("ledger.py", "update", f, "--id", "E001", "--tree", "")
    assert p.returncode == 0, p.err
    assert row(f, "E001")["У дереві"] in (None, "")
