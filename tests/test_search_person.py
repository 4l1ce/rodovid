"""B10: --given / --patronymic are checked within one person."""
import json

from conftest import run, write_book


def hits(*args):
    p = run("search_index.py", *args, "--format", "json")
    assert p.returncode == 0, p.err
    return json.loads(p.out)


def test_given_must_belong_to_the_surname_bearer(book1890):
    # «козак Иван Петров Бугай и девица Мария Иванова Шульга»: Иван is a Бугай
    rows = hits(book1890, "--surname", "Шульга", "--given", "Иван")
    assert not any("Иван Петров Бугай" in r["cell"] for r in rows), rows


def test_given_found_on_father_and_in_genitive(book1890):
    rows = hits(book1890, "--surname", "Шульга", "--given", "Николай")
    cells = " | ".join(r["cell"] for r in rows)
    assert "Николай Прокофьев Шульга" in cells
    assert "Николая Прокофьева Шульги дочь Анна" in cells


def test_given_names_the_child_of_the_surname_bearer(book1890):
    rows = hits(book1890, "--surname", "Третьяк", "--given", "Афанасий")
    assert any(r["role"].startswith("батько") and "Яков Антониев Третьяк" in r["cell"] for r in rows)


def test_patronymic_does_not_match_a_surname(tmp_path):
    write_book(tmp_path / "Борзнянський повіт 1892 рік метрики.xlsx", {"birth": [
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (м)": 1, "Дата рождения": "1892-01-02",
         "Имя": "Павел", "Пол": "М", "Отец": "Иван Сидоров Петренко", "Мать": "Анна Петрова",
         "Файл": "001.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (м)": 2, "Дата рождения": "1892-01-03",
         "Имя": "Яков", "Пол": "М", "Отец": "Иван Петров Петренко", "Мать": "Анна Петрова",
         "Файл": "002.png"},
    ]})
    rows = hits(tmp_path, "--surname", "Петренко", "--patronymic", "Петр")
    assert [r["cell"] for r in rows] == ["Иван Петров Петренко"], rows


def test_given_in_genitive(tmp_path):
    write_book(tmp_path / "Борзнянський повіт 1893 рік метрики.xlsx", {"death": [
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (м)": 1, "Дата смерти": "1893-04-02",
         "Умерший": "Козака Якова Третяка сын Афанасий", "Пол": "М", "Возраст": "2",
         "Файл": "001.png"},
    ]})
    rows = hits(tmp_path, "--surname", "Третьяк", "--given", "Яков")
    assert len(rows) == 1, rows
    rows = hits(tmp_path, "--surname", "Третьяк", "--given", "Афанасий")
    assert len(rows) == 1, rows
    rows = hits(tmp_path, "--surname", "Третьяк", "--given", "Петр")
    assert rows == [], rows
