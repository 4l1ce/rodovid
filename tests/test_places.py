"""B2: same-named churches of different places must not merge."""
from conftest import run


def test_coverage_two_rows_for_same_named_churches(twochurches):
    p = run("coverage.py", twochurches)
    assert p.returncode == 0, p.err
    rows = [l for l in p.out.splitlines() if l.startswith("| 1891")]
    assert len(rows) == 2, p.out
    assert any("г. Борзна — Троицкая" in r for r in rows)
    assert any("с. Оленовка — Троицкая" in r for r in rows)


def test_check_transcription_no_false_duplicates(twochurches):
    p = run("check_transcription.py", twochurches)
    assert p.returncode == 0, p.err
    assert "повтор номерів" not in p.out, p.out


def test_search_shows_place_and_church(twochurches):
    p = run("search_index.py", twochurches, "--surname", "Дубина")
    assert p.returncode == 0, p.err
    assert "с. Оленовка — Троицкая" in p.out
    assert "г. Борзна — Троицкая" in p.out


def test_church_filter_matches_place(twochurches):
    p = run("search_index.py", twochurches, "--surname", "Дубина", "--church", "Оленов")
    assert p.returncode == 0, p.err
    assert "с. Оленовка — Троицкая" in p.out
    assert "г. Борзна — Троицкая" not in p.out
