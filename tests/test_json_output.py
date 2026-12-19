"""--format json for families.py, coverage.py, check_transcription.py;
check_transcription.py --strict."""
import json

from conftest import run, write_book


def test_families_json(book1890):
    p = run("families.py", book1890, "--surname", "Третьяк", "--format", "json")
    assert p.returncode == 0, p.err
    data = json.loads(p.out)
    fam = data["families"][0]
    assert fam["father"] == "Яков Антониев Третьяк"
    assert {c["name"] for c in fam["children"]} == {"Афанасий", "Савва"}
    assert fam["own_death"] and fam["own_death"][0]["cell"] == "Козак Яков Антониев Третьяк"


def test_coverage_json(twochurches):
    p = run("coverage.py", twochurches, "--format", "json")
    assert p.returncode == 0, p.err
    rows = json.loads(p.out)
    assert len(rows) == 2 and all(r["months"] == {"1": 1, "2": 1} for r in rows)
    assert rows[0]["missing"] == list(range(3, 13))


def test_check_transcription_json_and_strict(book1890, tmp_path):
    p = run("check_transcription.py", book1890, "--format", "json", "--strict")
    assert p.returncode == 0, p.err
    res = json.loads(p.out)
    assert res[0]["totals"]["birth"] == 5
    # a workbook with a «помилка»: a record without «Файл» (written by hand)
    import openpyxl
    f = tmp_path / "bad.xlsx"
    write_book(f, {"birth": [{"Город/Село": "с. Тест", "Церковь": "Тестова", "№ (м)": 1, "Имя": "Иван",
                              "Пол": "М", "Отец": "Петр Иванов Тестенко", "Файл": "1.png"}]})
    wb = openpyxl.load_workbook(f)
    ws = wb["Рождения"]
    col = [c.value for c in ws[1]].index("Файл") + 1
    ws.cell(row=2, column=col).value = None
    wb.save(f)
    p = run("check_transcription.py", f, "--strict")
    assert p.returncode == 1, p.out
    p = run("check_transcription.py", f)
    assert p.returncode == 0
