"""B16: user errors end in one clear Ukrainian line and exit code 2."""
import json
import os
import subprocess
import sys

import pytest

from conftest import SCRIPTS, run


def one_line_error(p):
    assert p.returncode == 2, (p.returncode, p.out, p.err)
    assert "Traceback" not in p.err, p.err
    lines = [l for l in p.err.splitlines() if l.strip()]
    assert len(lines) == 1, p.err
    assert any("а" <= ch <= "я" or ch in "іїєґ" for ch in lines[0].lower()), lines[0]


@pytest.mark.parametrize("script", ["search_index.py", "families.py"])
def test_missing_path(tmp_path, script):
    one_line_error(run(script, tmp_path / "немає", "--surname", "Шульга"))


@pytest.mark.parametrize("script", ["coverage.py", "check_transcription.py"])
def test_missing_path_no_surname(tmp_path, script):
    one_line_error(run(script, tmp_path / "немає"))


def test_folder_without_workbooks(tmp_path):
    one_line_error(run("search_index.py", tmp_path, "--surname", "Шульга"))


def test_unknown_kind(book1890):
    one_line_error(run("search_index.py", book1890, "--surname", "Шульга", "--kind", "похорон"))


@pytest.mark.parametrize("kind", ["смерти", "смерті", "death", "Смерть"])
def test_russian_and_ukrainian_kind_names(book1890, kind):
    p = run("search_index.py", book1890, "--surname", "Шульга", "--kind", kind, "--format", "json")
    assert p.returncode == 0, p.err
    assert {r["sheet"] for r in json.loads(p.out)} == {"Смерти"}
    p = run("coverage.py", book1890, "--kind", kind)
    assert p.returncode == 0, p.err
    assert "смерті" in p.out and "народження" not in p.out


def test_xls_file(tmp_path):
    f = tmp_path / "Борзнянський повіт 1890 рік метрики.xls"
    f.write_bytes(b"\xd0\xcf\x11\xe0 not really")
    one_line_error(run("search_index.py", f, "--surname", "Шульга"))


def test_xls_in_a_folder_is_skipped_with_a_note(book1890):
    (book1890 / "старий.xls").write_bytes(b"\xd0\xcf\x11\xe0")
    p = run("search_index.py", book1890, "--surname", "Шульга")
    assert p.returncode == 0, p.err
    assert "старий.xls" in p.err


def test_not_an_xlsx(tmp_path):
    f = tmp_path / "індекс.xlsx"
    f.write_text("не xlsx", encoding="utf-8")
    one_line_error(run("coverage.py", f))


@pytest.mark.parametrize("args", [
    ["summary", "{d}/немає.xlsx"], ["export-md", "{d}/немає.xlsx"],
    ["update", "{d}/немає.xlsx", "--id", "E001", "--tree", "так"],
    ["add", "{d}/led.xlsx", "--json", "{{not json"],
    ["add", "{d}/led.xlsx", "--from", "{d}/немає.json"],
])
def test_ledger_user_errors(tmp_path, args):
    one_line_error(run("ledger.py", *[a.format(d=tmp_path) for a in args]))


@pytest.mark.parametrize("args", [
    ["add", "{d}/x.xlsx", "--sheet", "birth", "--json", "{{not json"],
    ["add", "{d}/x.xlsx", "--sheet", "birth", "--from", "{d}/немає.json"],
    ["update", "{d}/немає.xlsx", "--sheet", "birth", "--name", "Иван", "--set", "{{}}"],
])
def test_writer_user_errors(tmp_path, args):
    one_line_error(run("index_writer.py", *[a.format(d=tmp_path) for a in args]))


@pytest.mark.parametrize("script,args", [
    ("search_index.py", [".", "--surname", "Шульга"]), ("ledger.py", ["summary", "x.xlsx"]),
    ("index_writer.py", ["init", "x.xlsx"]),
])
def test_missing_openpyxl(tmp_path, script, args):
    code = ("import runpy, sys; sys.modules['openpyxl'] = None; "
            f"sys.path.insert(0, {os.path.dirname(SCRIPTS[script])!r}); "
            f"sys.argv = [{SCRIPTS[script]!r}] + {args!r}; "
            f"runpy.run_path({SCRIPTS[script]!r}, run_name='__main__')")
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, cwd=tmp_path)
    p.out, p.err = p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    one_line_error(p)
    assert "pip install openpyxl" in p.err
