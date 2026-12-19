"""T10: ledger.py done prints the unmet items of the Definition of done."""
import json

import openpyxl

from conftest import make_compare, run

SCAN = "https://www.familysearch.org/ark:/61903/3:1:TEST-SCAN"


def make(tmp_path, rows):
    f = tmp_path / "led.xlsx"
    p = run("ledger.py", "add", f, "--json", json.dumps(rows, ensure_ascii=False))
    assert p.returncode == 0, p.err
    return f


def test_all_met(tmp_path):
    make_compare(tmp_path)
    f = make(tmp_path, [
        {"person": "Тихон", "claim": "син Николая", "source": "книга", "image": "зн. 1", "link": SCAN,
         "level": "confirmed", "read_by": "scan-reader", "read_model": "Alpha", "checked_by": "evidence-verifier",
         "checked_model": "Beta", "compare_file": "cmp.json"},
        {"person": "Анна", "claim": "смерть до 1900", "source": "метрики 1890–1899, повні (coverage)",
         "level": "not_found"},
        {"person": "Діомид", "claim": "брат Николая", "source": "поручитель", "level": "hypothesis",
         "tree": "так, з позначкою «гіпотеза»"},
    ])
    p = run("ledger.py", "done", f)
    assert p.returncode == 0, p.out + p.err
    assert "усі 3" in p.out


def test_unmet_items_are_listed(tmp_path):
    f = make(tmp_path, [
        {"person": "Діомид", "claim": "брат Николая", "source": "поручитель", "level": "hypothesis",
         "tree": "так, LTEST-1"},
        {"person": "Тихон", "claim": "син Николая", "source": "книга", "image": "зн. 1", "link": SCAN,
         "level": "probable", "read_by": "scan-reader"},
    ])
    # a confirmed row edited by hand in Excel, and a not_found without a source
    wb = openpyxl.load_workbook(f)
    ws = wb["Докази"]
    head = {c.value: c.column for c in ws[1]}
    ws.cell(row=3, column=head["Рівень"], value="підтверджено")
    ws.append(["E003", "Анна", "смерть до 1900"] + [None] * 7 + ["не знайдено"])
    wb.save(f)
    p = run("ledger.py", "done", f)
    assert p.returncode == 1
    assert "E001" in p.out and "гіпотеза в дереві" in p.out
    assert "E002" in p.out and "без незалежної перевірки" in p.out
    assert "E003" in p.out and "де шукали" in p.out
