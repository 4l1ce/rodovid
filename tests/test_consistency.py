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


def test_model_names_only_in_model_choice():
    import re
    names = re.compile(r"\b(Fable|Opus|Sonnet|Haiku)\b", re.I)
    files = SKILLS + glob.glob(os.path.join(ROOT, "agents", "*.md")) + \
        glob.glob(os.path.join(ROOT, "skills", "*", "references", "*.md")) + \
        [os.path.join(ROOT, "tools", "common-rules.md")]
    bad = [os.path.relpath(f, ROOT) for f in files
           if not f.endswith("model-choice.md") and names.search(read(f))]
    assert not bad, bad


def test_no_advice_to_run_readers_in_parallel_in_one_browser():
    bad_phrases = ["Run several in parallel", "паралельно з іншими читачами",
                   "Split long ranges across several reader agents", "split this into two scan-reader"]
    files = SKILLS + glob.glob(os.path.join(ROOT, "agents", "*.md")) + \
        glob.glob(os.path.join(ROOT, "skills", "*", "references", "*.md")) + [os.path.join(ROOT, "README.md")]
    hits = [(os.path.relpath(f, ROOT), ph) for f in files for ph in bad_phrases if ph in read(f)]
    assert not hits, hits


def test_no_whole_disk_search():
    for path in SKILLS + glob.glob(os.path.join(ROOT, "agents", "*.md")):
        assert "find / " not in read(path), path


def test_pattern_count_in_readme():
    import re
    patterns = read(os.path.join(ROOT, "skills", "rodovid-case", "references", "reasoning-patterns.md"))
    n = len(re.findall(r"^\d+\. \*\*", patterns, re.M))
    m = re.search(r"Містить (\d+) перевірених шаблонів", read(os.path.join(ROOT, "README.md")))
    assert m and int(m.group(1)) == n, (m and m.group(1), n)
