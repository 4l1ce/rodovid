import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/scan-transcribe/scripts"))
import index_writer  # noqa: E402

ARK = "https://www.familysearch.org/ark:/61903/"


@pytest.mark.parametrize("given, saved", [
    ("3:1:S3HY-6X", f"{ARK}3:1:S3HY-6X"),
    ("індекс: 1:1:ABCD-123", f"індекс: {ARK}1:1:ABCD-123"),
    (f"{ARK}3:1:S3HY-6X?i=4", f"{ARK}3:1:S3HY-6X?i=4"),
    (f"індекс: {ARK}1:1:ABCD-123", f"індекс: {ARK}1:1:ABCD-123"),
    ("020.png", "020.png"),
    ("зн. 293", "зн. 293"),
])
def test_short_links_are_saved_full(tmp_path, given, saved):
    path = str(tmp_path / "index.xlsx")
    index_writer.add(path, "birth", [{"Имя": "Иван", "Файл": given}])
    ws = load_workbook(path)["Рождения"]
    columns = [c.value for c in ws[1]]
    assert ws[2][columns.index("Файл")].value == saved
