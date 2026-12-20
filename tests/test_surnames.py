"""B3/B4: exact surname matching across case forms, without merging
different surnames. Add a real case as one more row."""
import pytest

from conftest import run
from rodovid_common import match_surname

# query, form in the record — must match in exact mode
SAME = [
    ("Шульга", "Шульга"), ("Шульга", "Шульги"), ("Шульга", "Шульге"), ("Шульга", "Шульгу"),
    ("Шульга", "Шулга"), ("Шульга", "Шульгою"), ("Шульга", "Шульжиха"),
    ("Саенко", "Саенко"), ("Саенко", "Саенка"), ("Саенко", "Саенку"), ("Саенко", "Саєнко"),
    ("Бугай", "Бугай"), ("Бугай", "Бугая"), ("Бугай", "Бугаю"), ("Бугай", "Бугаем"),
    ("Бугай", "Бугаиха"),
    ("Третьяк", "Третьяк"), ("Третьяк", "Третяка"), ("Третьяк", "Третьякова"),
    ("Третьяк", "Третяк"), ("Третьяк", "Третьяку"), ("Третьяк", "Третьячиха"),
    ("Коваль", "Коваля"), ("Коваль", "Ковалю"), ("Коваль", "Ковалева"),
    ("Мороз", "Морозиха"), ("Мороз", "Мороза"), ("Мороз", "Морозова"),
    ("Мисюра", "Мисюрина"), ("Мисюра", "Мисюры"),
    ("Лысый", "Лысая"), ("Лысый", "Лысого"), ("Лысый", "Лысому"), ("Лысый", "Лисий"),
    ("Грушак", "Грушака"), ("Грушак", "Грушачиха"),
    ("Дубина", "Дубины"), ("Дубов", "Дубова"), ("Малина", "Малины"),
    ("Петренко", "Петренка"), ("Бугаенко", "Бугаенка"),
]

# pairs that are different surnames — must NOT match in exact mode
DIFFERENT = [
    ("Малый", "Малина"), ("Малина", "Малый"), ("Дубина", "Дубов"), ("Дубов", "Дубина"),
    ("Шульга", "Шульгин"), ("Бугай", "Бугаенко"), ("Третьяк", "Третьяков"),
    ("Мороз", "Морозов"), ("Саенко", "Саенков"), ("Петр", "Петренко"),
]


@pytest.mark.parametrize("query,form", SAME)
def test_exact_matches_case_forms(query, form):
    m = match_surname(f"козак Иван Петров {form}", query, "exact")
    assert m is not None and m.how == "exact" and m.score == 1.0, (query, form)


@pytest.mark.parametrize("query,form", DIFFERENT)
def test_exact_does_not_merge_different_surnames(query, form):
    assert match_surname(f"Иван Петров {form}", query, "exact") is None, (query, form)


@pytest.mark.parametrize("query,form", DIFFERENT)
def test_wider_modes_never_call_it_exact(query, form):
    for mode in ("prefix", "fuzzy"):
        m = match_surname(f"Иван Петров {form}", query, mode)
        assert m is None or (m.how != "exact" and m.score < 1.0), (query, form, mode, m)


def test_prefix_still_finds_derived_surnames():
    m = match_surname("Петр Иванов Бугаенко", "Бугай", "prefix")
    assert m and m.how == "prefix"


def test_fuzzy_still_finds_misreadings():
    m = match_surname("Иван Грушач", "Грушак", "fuzzy")
    assert m and m.how == "fuzzy" and m.score < 1
    assert match_surname("Иван Ушакова", "Грушак", "fuzzy") is None


def test_families_attaches_child_deaths_in_genitive(book1890):
    p = run("families.py", book1890, "--surname", "Шульга")
    assert p.returncode == 0, p.err
    sect = p.out.split("## Николай Прокофьев Шульга", 1)[1].split("\n## ", 1)[0]
    assert "Шульги дочь Анна" in sect, p.out
    p = run("families.py", book1890, "--surname", "Саенко")
    sect = p.out.split("## Иван Яковлев Саенко", 1)[1].split("\n## ", 1)[0]
    assert "Саенка сын Петр" in sect, p.out
