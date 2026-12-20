"""B15: scripts start without SIGPIPE (Windows) and print UTF-8 whatever
the console encoding."""
import importlib.util
import json
import os
import signal
import subprocess
import sys

import pytest

from conftest import SCRIPTS, borzna_1890

ALL = ["search_index.py", "families.py", "coverage.py", "check_transcription.py", "households.py",
       "ledger.py", "index_writer.py", "compare_readings.py", "readlog.py", "sourcemap.py"]


@pytest.mark.parametrize("script", ALL)
def test_import_without_sigpipe(monkeypatch, script):
    if hasattr(signal, "SIGPIPE"):
        monkeypatch.delattr(signal, "SIGPIPE")
    spec = importlib.util.spec_from_file_location("nosigpipe_" + script[:-3], SCRIPTS[script])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)       # must not raise AttributeError


def run_cp1252(script, *args):
    env = dict(os.environ, PYTHONIOENCODING="cp1252")
    env.pop("PYTHONUTF8", None)
    p = subprocess.run([sys.executable, SCRIPTS[script], *map(str, args)], capture_output=True, env=env)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8", errors="replace")


def test_utf8_output_on_a_cp1252_console(tmp_path):
    f = tmp_path / "led.xlsx"
    rc, out, err = run_cp1252("ledger.py", "add", f, "--json", json.dumps(
        {"person": "Тихон Шульга", "claim": "син Николая", "source": "книга", "level": "probable",
         "read_by": "scan-reader", "image": "зн. 1"}, ensure_ascii=False))
    assert rc == 0, err
    rc, out, err = run_cp1252("ledger.py", "summary", f)
    assert rc == 0, err
    assert "Тихон Шульга" in out


def test_utf8_search_output_on_a_cp1252_console(tmp_path):
    from conftest import write_book
    write_book(tmp_path / "Борзнянський повіт 1890 рік метрики.xlsx", borzna_1890())
    rc, out, err = run_cp1252("search_index.py", tmp_path, "--surname", "Шульга")
    assert rc == 0, err
    assert "Шульга" in out and "збігів" in out
