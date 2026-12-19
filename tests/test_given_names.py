"""B9: given_names.json is consistent; norm() folds Latin look-alikes."""
import json
import os
import re
from collections import defaultdict

from conftest import MIS
from rodovid_common import canon_given, norm

with open(os.path.join(MIS, "given_names.json"), encoding="utf-8") as fh:
    GROUPS = json.load(fh)


def test_no_latin_letters():
    bad = [v for g in GROUPS for v in g if re.search(r"[A-Za-z]", v)]
    assert not bad, bad


def test_no_repeats_inside_a_group():
    bad = [g[0] for g in GROUPS if len(g) != len(set(g))]
    assert not bad, bad


def test_no_form_in_two_groups():
    where = defaultdict(set)
    for i, g in enumerate(GROUPS):
        for v in g:
            where[norm(v)].add(i)
    bad = {k: [GROUPS[i][0] for i in v] for k, v in where.items() if len(v) > 1}
    assert not bad, bad


def test_ohrim_is_efrem_not_evfimiy():
    assert canon_given("Охрім") == canon_given("Ефрем")
    assert canon_given("Охрім") != canon_given("Юхим")


def test_onisim_is_not_onufriy():
    assert canon_given("Онисим") != canon_given("Онуфрий")


def test_norm_folds_latin_lookalikes():
    assert norm("Семeн") == norm("Семен")          # Latin e
    assert norm("Mapия") == norm("Мария")           # Latin M, a, p
    assert norm("Пeтpo") == norm("Петро")           # Latin e, p, o
    assert canon_given("Ceмeн") == canon_given("Семен")
    assert norm("index") == "index"                 # Latin-only words stay Latin
