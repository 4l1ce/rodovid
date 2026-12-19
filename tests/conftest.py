"""Shared helpers for the rodovid-agent test suite.

All people in the fixtures are invented. Workbooks are generated in code
with the plugin's own index_writer.py; no xlsx files are kept in the repo.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIS = os.path.join(ROOT, "skills", "metric-index-search", "scripts")
SCAN = os.path.join(ROOT, "skills", "scan-transcribe", "scripts")
LEDGER = os.path.join(ROOT, "skills", "evidence-ledger", "scripts")
SOURCEMAP = os.path.join(ROOT, "skills", "source-map-ua", "scripts")

for _p in (MIS, SCAN, LEDGER, SOURCEMAP):
    if _p not in sys.path:
        sys.path.insert(0, _p)

SCRIPTS = {}
for _d in (MIS, SCAN, LEDGER, SOURCEMAP):
    if os.path.isdir(_d):
        for _f in os.listdir(_d):
            if _f.endswith(".py"):
                SCRIPTS[_f] = os.path.join(_d, _f)


def run(script: str, *args, cwd=None, stdin=None):
    """Run a plugin script as the model would: `python3 <path>/script.py …`."""
    env = dict(os.environ)
    env.pop("PYTHONIOENCODING", None)
    env.pop("PYTHONUTF8", None)
    proc = subprocess.run([sys.executable, SCRIPTS[script], *map(str, args)],
                          cwd=cwd, input=stdin.encode("utf-8") if stdin else None,
                          capture_output=True, env=env)
    proc.out = proc.stdout.decode("utf-8", errors="replace")
    proc.err = proc.stderr.decode("utf-8", errors="replace")
    return proc


# ------------------------------------------------------------------ data sets
def borzna_1890():
    """One-year workbook with several churches (data set 1)."""
    births = [
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (м)": 1, "Дата рождения": "1890-01-05",
         "Месяц": "Январь", "День рожд.": 5, "День крещ.": 6, "Имя": "Афанасий", "Пол": "М",
         "Звание отца": "козак", "Отец": "Яков Антониев Третьяк", "Мать": "Наталия Данилова",
         "Восприемники": "козак Иван Петров Бугай и девица Мария Иванова Шульга", "Файл": "001.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (ж)": 1, "Дата рождения": "1890-06-10",
         "Месяц": "Июнь", "День рожд.": 10, "День крещ.": 11, "Имя": "Анна", "Пол": "Ж",
         "Звание отца": "козак", "Отец": "Николай Прокофьев Шульга", "Мать": "Евдокия Петрова",
         "Восприемники": "Диомид Прокофьев Шульга", "Файл": "002.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (м)": 2, "Дата рождения": "1890-09-12",
         "Месяц": "Сентябрь", "День рожд.": 12, "День крещ.": 13, "Имя": "Петр", "Пол": "М",
         "Звание отца": "мещанин", "Отец": "Иван Яковлев Саенко", "Мать": "Мария Иванова",
         "Восприемники": "Яков Антониев Третьяк", "Файл": "003.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Воскресенская", "№ (м)": 1, "Дата рождения": "1890-02-02",
         "Месяц": "Февраль", "День рожд.": 2, "День крещ.": 3, "Имя": "Иван", "Пол": "М",
         "Звание отца": "крестьянин", "Отец": "Петр Иванов Бугай", "Мать": "Анна Корнилиева",
         "Восприемники": "Семен Петров Малый", "Файл": "004.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Воскресенская", "№ (м)": 2, "Дата рождения": "1890-12-20",
         "Месяц": "Декабрь", "День рожд.": 20, "День крещ.": 21, "Имя": "Савва", "Пол": "М",
         "Звание отца": "козак", "Отец": "Козак Яков Третьяк", "Мать": "Наталия Данилова",
         "Восприемники": "Иван Малина", "Файл": "005.png"},
    ]
    deaths = [
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (ж)": 1, "Дата смерти": "1890-07-01",
         "Месяц": "Июль", "День смерти": 1, "День погреб.": 3,
         "Умерший": "Козака Николая Прокофьева Шульги дочь Анна", "Пол": "Ж", "Возраст": "3 нед.",
         "Файл": "010.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (м)": 1, "Дата смерти": "1890-10-01",
         "Месяц": "Октябрь", "День смерти": 1, "День погреб.": 3,
         "Умерший": "Мещанина Ивана Яковлева Саенка сын Петр", "Пол": "М", "Возраст": "2 нед.",
         "Файл": "011.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№ (м)": 2, "Дата смерти": "1890-11-05",
         "Месяц": "Ноябрь", "День смерти": 5, "День погреб.": 7,
         "Умерший": "Козак Яков Антониев Третьяк", "Пол": "М", "Возраст": "45", "Файл": "012.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Воскресенская", "№ (ж)": 1, "Дата смерти": "1890-11-09",
         "Месяц": "Ноябрь", "День смерти": 9, "День погреб.": 11,
         "Умерший": "Крестьянина Петра Бугая жена Анна Корнилиева", "Пол": "Ж", "Возраст": "30",
         "Файл": "013.png"},
        {"Город/Село": "г. Борзна", "Церковь": "Воскресенская", "№ (м)": 1, "Дата смерти": "1890-03-15",
         "Месяц": "Март", "День смерти": 15, "День погреб.": 17,
         "Умерший": "Козака Луки Бугая сын Тимофей", "Пол": "М", "Возраст": "2",
         "Файл": "014.png"},
    ]
    marriages = [
        {"Город/Село": "г. Борзна", "Церковь": "Троицкая", "№": 1, "Дата": "1890-01-28", "Месяц": "Январь",
         "День": 28, "Звание жениха": "козак", "Жених": "Тихон Николаев Шульга", "Возраст жениха": 22,
         "Браком (жених)": "первым", "Звание невесты": "козачка", "Невеста": "Марфа Иванова Бугаева",
         "Возраст невесты": 19, "Браком (невеста)": "первым",
         "Поручители по женихе": "Диомид Прокофьев Шульга", "Поручители по невесте": "Петр Иванов Бугай",
         "Файл": "020.png"},
    ]
    return {"birth": births, "death": deaths, "marriage": marriages}


def online_index_multi_year():
    """Multi-year online-index workbook (data set 2): no month names, one
    record numbered 1 in each year."""
    births = []
    for y in (1888, 1889, 1890):
        births.append({"Город/Село": "с. Вибли", "Церковь": "Николаевская", "№ (м)": 1,
                       "Дата рождения": f"{y}-03-05", "Имя": "Иван", "Пол": "М",
                       "Отец": "Тихон Николаев Шульга", "Мать": "Анна Петрова",
                       "Файл": f"індекс: https://www.familysearch.org/ark:/61903/1:1:TEST-{y}"})
    return {"birth": births}


def same_named_churches():
    """Two churches called «Троицкая» in different places (data set 3)."""
    births = []
    for place in ("г. Борзна", "с. Оленовка"):
        for n, month in ((1, "Январь"), (2, "Февраль")):
            births.append({"Город/Село": place, "Церковь": "Троицкая", "№ (м)": n,
                           "Дата рождения": f"1891-0{n}-10", "Месяц": month, "Имя": "Петр",
                           "Пол": "М", "Отец": "Павел Иванов Дубина", "Мать": "Анна Петрова",
                           "Файл": f"{place[-3:]}-{n:03d}.png"})
    return {"birth": births}


def write_book(path, sheets: dict):
    import index_writer
    index_writer.init(str(path))
    for kind, rows in sheets.items():
        index_writer.add(str(path), kind, rows)
    return path


@pytest.fixture
def book1890(tmp_path):
    d = tmp_path / "book1890"
    d.mkdir()
    write_book(d / "Борзнянський повіт 1890 рік метрики.xlsx", borzna_1890())
    return d


@pytest.fixture
def multiyear(tmp_path):
    d = tmp_path / "multiyear"
    d.mkdir()
    write_book(d / "Вибли FamilySearch індекс Шульги.xlsx", online_index_multi_year())
    return d


@pytest.fixture
def twochurches(tmp_path):
    d = tmp_path / "twochurches"
    d.mkdir()
    write_book(d / "Борзнянський повіт 1891 рік метрики.xlsx", same_named_churches())
    return d


def dump_json(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    return path


def load(script: str):
    """Import a plugin script as a module under a unique name (some script
    names, e.g. coverage.py, clash with installed packages)."""
    import importlib.util
    name = "rodovid_" + script[:-3]
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, SCRIPTS[script])
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def make_compare(folder, name="cmp.json", first_model="alpha-model", second_model="beta-model",
                 decisive="Отец,Мать"):
    """A comparison file (compare_readings.py --out) next to a ledger in
    `folder`; with the default arguments it shows no disagreement."""
    from notes_fixtures import FIRST, SECOND
    a = folder / "first.md"
    b = folder / "second.md"
    a.write_text(FIRST.replace("alpha-model", first_model), encoding="utf-8")
    b.write_text(SECOND.replace("beta-model", second_model), encoding="utf-8")
    args = [a, b, "--out", folder / name] + (["--decisive", decisive] if decisive else [])
    p = run("compare_readings.py", *args)
    assert p.returncode == 0, p.err
    return name
