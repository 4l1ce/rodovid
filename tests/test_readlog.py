"""N2: readlog.py — reading log from agent notes files, and run size."""
import json

from conftest import run
from notes_fixtures import FIRST, SECOND, write


def test_summary(tmp_path):
    a, b = write(tmp_path / "a.md", FIRST), write(tmp_path / "b.md", SECOND)
    p = run("readlog.py", "summary", a, b, "--format", "json")
    assert p.returncode == 0, p.err
    res = json.loads(p.out)
    fa = res["files"][0]
    assert fa["read"] == [290, 291, 293] and fa["partly"] == [292] and fa["left"] == [294, 295, 296]
    src = res["sources"][0]
    assert src["line_first"] == "Перше читання: alpha-model (зн. 290–293)"
    assert src["line_second"] == "Друге читання: beta-model (зн. 293)"
    assert src["left"] == [294, 295, 296] and src["partly"] == [292]
    p = run("readlog.py", "summary", a, b)
    assert "Лишилося прочитати: 294–296" in p.out and "Частково читається" in p.out


def test_same_model_is_flagged(tmp_path):
    a = write(tmp_path / "a.md", FIRST)
    b = write(tmp_path / "b.md", SECOND.replace("beta-model", "alpha-model"))
    p = run("readlog.py", "summary", a, b)
    assert "не незалежне" in p.out


def test_plan_over_30(tmp_path):
    res = json.loads(run("readlog.py", "plan", "--from", "121", "--to", "320", "--format", "json").out)
    assert res["images"] == 200 and res["blocks"] == 10 and res["over_limit"]
    assert res["ranges"][0] == "121–140" and res["ranges"][-1] == "301–320"
    p = run("readlog.py", "plan", "--from", "121", "--to", "320")
    assert "Понад 30" in p.out
    res = json.loads(run("readlog.py", "plan", "--from", "121", "--to", "320", "--kind", "headings",
                         "--format", "json").out)
    assert res["blocks"] == 4


def test_plan_small_run(tmp_path):
    res = json.loads(run("readlog.py", "plan", "--from", "5", "--to", "30", "--format", "json").out)
    assert res["images"] == 26 and not res["over_limit"] and res["blocks"] == 2


def test_missing_file_is_a_clear_error(tmp_path):
    p = run("readlog.py", "summary", tmp_path / "немає.md")
    assert p.returncode == 2 and "Traceback" not in p.err
