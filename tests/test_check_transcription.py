"""B7 and QA checks of check_transcription.py."""
from conftest import run


def test_multi_year_workbook_has_no_false_duplicates(multiyear):
    p = run("check_transcription.py", multiyear)
    assert p.returncode == 0, p.err
    assert "повтор номерів" not in p.out, p.out
    assert "пропущені номери" not in p.out, p.out


def test_real_duplicate_in_one_year_is_still_found(tmp_path):
    from conftest import write_book
    rows = [{"Город/Село": "с. Вибли", "Церковь": "Николаевская", "№ (м)": 1,
             "Дата рождения": "1889-03-05", "Имя": n, "Пол": "М", "Отец": "Тихон Николаев Шульга",
             "Мать": "Анна Петрова", "Файл": f"{i}.png"} for i, n in enumerate(["Иван", "Петр"])]
    write_book(tmp_path / "Вибли індекс.xlsx", {"birth": rows})
    p = run("check_transcription.py", tmp_path)
    assert "повтор номерів [1]" in p.out, p.out
