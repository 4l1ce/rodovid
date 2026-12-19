"""N5: sourcemap.py — the source map as data with a gate on «онлайн немає → запит»."""
import datetime as dt
import json

from conftest import run

TODAY = dt.date.today()


def d(days_ago):
    return (TODAY - dt.timedelta(days=days_ago)).isoformat()


def rows():
    return [
        {"record": "Метрики Троицкой церкви", "years": "1880–1890", "archive": "ТЕСТ-архів", "ref": "1-1-1",
         "online": "DGS 000000001", "our_place": "так", "status": "прочитано"},
        {"record": "Ревізька казка", "years": "1858", "archive": "ТЕСТ-архів", "ref": "2-2-2",
         "status": "онлайн немає → запит", "fs_checked": d(3), "duck_checked": d(3), "archive_checked": d(2)},
        {"джерело": "Сповідні розписи", "роки": "1800–1810", "архів": "ТЕСТ-архів", "шифр": "3-3-3",
         "статус": "не відкривали"},
    ]


def add(f, data, *extra):
    return run("sourcemap.py", "add", f, "--json", json.dumps(data, ensure_ascii=False), *extra)


def test_add_and_export(tmp_path):
    f = tmp_path / "map.xlsx"
    p = add(f, rows())
    assert p.returncode == 0, p.err
    p = run("sourcemap.py", "export-md", f)
    assert p.returncode == 0 and "| Ревізька казка | 1858 | ТЕСТ-архів 2-2-2 |" in p.out, p.out


def test_request_needs_three_checks(tmp_path):
    f = tmp_path / "map.xlsx"
    bad = dict(rows()[1], ref="9-9-9")
    del bad["duck_checked"]
    p = add(f, bad)
    assert p.returncode != 0 and "Duck Inspector" in p.err
    p = add(f, dict(rows()[1], ref="9-9-9", status="онлайн немає -> запит"))
    assert p.returncode == 0, p.err


def test_future_date_and_bad_status_refused(tmp_path):
    f = tmp_path / "map.xlsx"
    p = add(f, dict(rows()[1], fs_checked=(TODAY + dt.timedelta(days=5)).isoformat()))
    assert p.returncode != 0
    p = add(f, dict(rows()[0], status="майже прочитано"))
    assert p.returncode != 0 and "не з переліку" in p.err
    p = add(f, dict(rows()[0], status="частково (зн. 12–40)"))
    assert p.returncode == 0, p.err


def test_unknown_key_and_duplicate(tmp_path):
    f = tmp_path / "map.xlsx"
    assert add(f, dict(rows()[0], stattus="прочитано")).returncode != 0
    assert add(f, rows()).returncode == 0
    p = add(f, rows()[:1])
    assert p.returncode != 0 and "вже є" in p.err


def test_update_goes_through_the_gate(tmp_path):
    f = tmp_path / "map.xlsx"
    add(f, rows())
    p = run("sourcemap.py", "update", f, "--ref", "3-3-3", "--status", "онлайн немає → запит")
    assert p.returncode != 0
    p = run("sourcemap.py", "update", f, "--ref", "3-3-3", "--status", "онлайн немає → запит",
            "--fs-checked", d(1), "--duck-checked", d(1), "--archive-checked", d(1))
    assert p.returncode == 0, p.err


def test_summary_shows_old_checks(tmp_path):
    f = tmp_path / "map.xlsx"
    add(f, rows() + [{"record": "Ревізія 1850", "archive": "ТЕСТ-архів", "ref": "4-4-4",
                      "status": "онлайн немає → запит", "fs_checked": d(90), "duck_checked": d(3),
                      "archive_checked": d(3)}])
    p = run("sourcemap.py", "summary", f, "--older-than", "30")
    assert p.returncode == 0, p.err
    assert "4-4-4" in p.out and "каталог FamilySearch" in p.out and "Ще не відкривали" in p.out
    assert "2-2-2" not in p.out.split("старші за", 1)[1].split("Ще не", 1)[0]


def test_archive_request_lists_cases_and_flags_old_checks(tmp_path):
    f = tmp_path / "map.xlsx"
    add(f, rows())
    p = run("sourcemap.py", "archive-request", f)
    assert p.returncode == 0 and "2-2-2" in p.out and "1-1-1" not in p.out, p.out
    p = run("sourcemap.py", "archive-request", f, "--older-than", "1")
    assert p.returncode == 1 and "повторіть" in p.out
