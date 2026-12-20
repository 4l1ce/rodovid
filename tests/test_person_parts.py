"""B6: estate and rank words never become the given name."""
import pytest

from rodovid_common import (canon_given, canon_patronymic, nominative_given, person_parts,
                            surname_key)

YAKOV = [
    "Яков Антониев Третьяк",
    "козак Яков Антониев Третьяк",
    "Козак Яков Антониев Третьяк",
    "козак города Борзны Яков Антониев Третьяк",
    "малороссийский козак Яков Антониев Третьяк",
    "Малороссийский Козак Яков Антониев Третьяк",
    "Отставной унтер-офицер Яков Антониев Третьяк",
    "запасный рядовой Яков Антониев(?) Третьяк",
    "Яків Антонієв Третяк",
    "Корнетский внук Яков Антониевич Третьяк",
    "Козак Иаков Антониев Третьяк",
    "Мещанин Яков Антониев Третьяк",
    "крестьянин-собственник Яков Антониев Третьяк",
]


def canon(parts):
    g, p, s = parts
    return canon_given(g), canon_patronymic(p) if p else "", surname_key(s)


@pytest.mark.parametrize("cell", YAKOV)
def test_same_triple_for_every_variant(cell):
    assert canon(person_parts(cell)) == ("иаков", "антоний", "третяк"), (cell, person_parts(cell))


@pytest.mark.parametrize("cell,expected", [
    ("Козак Яков Третьяк", ("иаков", "", "третяк")),
    ("козак Яков Третьяк", ("иаков", "", "третяк")),
    ("Иван Петров Козак", ("иоанн", "петр", "козак")),
    ("Наталия Данилова", ("наталия", "даниил", "")),
    ("девица Мария Иванова Шульга", ("мария", "иоанн", "шулга")),
    ("Вдова Мария Шульжиха", ("мария", "", "шулжиха")),
    ("Почетный гражданин Петр Павлов Дубина", ("петр", "павел", "дубина")),
])
def test_other_cells(cell, expected):
    assert canon(person_parts(cell)) == expected, (cell, person_parts(cell))


@pytest.mark.parametrize("word,name", [
    ("Якова", "иаков"), ("Николая", "николай"), ("Ильи", "илия"), ("Анны", "анна"),
    ("Марии", "мария"), ("Петру", "петр"), ("Михаилом", "михаил"), ("Павла", "павел"),
    ("Іванові", "иоанн"), ("Василия", "василий"), ("Феодора", "феодор"),
])
def test_nominative_given(word, name):
    assert nominative_given(word) == name


@pytest.mark.parametrize("word", ["Петров", "Иванова", "Ивановна", "Третьяка", "Бугая"])
def test_patronymics_and_surnames_are_not_given_names(word):
    from rodovid_common import given_form
    assert given_form(word) is None
