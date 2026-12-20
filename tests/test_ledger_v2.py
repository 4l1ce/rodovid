"""N4: ledger check (gate over the whole file) and «index only» in summary."""
import json

import openpyxl

from conftest import make_compare, run

SCAN = "https://www.familysearch.org/ark:/61903/3:1:TEST-SCAN"
INDEX = "https://www.familysearch.org/ark:/61903/1:1:TEST-IDX"


def make(tmp_path):
    make_compare(tmp_path)
    f = tmp_path / "led.xlsx"
    p = run("ledger.py", "add", f, "--json", json.dumps([
        {"person": "Тихон", "claim": "син Николая", "source": "книга", "image": "зн. 1", "link": SCAN,
         "level": "confirmed", "read_by": "scan-reader", "read_model": "Alpha",
         "checked_by": "evidence-verifier", "checked_model": "Beta", "compare_file": "cmp.json"},
        {"person": "Анна", "claim": "дочка Николая", "source": "індекс FS", "link": INDEX,
         "level": "probable"},
        {"person": "Петро", "claim": "син Тихона", "source": "індекс", "image": "індекс", "level": "probable"},
    ], ensure_ascii=False))
    assert p.returncode == 0, p.err
    return f


def test_check_clean_file(tmp_path):
    p = run("ledger.py", "check", make(tmp_path))
    assert p.returncode == 0 and "Усі 3" in p.out, p.out


def test_check_finds_hand_edits(tmp_path):
    f = make(tmp_path)
    wb = openpyxl.load_workbook(f)
    ws = wb["Докази"]
    head = {c.value: c.column for c in ws[1]}
    ws.cell(row=3, column=head["Рівень"]).value = "підтверджено"     # Анна, index only
    ws.cell(row=4, column=head["Рівень"]).value = "майже певно"       # not a level
    wb.save(f)
    p = run("ledger.py", "check", f)
    assert p.returncode == 1
    assert "E002" in p.out and "E003" in p.out and "E001" not in p.out


def test_summary_lists_index_only(tmp_path):
    p = run("ledger.py", "summary", make(tmp_path))
    assert p.returncode == 0, p.err
    part = p.out.split("Лише індекс", 1)[1]
    assert "E002" in part and "E003" in part and "E001" not in part


def test_columns_found_by_header_not_position(tmp_path):
    f = make(tmp_path)
    wb = openpyxl.load_workbook(f)
    ws = wb["Докази"]
    ws.move_range("B1:B4", cols=ws.max_column)       # move «Особа» to the far right
    ws.delete_cols(2)
    wb.save(f)
    p = run("ledger.py", "export-md", f)
    assert p.returncode == 0 and "Тихон: син Николая" in p.out, p.out
    p = run("ledger.py", "update", f, "--id", "E002", "--person", "Анна Шульга")
    assert p.returncode == 0, p.err
    assert "Анна Шульга: дочка Николая" in run("ledger.py", "export-md", f).out


def test_check_and_done_report_duplicate_ids(tmp_path):
    f = make(tmp_path)
    wb = openpyxl.load_workbook(f)
    ws = wb["Докази"]
    head = {c.value: c.column for c in ws[1]}
    ws.cell(row=4, column=head["ID"]).value = "E002"        # a 0.6.0 ledger could hold this
    wb.save(f)
    for cmd in ("check", "done"):
        p = run("ledger.py", cmd, f)
        assert p.returncode == 1, (cmd, p.out)
        assert "E002" in p.out and "двічі" in p.out, (cmd, p.out)
