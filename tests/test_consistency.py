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


def front_matter(path):
    text = read(path)
    assert text.startswith("---\n"), path
    return text.split("---\n", 2)[1]


def test_versions_agree():
    import json
    import re
    with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
        version = json.load(fh)["version"]
    for path in SKILLS:
        m = re.search(r'^\s+version:\s*"?([^"\n]+)"?\s*$', front_matter(path), re.M)
        assert m and m.group(1) == version, (path, m and m.group(1), version)
    headings = re.findall(r"^## (.+)$", read(os.path.join(ROOT, "CHANGELOG.md")), re.M)
    top = headings[0]
    if top.startswith("Не випущено"):
        top = headings[1]          # unreleased changes sit above the current version
    assert top.split()[0] == version, (top, version)


def test_skill_limits():
    import re
    for path in SKILLS:
        fm = front_matter(path)
        m = re.search(r'^description:\s*"(.*)"\s*$', fm, re.M)
        assert m, path
        desc = m.group(1).encode().decode("unicode_escape").encode("latin-1").decode("utf-8")
        assert len(desc) <= 1536, (path, len(desc))
        assert read(path).count("\n") <= 500, path


def _script_help(path, sub=None):
    args = [sys.executable, path] + ([sub] if sub else []) + ["--help"]
    p = subprocess.run(args, capture_output=True)
    assert p.returncode == 0, (path, sub, p.stderr.decode("utf-8", "replace"))
    return p.stdout.decode("utf-8", "replace")


def test_every_command_named_in_skills_exists():
    import re
    from conftest import SCRIPTS
    mentions = {}
    for path in SKILLS + [os.path.join(ROOT, "README.md")]:
        fenced = False
        code = []
        for line in read(path).splitlines():
            if line.strip().startswith("```"):
                fenced = not fenced
                continue
            code += [line] if fenced else re.findall(r"`([^`]+)`", line)
        for line in code:
            for m in re.finditer(r"([a-z_]+\.py)\b\"?((?:\s+[^\s|]+)*)", line):
                script, rest = m.group(1), m.group(2)
                if script == "rodovid_common.py" or script.startswith("sync_"):
                    continue
                mentions.setdefault(script, []).append((os.path.relpath(path, ROOT), rest))
    for script, uses in mentions.items():
        assert script in SCRIPTS, (script, uses[0][0])
        main_help = _script_help(SCRIPTS[script])
        subs = re.search(r"usage: [^{]*?\{([a-z,-]+)\}\s+\.\.\.", main_help)
        subcommands = subs.group(1).split(",") if subs else []
        helps = {s: _script_help(SCRIPTS[script], s) for s in subcommands}
        all_help = main_help + "".join(helps.values())
        for where, rest in uses:
            words = rest.split()
            if subcommands and words and re.fullmatch(r"[a-z][a-z-]*(\|[a-z][a-z-]*)*", words[0]):
                for w in words[0].split("|"):
                    assert w in subcommands, (where, script, w)
            for opt in re.findall(r"(?<![\w-])(--[a-z][a-z-]+)", rest):
                assert opt in all_help, (where, script, opt)


def test_scripts_stay_offline():
    import re
    from conftest import SCRIPTS
    bad = re.compile(r"^\s*(import|from)\s+(socket|urllib|requests|subprocess|http|ftplib)\b", re.M)
    for name, path in SCRIPTS.items():
        assert not bad.search(read(path)), name


def test_no_bin_directory():
    assert not os.path.exists(os.path.join(ROOT, "bin"))
