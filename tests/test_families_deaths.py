"""B5: families.py shows every death with the surname exactly once."""
import pytest

from conftest import borzna_1890, run


def section(out, title):
    return out.split(title, 1)[1].split("\n## ", 1)[0]


@pytest.mark.parametrize("surname", ["Третьяк", "Бугай", "Шульга", "Саенко"])
def test_every_death_once(book1890, surname):
    p = run("families.py", book1890, "--surname", surname)
    assert p.returncode == 0, p.err
    from rodovid_common import match_surname
    cells = [d["Умерший"] for d in borzna_1890()["death"]
             if match_surname(d["Умерший"], surname, "exact")]
    assert cells
    for c in cells:
        assert p.out.count(c) == 1, (c, p.out)


def test_father_own_death_attached(book1890):
    p = run("families.py", book1890, "--surname", "Третьяк")
    sect = section(p.out, "## Яков Антониев Третьяк")
    assert "Смерть батька" in sect and "Козак Яков Антониев Третьяк" in sect, p.out


def test_wife_death_attached(book1890):
    p = run("families.py", book1890, "--surname", "Бугай")
    sect = section(p.out, "## Петр Иванов Бугай")
    assert "Смерть дружини" in sect and "Петра Бугая жена Анна Корнилиева" in sect, p.out


def test_death_without_family_is_listed(book1890):
    p = run("families.py", book1890, "--surname", "Бугай")
    sect = section(p.out, "## Інші смерті з цим прізвищем")
    assert "Козака Луки Бугая сын Тимофей" in sect, p.out


def test_father_without_patronymic_joins_the_only_family(book1890):
    p = run("families.py", book1890, "--surname", "Третьяк")
    sect = section(p.out, "## Яков Антониев Третьяк")
    assert "Савва" in sect and "Афанасий" in sect, p.out
    assert "## Яков Третьяк" not in p.out


def test_age_unit_not_doubled(book1890):
    p = run("families.py", book1890, "--surname", "Шульга")
    assert "3 нед. р." not in p.out and "3 нед." in p.out, p.out
    p = run("families.py", book1890, "--surname", "Третьяк")
    assert "45 р." in p.out, p.out
