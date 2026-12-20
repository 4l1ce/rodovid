"""N3: household sheet «Двори» and households.py (invented people)."""
import json

import pytest

from conftest import run


def rows():
    def p(src, year, no, name, role, age, file):
        return {"Джерело": src, "Рік": year, "Місце": "с. Тестове", "№ двору": no, "Особа": name,
                "Роль у дворі": role, "Вік": age, "Стан": "козаки", "Файл": file}
    a, b = "Тестовий опис", "Тестова ревізія"
    return [
        p(a, 1766, 43, "Марія Игнатова Шулжиха", "голова", 50, "зн. 56"),
        p(a, 1766, 43, "Иван", "син", 20, "зн. 56"),
        p(a, 1766, 43, "Устинія Матвеева", "невістка", 20, "зн. 56"),
        p(a, 1766, 43, "Григорій", "син", 13, "зн. 56"),
        p(a, 1766, 43, "Савва", "син", 11, "зн. 56"),
        p(a, 1766, 44, "Карпо", "робітник", 40, "зн. 57"),
        p(a, 1766, 44, "Евдокія", "дружина", 24, "зн. 57"),
        p(b, 1782, 12, "Иван Шульга", "голова", 36, "зн. 101"),
        p(b, 1782, 12, "Устинія", "дружина", 35, "зн. 101"),
        p(b, 1782, 12, "Григорій", "брат", 29, "зн. 101"),
        p(b, 1782, 12, "Петро", "син", 10, "зн. 101"),
        p(b, 1782, 13, "Карпо Дубина", "голова", 50, "зн. 102"),
        p(b, 1782, 13, "Евдокія", "дружина", 40, "зн. 102"),
        p(b, 1782, 14, "Тимофій Бугай", "голова", 60, "зн. 103"),
    ]


@pytest.fixture
def census(tmp_path):
    f = tmp_path / "Тестове двори.xlsx"
    p = run("index_writer.py", "add", f, "--sheet", "household", "--json", json.dumps(rows(), ensure_ascii=False))
    assert p.returncode == 0, p.err
    return tmp_path


def test_household_sheet_validation(tmp_path):
    bad = dict(rows()[0], **{"Рік": "1766-й"})
    p = run("index_writer.py", "add", tmp_path / "x.xlsx", "--sheet", "household",
            "--json", json.dumps(bad, ensure_ascii=False))
    assert p.returncode != 0 and "Рік" in p.err
    bad = dict(rows()[0], **{"Двір": 4})
    p = run("index_writer.py", "add", tmp_path / "x.xlsx", "--sheet", "household",
            "--json", json.dumps(bad, ensure_ascii=False))
    assert p.returncode != 0


def test_household_duplicates_and_update(census):
    f = census / "Тестове двори.xlsx"
    p = run("index_writer.py", "add", f, "--sheet", "household", "--json", json.dumps(rows()[:1], ensure_ascii=False))
    assert p.returncode != 0
    p = run("index_writer.py", "update", f, "--sheet", "household", "--year", "1782", "--number", "14",
            "--name", "Тимофій", "--set", json.dumps({"Файл": "https://www.familysearch.org/ark:/61903/3:1:TEST"}))
    assert p.returncode == 0, p.err


def test_lines_up_households(census):
    p = run("households.py", census, "--format", "json")
    assert p.returncode == 0, p.err
    res = json.loads(p.out)
    lines = {tuple(r["households"]): r for r in res}
    shulha = lines[("Тестовий опис, 1766, двір 43", "Тестова ревізія, 1782, двір 12")]
    assert {x["name"] for x in shulha["disappeared"]} == {"Марія Игнатова Шулжиха", "Савва"}
    assert {x["name"] for x in shulha["appeared"]} == {"Петро"}
    assert not shulha["age_flags"]
    karpo = lines[("Тестовий опис, 1766, двір 44", "Тестова ревізія, 1782, двір 13")]
    assert len(karpo["age_flags"]) == 1 and "Карпо" in karpo["age_flags"][0]
    assert ("Тестова ревізія, 1782, двір 14",) in lines


def test_markdown_and_surname_filter(census):
    p = run("households.py", census, "--surname", "Шульга")
    assert p.returncode == 0, p.err
    assert "двір 43 → Тестова ревізія, 1782, двір 12" in p.out and "З'явились: Петро" in p.out
    assert "двір 13" not in p.out


def test_metric_scripts_ignore_the_household_sheet(census):
    assert run("coverage.py", census).returncode == 0
    p = run("search_index.py", census, "--surname", "Шульга", "--kind", "двори")
    assert p.returncode == 0 and "Иван Шульга" in p.out


def test_no_household_sheet(tmp_path):
    from conftest import borzna_1890, write_book
    write_book(tmp_path / "Борзнянський повіт 1890 рік метрики.xlsx", borzna_1890())
    p = run("households.py", tmp_path)
    assert p.returncode == 2 and "Двори" in p.err
