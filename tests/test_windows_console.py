"""Every script starts and prints Cyrillic help on a cp1252 console (Windows)."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

SKILLS = Path(__file__).parents[1] / "skills"
SCRIPTS = sorted(p for p in SKILLS.glob("*/scripts/*.py") if p.name != "rodovid_common.py")


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_help_on_cp1252_console(script):
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    r = subprocess.run([sys.executable, str(script), "--help"],
                       capture_output=True, env=env)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    r.stdout.decode("utf-8")
