"""T9: one agent notes format; scripts read it directly."""
import openpyxl

from conftest import run
from notes_fixtures import FIRST, FORK_STYLE, write
import agent_notes


def test_parse_header_tables_and_left(tmp_path):
    n = agent_notes.read_notes(write(tmp_path / "n.md", FIRST))
    assert n.model == "alpha-model" and n.kind == "first"
    assert n.declared_range() == (290, 296)
    assert [i["status"] for i in n.images] == ["read", "read", "partly", "read"]
    assert len(n.fields) == 12 and n.fields[5]["obstacle"] == "чорнило вицвіло"
    assert agent_notes.expand_ranges(n.left) == [294, 295, 296]


def test_table_without_sections_is_read(tmp_path):
    n = agent_notes.read_notes(write(tmp_path / "n.md", FORK_STYLE))
    assert [(i["number"], i["status"]) for i in n.images] == [(121, "read"), (122, "partly")]


def test_unknown_status_is_an_error(tmp_path):
    import pytest
    with pytest.raises(agent_notes.NotesError):
        agent_notes.read_notes(write(tmp_path / "n.md", FIRST.replace("| 291 | прочитано", "| 291 | ок")))


def test_index_writer_from_agent_file(tmp_path):
    notes = write(tmp_path / "n.md", FIRST)
    book = tmp_path / "Борзнянський повіт 1890 рік метрики.xlsx"
    p = run("index_writer.py", "add", book, "--sheet", "birth", "--from-agent-file", notes)
    assert p.returncode == 0, p.err
    ws = openpyxl.load_workbook(book)["Рождения"]
    head = [c.value for c in ws[1]]
    rows = [dict(zip(head, r)) for r in ws.iter_rows(min_row=2, values_only=True)]
    assert rows[0]["Отец"] == "Иаков Антониев Шульга"       # modern spelling in the index
    assert rows[0]["Имя"] == "Афанасій"                     # no pre-reform marks: left as written
    assert rows[0]["Файл"] == "зн. 293"
    assert rows[1]["Файл"].endswith("3:1:TEST-293")
    # the same file again is refused as duplicates
    p = run("index_writer.py", "add", book, "--sheet", "birth", "--from-agent-file", notes)
    assert p.returncode != 0


def test_modern_spelling_keeps_ukrainian():
    assert agent_notes.modern_spelling("Матвѣева") == "Матвеева"
    assert agent_notes.modern_spelling("Іоаннъ") == "Иоанн"
    assert agent_notes.modern_spelling("Марія Іванівна") == "Марія Іванівна"
