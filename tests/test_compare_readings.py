"""N1: compare_readings.py — two readings field by field."""
import json

from conftest import run
from notes_fixtures import FIRST, SECOND, write


def test_disagreement_found_and_spelling_folded(tmp_path):
    a, b = write(tmp_path / "a.md", FIRST), write(tmp_path / "b.md", SECOND)
    p = run("compare_readings.py", a, b, "--out", tmp_path / "cmp.json")
    assert p.returncode == 0, p.err
    assert "## Розбіжності" in p.out and "Бугаев" in p.out
    res = json.loads((tmp_path / "cmp.json").read_text(encoding="utf-8"))
    assert [d["field"] for d in res["disagreements"]] == ["Восприемники"]
    agreed = {(d["entry"], d["field"]) for d in res["agreed"]}
    # «Іаковъ Антоніевъ Шульга» = «Иаков Антониев Шульга»
    assert ("5", "Отец") in agreed and ("5", "Имя") in agreed and ("6", "Дата рождения") in agreed
    assert res["independent"] and not res["ok"]


def test_ok_when_decisive_fields_agree(tmp_path):
    a, b = write(tmp_path / "a.md", FIRST), write(tmp_path / "b.md", SECOND)
    p = run("compare_readings.py", a, b, "--decisive", "Отец,Мать", "--format", "json")
    res = json.loads(p.out)
    assert res["ok"] and res["decisive"] == ["мать", "отец"]


def test_same_model_is_not_independent(tmp_path):
    a = write(tmp_path / "a.md", FIRST)
    b = write(tmp_path / "b.md", SECOND.replace("beta-model", "Alpha-Model 2"))
    res = json.loads(run("compare_readings.py", a, b, "--decisive", "Отец", "--format", "json").out)
    assert not res["independent"] and not res["ok"]
    p = run("compare_readings.py", a, b, "--decisive", "Отец")
    assert "не незалежне" in p.out


def test_numbers_compared_as_numbers(tmp_path):
    a = write(tmp_path / "a.md", FIRST.replace("| 293 | 6 | Пол | Ж | — |", "| 293 | 6 | Возраст | 020 | — |"))
    b = write(tmp_path / "b.md", SECOND + "| 293 | 6 | Возраст | 20 | — |\n")
    res = json.loads(run("compare_readings.py", a, b, "--decisive", "Возраст", "--format", "json").out)
    assert res["ok"], res


def test_uncertain_and_missing_block_ok(tmp_path):
    a = write(tmp_path / "a.md", FIRST.replace("Наталія Данилова", "Наталія Данилова(?)"))
    b = write(tmp_path / "b.md", SECOND)
    res = json.loads(run("compare_readings.py", a, b, "--decisive", "Мать", "--format", "json").out)
    assert res["uncertain"] and not res["ok"]
    res = json.loads(run("compare_readings.py", a, b, "--decisive", "Пол", "--format", "json").out)
    assert res["missing"] and not res["ok"]
