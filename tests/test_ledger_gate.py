"""B11: the «confirmed» gate needs an independent check: a different model
for an agent, or the person / a printed edition; a scan, not an index."""
import json

import pytest

from conftest import make_compare, run

SCAN = "https://www.familysearch.org/ark:/61903/3:1:TEST-SCAN"
INDEX = "https://www.familysearch.org/ark:/61903/1:1:TEST-IDX"


def claim(**kw):
    c = {"person": "Тихон Шульга", "claim": "син Николая Прокофьевича", "source": "тестова книга 1888",
         "image": "зн. 293", "link": SCAN, "level": "confirmed", "read_by": "scan-reader",
         "transcript": "Тихон Николаев Шульга"}
    c.update(kw)
    return c


def add(tmp_path, c):
    f = tmp_path / "led.xlsx"
    make_compare(tmp_path)
    return run("ledger.py", "add", f, "--json", json.dumps(c, ensure_ascii=False))


def test_same_model_in_brackets_is_refused(tmp_path):
    p = add(tmp_path, claim(read_by="scan-reader (Fable)", checked_by="evidence-verifier (Fable)"))
    assert p.returncode != 0 and "та сама модель" in (p.out + p.err)


def test_same_model_in_fields_is_refused(tmp_path):
    p = add(tmp_path, claim(read_model="claude-fable-5-2", checked_by="evidence-verifier",
                            checked_model="Fable"))
    assert p.returncode != 0 and "та сама модель" in (p.out + p.err)


def test_agent_check_without_models_is_refused(tmp_path):
    p = add(tmp_path, claim(checked_by="evidence-verifier"))
    assert p.returncode != 0 and "без моделі" in (p.out + p.err)


def test_index_image_with_index_link_is_refused(tmp_path):
    p = add(tmp_path, claim(image="індекс", link=INDEX, read_model="A", checked_by="evidence-verifier",
                            checked_model="B"))
    assert p.returncode != 0 and "індекс" in (p.out + p.err)


def test_index_link_without_image_number_is_refused(tmp_path):
    p = add(tmp_path, claim(image="скан", link=INDEX, read_model="A", checked_by="evidence-verifier",
                            checked_model="B"))
    assert p.returncode != 0


def test_index_link_with_real_image_number_passes(tmp_path):
    p = add(tmp_path, claim(image="зн. 293", link=INDEX, read_model="Alpha", checked_by="evidence-verifier",
                            checked_model="Beta", compare_file="cmp.json"))
    assert p.returncode == 0, p.err


def test_different_models_pass(tmp_path):
    p = add(tmp_path, claim(read_by="scan-reader (Alpha)", checked_by="evidence-verifier (Beta)",
                            compare_file="cmp.json"))
    assert p.returncode == 0, p.err


def test_models_can_come_from_the_comparison_file(tmp_path):
    p = add(tmp_path, claim(checked_by="evidence-verifier", compare_file="cmp.json"))
    assert p.returncode == 0, p.err


def test_agent_check_needs_a_comparison_file(tmp_path):
    p = add(tmp_path, claim(read_model="Alpha", checked_by="evidence-verifier", checked_model="Beta"))
    assert p.returncode != 0 and "файлу звірки" in p.err
    p = add(tmp_path, claim(read_model="Alpha", checked_by="evidence-verifier", checked_model="Beta",
                            compare_file="немає.json"))
    assert p.returncode != 0 and "не знайдено" in p.err


def test_comparison_with_disagreement_is_refused(tmp_path):
    make_compare(tmp_path, "bad.json", decisive=None)     # «Восприемники» differ
    p = run("ledger.py", "add", tmp_path / "led.xlsx", "--json", json.dumps(
        claim(read_model="Alpha", checked_by="evidence-verifier", checked_model="Beta",
              compare_file="bad.json"), ensure_ascii=False))
    assert p.returncode != 0 and "розбіжност" in p.err


def test_models_must_match_the_comparison_file(tmp_path):
    p = add(tmp_path, claim(read_model="Gamma", checked_by="evidence-verifier", checked_model="Beta",
                            compare_file="cmp.json"))
    assert p.returncode != 0 and "файлі звірки" in p.err


@pytest.mark.parametrize("who,kind", [("Олена, власниця справи", "людина"),
                                      ("друковане видання 1902 р.", "друковане видання"),
                                      ("Олена", "людина")])
def test_person_or_edition_needs_no_model(tmp_path, who, kind):
    p = add(tmp_path, claim(checked_by=who, checked_kind=kind))
    assert p.returncode == 0, p.err


def test_unknown_checker_kind_must_be_named(tmp_path):
    p = add(tmp_path, claim(checked_by="Олена"))
    assert p.returncode != 0 and "checked_kind" in (p.out + p.err)


def test_not_independent_mark_is_refused(tmp_path):
    p = add(tmp_path, claim(checked_by="evidence-verifier, не незалежне", read_model="Alpha",
                            checked_model="Beta", compare_file="cmp.json"))
    assert p.returncode != 0


def test_set_needs_models_too(tmp_path):
    f = tmp_path / "led.xlsx"
    p = run("ledger.py", "add", f, "--json", json.dumps(claim(level="probable"), ensure_ascii=False))
    assert p.returncode == 0, p.err
    p = run("ledger.py", "set", f, "--id", "E001", "--level", "confirmed", "--checked-by", "evidence-verifier")
    assert p.returncode != 0
    p = run("ledger.py", "set", f, "--id", "E001", "--level", "confirmed", "--checked-by", "evidence-verifier",
            "--read-model", "Alpha", "--checked-model", "Beta")
    assert p.returncode != 0                       # no comparison file yet
    make_compare(tmp_path)
    p = run("ledger.py", "set", f, "--id", "E001", "--level", "confirmed", "--checked-by", "evidence-verifier",
            "--read-model", "Alpha", "--checked-model", "Beta", "--compare-file", "cmp.json")
    assert p.returncode == 0, p.err
