"""Consistency of the plugin's text and metadata."""
import glob
import os
import subprocess
import sys

from conftest import ROOT

SKILLS = sorted(glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md")))


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_common_rules_identical_in_all_skills():
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import sync_common
    src = sync_common.source_block()
    assert len(SKILLS) == 7
    for path in SKILLS:
        assert sync_common.copy_in(read(path)) == src, path
    p = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sync_common.py"), "--check"],
                       capture_output=True)
    assert p.returncode == 0, p.stderr.decode("utf-8", "replace")
