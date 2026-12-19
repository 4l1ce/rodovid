"""B14: index_writer update, no duplicates, validated dates and sex."""
import json

import openpyxl
import pytest

from conftest import borzna_1890, run

SCAN = "https://www.familysearch.org/ark:/61903/3:1:TEST-SCAN"


def book(tmp_path):
    f = tmp_path / "Борзнянський повіт 1890 рік метрики.xlsx"
    p = run("index_writer.py", "add", f, "--sheet", "birth",
            "--json", json.dumps(borzna_1890()["birth"][:3], ensure_ascii=False))
    assert p.returncode == 0, p.err
    return f


def births(f):
    ws = openpyxl.load_workbook(f)["Рождения"]
    head = [c.value for c in ws[1]]
    return [dict(zip(head, r)) for r in ws.iter_rows(min_row=2, values_only=True) if any(r)]


def test_readding_the_same_rows_is_refused(tmp_path):
    f = book(tmp_path)
    p = run("index_writer.py", "add", f, "--sheet", "birth",
            "--json", json.dumps(borzna_1890()["birth"][:3], ensure_ascii=False))
    assert p.returncode != 0 and "вже є" in p.err
    assert len(births(f)) == 3


def test_allow_duplicates(tmp_path):
    f = book(tmp_path)
    p = run("index_writer.py", "add", f, "--sheet", "birth", "--allow-duplicates",
            "--json", json.dumps(borzna_1890()["birth"][:1], ensure_ascii=False))
    assert p.returncode == 0, p.err
    assert len(births(f)) == 4


@pytest.mark.parametrize("field,value", [("Дата рождения", "5 марта 1890"), ("Дата рождения", "1890-13-01"),
                                         ("Дата рождения", "1890-02-30"), ("Пол", "чол"), ("Пол", "M")])
def test_bad_values_are_refused(tmp_path, field, value):
    row = dict(borzna_1890()["birth"][0], **{field: value})
    p = run("index_writer.py", "add", tmp_path / "x.xlsx", "--sheet", "birth",
            "--json", json.dumps(row, ensure_ascii=False))
    assert p.returncode != 0 and field in p.err, p.err


def test_julian_leap_day_and_partial_dates_are_accepted(tmp_path):
    rows = [dict(borzna_1890()["birth"][0], **{"Дата рождения": "1900-02-29", "№ (м)": 7}),
            dict(borzna_1890()["birth"][0], **{"Дата рождения": "1890", "№ (м)": 8}),
            dict(borzna_1890()["birth"][0], **{"Пол": "м", "№ (м)": 9})]
    p = run("index_writer.py", "add", tmp_path / "x.xlsx", "--sheet", "birth",
            "--json", json.dumps(rows, ensure_ascii=False))
    assert p.returncode == 0, p.err
    assert births(tmp_path / "x.xlsx")[2]["Пол"] == "М"


def test_update_file_after_the_scan_was_opened(tmp_path):
    f = book(tmp_path)
    p = run("index_writer.py", "update", f, "--sheet", "birth", "--church", "Троицкая",
            "--year", "1890", "--number", "2", "--name", "Петр", "--set", json.dumps({"Файл": SCAN}))
    assert p.returncode == 0, p.err
    rows = births(f)
    assert [r["Файл"] for r in rows] == ["001.png", "002.png", SCAN]


def test_update_needs_exactly_one_row(tmp_path):
    f = book(tmp_path)
    p = run("index_writer.py", "update", f, "--sheet", "birth", "--church", "Троицкая",
            "--set", json.dumps({"Файл": SCAN}))
    assert p.returncode != 0 and "3 рядків" in p.err
    p = run("index_writer.py", "update", f, "--sheet", "birth", "--name", "Нема",
            "--set", json.dumps({"Файл": SCAN}))
    assert p.returncode != 0


def test_update_validates_values(tmp_path):
    f = book(tmp_path)
    p = run("index_writer.py", "update", f, "--sheet", "birth", "--name", "Афанасий",
            "--set", json.dumps({"Пол": "чол"}, ensure_ascii=False))
    assert p.returncode != 0
