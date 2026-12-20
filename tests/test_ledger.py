import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/evidence-ledger/scripts"))
import ledger  # noqa: E402

MARK = "друге читання: Opus, не незалежне"


@pytest.fixture
def book(tmp_path):
    path = str(tmp_path / "ledger.xlsx")
    ledger.add(path, [{"person": "Третяк Яков", "claim": "народився 1880", "source": "ф. 1",
                       "image": "зобр. 5", "read_by": "scan-reader", "checked_by": MARK,
                       "level": "probable"}])
    return path


def level(path):
    return ledger._rows(path)[0]["level"]


@pytest.mark.parametrize("mark", [None, MARK, "second reading: Opus, not independent"])
def test_same_model_reading_cannot_confirm(book, mark):
    with pytest.raises(ledger.GateError, match="незалежн"):
        ledger.set_level(book, "E001", "confirmed", mark)
    assert level(book) == "ймовірно"


def test_person_reading_replaces_the_mark(book):
    ledger.set_level(book, "E001", "confirmed", "evidence-verifier (Opus); людина")
    assert level(book) == "підтверджено"


ARK = "https://www.familysearch.org/ark:/61903/"


def test_short_scan_link_is_saved_full_and_counts_as_scan(tmp_path):
    path = str(tmp_path / "ledger.xlsx")
    ledger.add(path, [{"claim": "хрещений 1880", "link": "3:1:S3HY-6X", "read_by": "scan-reader",
                       "checked_by": "evidence-verifier", "level": "confirmed"}])
    row = ledger._rows(path)[0]
    assert (row["link"], row["level"]) == (f"{ARK}3:1:S3HY-6X", "підтверджено")


def test_short_index_link_is_not_a_scan(tmp_path):
    with pytest.raises(ledger.GateError, match="індекс 1:1:"):
        ledger.add(str(tmp_path / "ledger.xlsx"),
                   [{"claim": "хрещений 1880", "link": "1:1:ABCD-123", "read_by": "scan-reader",
                     "checked_by": "evidence-verifier", "level": "confirmed"}])


def test_summary_lists_rows_waiting_for_the_person(book, capsys):
    ledger.summary(book)
    out = capsys.readouterr().out
    assert "Чекають звірки людиною" in out
    assert "E001 Третяк Яков" in out
    assert "Чекають верифікатора" not in out
