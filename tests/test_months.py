"""B1: coverage.py must recognise month names in every form used in books."""
import pytest

from conftest import load, run, write_book

FORMS = {
    "ru_nom": ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август",
               "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"],
    "ru_gen": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
               "сентября", "октября", "ноября", "декабря"],
    "ua_nom": ["Січень", "Лютий", "Березень", "Квітень", "Травень", "Червень", "Липень",
               "Серпень", "Вересень", "Жовтень", "Листопад", "Грудень"],
    "ua_gen": ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня",
               "вересня", "жовтня", "листопада", "грудня"],
    "numbers": [str(i) for i in range(1, 13)],
    "old": ["Генварь", "Февраль", "Мартъ", "Апрѣль", "Май", "Іюнь", "Іюль", "Августъ",
            "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"],
}


@pytest.mark.parametrize("form", sorted(FORMS))
def test_month_of_all_forms(form):
    cov = load("coverage.py")
    for i, name in enumerate(FORMS[form], start=1):
        assert cov.month_number(name) == i, (form, name)


def test_month_numbers_as_int():
    cov = load("coverage.py")
    assert cov.month_number(3) == 3
    assert cov.month_number("13") is None
    assert cov.month_number("") is None


@pytest.mark.parametrize("form", sorted(FORMS))
def test_coverage_report_has_no_missing_months(tmp_path, form):
    rows = [{"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (м)": i, "Месяц": m,
             "День рожд.": 5, "Имя": "Иван", "Пол": "М", "Отец": "Яков Антониев Третьяк",
             "Мать": "Наталия Данилова", "Файл": f"{i:03d}.png"}
            for i, m in enumerate(FORMS[form], start=1)]
    write_book(tmp_path / "Борзнянський повіт 1885 рік метрики.xlsx", {"birth": rows})
    p = run("coverage.py", tmp_path)
    assert p.returncode == 0, p.err
    line = [l for l in p.out.splitlines() if l.startswith("| 1885")][0]
    cells = [c.strip() for c in line.strip("|").split("|")]
    assert cells[3:15] == ["1"] * 12, line
    assert cells[15] == "·", line          # «без міс.» is empty
    assert cells[16].startswith("—"), line  # no missing months
