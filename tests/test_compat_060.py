"""Files made by the 0.6.0 scripts open and extend with the new ones."""
import json
import os
import shutil
import subprocess
import sys

import openpyxl
import pytest

from conftest import ROOT, borzna_1890, run

OLD = {"index_writer.py": "skills/scan-transcribe/scripts/index_writer.py",
       "ledger.py": "skills/evidence-ledger/scripts/ledger.py"}


@pytest.fixture(scope="module")
def old_scripts(tmp_path_factory):
    if not shutil.which("git"):
        pytest.skip("git is not available")
    d = tmp_path_factory.mktemp("v060")
    for name, path in OLD.items():
        p = subprocess.run(["git", "-C", ROOT, "show", f"v0.6.0:{path}"], capture_output=True)
        if p.returncode != 0:
            pytest.skip("tag v0.6.0 is not available (shallow clone?)")
        (d / name).write_bytes(p.stdout)
    return d


def old(old_scripts, script, *args):
    p = subprocess.run([sys.executable, str(old_scripts / script), *map(str, args)], capture_output=True)
    assert p.returncode == 0, p.stderr.decode("utf-8", "replace")


def test_060_index_workbook(old_scripts, tmp_path):
    book = tmp_path / "Борзнянський повіт 1890 рік метрики.xlsx"
    old(old_scripts, "index_writer.py", "init", book)
    for kind, rows in borzna_1890().items():
        old(old_scripts, "index_writer.py", "add", book, "--sheet", kind,
            "--json", json.dumps(rows, ensure_ascii=False))
    for script, args in (("search_index.py", ["--surname", "Шульга"]), ("families.py", ["--surname", "Бугай"]),
                         ("coverage.py", []), ("check_transcription.py", [])):
        p = run(script, tmp_path, *args)
        assert p.returncode == 0, (script, p.err)
    # extend with the new writer: a new row, a refused duplicate, an update
    new_row = dict(borzna_1890()["birth"][0], **{"№ (м)": 9, "Имя": "Григорий"})
    assert run("index_writer.py", "add", book, "--sheet", "birth",
               "--json", json.dumps([new_row], ensure_ascii=False)).returncode == 0
    assert run("index_writer.py", "add", book, "--sheet", "birth",
               "--json", json.dumps([new_row], ensure_ascii=False)).returncode != 0
    p = run("index_writer.py", "update", book, "--sheet", "birth", "--name", "Григорий",
            "--set", json.dumps({"Файл": "https://www.familysearch.org/ark:/61903/3:1:TEST-9"}))
    assert p.returncode == 0, p.err


def test_060_ledger(old_scripts, tmp_path):
    led = tmp_path / "справа-докази.xlsx"
    old(old_scripts, "ledger.py", "init", led)
    old(old_scripts, "ledger.py", "add", led, "--json", json.dumps([
        {"person": "Тихон Шульга", "claim": "син Николая", "source": "книга 1888", "image": "зн. 293",
         "link": "https://www.familysearch.org/ark:/61903/3:1:TEST", "level": "confirmed",
         "read_by": "scan-reader", "checked_by": "evidence-verifier"},
        {"person": "Анна", "claim": "дочка Николая", "source": "індекс", "level": "probable",
         "read_by": "scan-reader"},
    ], ensure_ascii=False))
    for args in (["summary", led], ["export-md", led]):
        p = run("ledger.py", *args)
        assert p.returncode == 0, p.err
        assert "Тихон Шульга" in p.out
    p = run("ledger.py", "add", led, "--json", json.dumps(
        {"person": "Діомид", "claim": "брат Николая", "source": "поручитель", "level": "hypothesis"},
        ensure_ascii=False))
    assert p.returncode == 0, p.err
    assert "E003" in p.out
    # a non-gate change of an old «confirmed» row still works (with a warning)
    p = run("ledger.py", "update", led, "--id", "E001", "--tree", "так, LTEST-1")
    assert p.returncode == 0, p.err
    head = [c.value for c in openpyxl.load_workbook(led)["Докази"][1]]
    assert "Дата події" in head and "Дата перевірки" in head and "Модель читання" in head
    # «done» flags the old confirmed row: no models recorded
    p = run("ledger.py", "done", led)
    assert p.returncode == 1 and "E001" in p.out
