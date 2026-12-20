"""Shared helpers for metric-book index scripts (rodovid-agent).

Index workbooks follow one schema: one workbook per year, sheets
«Рождения», «Браки», «Смерти» (see scan-transcribe/references/schema.md).
Older or third-party workbooks may differ slightly; headers are matched
by name, not by column position.
"""
from __future__ import annotations

import difflib
import glob
import json
import os
import re
import signal
import sys
from dataclasses import dataclass, field


def setup_console():
    """UTF-8 output on any console (Windows cp1252/cp866 included) and quiet
    exit on a closed pipe where the platform has SIGPIPE (not on Windows)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)


setup_console()


def fail(message: str, code: int = 2):
    """A user error: one line in Ukrainian, no traceback, exit code 2."""
    print(" ".join(str(message).split()), file=sys.stderr)
    raise SystemExit(code)


try:
    import openpyxl
    from openpyxl.utils.exceptions import InvalidFileException
except ImportError:
    fail("Потрібен пакет openpyxl: встановіть його командою «pip install openpyxl» "
         "(або «python3 -m pip install openpyxl») і запустіть скрипт ще раз.")

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- normalising
_TRANS = str.maketrans({
    "ё": "е", "є": "е", "э": "е", "ѣ": "е",
    "і": "и", "ї": "и", "ы": "и", "ѵ": "и",
    "ґ": "г", "ѳ": "ф", "ѡ": "о",
    "ъ": "", "ь": "", "'": "", "’": "", "ʼ": "", "`": "",
})

# Latin letters that look like Cyrillic ones and slip into transcriptions
# («Семeн» with a Latin «e»); folded only inside words that also contain
# Cyrillic letters, so Latin words (file names, links) are left alone
_LATIN_UPPER = str.maketrans("ABCEHKMOPTXYI", "АВСЕНКМОРТХУІ")
_LATIN_LOWER = str.maketrans("aceopxyik", "асеорхуік")
_CYR_RE = re.compile(r"[А-Яа-яЁёІіЇїЄєҐґѢѣѲѳѴѵ]")
_WORD_RE = re.compile(r"[^\W\d_]+(?:['’ʼ-][^\W\d_]+)*")


def _fold_latin(match):
    w = match.group(0)
    if _CYR_RE.search(w) and re.search(r"[A-Za-z]", w):
        return w.translate(_LATIN_UPPER).translate(_LATIN_LOWER)
    return w


def norm(text: str) -> str:
    """Lower-case, fold Ukrainian/Russian/pre-reform letters and Latin
    look-alikes, drop signs."""
    text = str(text)
    if re.search(r"[A-Za-z]", text):
        text = _WORD_RE.sub(_fold_latin, text)
    return text.lower().translate(_TRANS)

TOKEN_RE = re.compile(r"[A-Za-zА-Яа-яЁёІіЇїЄєҐґѢѣѲѳѴѵ'’ʼ-]+")

def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(str(text))

# ---------------------------------------------------------------- surnames
# Surnames in the books appear in every case and as wives' and widows' forms:
# Шульга / Шульги / Шульге, Саенко / Саенка / Саенку, Бугай / Бугая / Бугаю,
# Третьяк / Третьякова / Третьячиха, Мисюра / Мисюрина, Лысый / Лысая.
# Instead of cutting one ending, every word gets the set of nominative forms
# it can be a case form of (by declension type); two words are the same
# surname when these sets meet. Derivational suffixes (-енко, -ин, -ов added
# to another surname) are never undone here, so Малый ≠ Малина and
# Дубина ≠ Дубов in exact mode; prefix and fuzzy modes find those as leads.

# consonant alternations before -иха and in Ukrainian dative/locative:
# Третьячиха ← Третьяк, Шульжиха ← Шульга, Шульзі ← Шульга
_ALT_BACK = {"ч": "к", "ж": "г", "ш": "х", "з": "г", "ц": "к", "с": "х"}

# (ending of the word, endings of the nominative forms it may come from,
#  apply alternation); "" = the bare stem (consonant type)
_SURNAME_RULES = [
    # noun type -а/-я: Шульга, Мисюра
    ("и", ("а", "я"), True), ("е", ("а", "я", "", "о"), False), ("у", ("а", "", "о"), False),
    ("ю", ("я", "", "й"), False), ("ой", ("а", "я"), False), ("ою", ("а", "я"), False),
    ("ей", ("я", "а"), False), ("ею", ("я", "а"), False),
    # consonant, -й, -ь and -о types: Третьяк, Бугай, Коваль, Саенко
    ("а", ("", "о", "ий"), False), ("я", ("", "й"), False), ("ом", ("", "о"), False),
    ("ем", ("", "й"), False), ("ови", ("", "о"), False), ("еви", ("", "й"), False),
    # wives / genitive of -ов, -ев, -ин: Третьякова, Ковалева, Мисюрина, Малина
    ("ова", ("", "ов", "о"), False), ("ева", ("", "й", "ев"), False),
    ("овой", ("", "ов", "о"), False), ("овою", ("", "ов"), False), ("ову", ("ов", ""), False),
    ("овим", ("ов",), False), ("евой", ("", "й", "ев"), False), ("еву", ("ев", "й"), False),
    ("евим", ("ев",), False),
    ("ина", ("ин", "а", "я"), False), ("иной", ("ин", "а", "я"), False),
    ("иною", ("ин", "а"), False), ("ину", ("ин", "а"), False), ("иним", ("ин",), False),
    # widows: Морозиха, Бугаиха, Шульжиха, Третьячиха
    ("иха", ("", "й", "а", "о"), True), ("ихи", ("", "й", "а", "о"), True),
    ("ихе", ("", "й", "а", "о"), True), ("иху", ("", "й", "а", "о"), True),
    ("ихой", ("", "й", "а", "о"), True),
    # adjective type: Лысый / Лысой / Лысая / Лысого / Лысому
    ("ий", ("ий", "ой"), False), ("ой", ("ий", "ой"), False), ("ая", ("ий", "ой"), False),
    ("яя", ("ий",), False), ("ого", ("ий", "ой"), False), ("его", ("ий",), False),
    ("ому", ("ий", "ой"), False), ("ему", ("ий",), False), ("им", ("ий", "ой"), False),
    ("ую", ("ий", "ой"), False),
]


def surname_lemmas(word: str) -> set:
    """All nominative forms (normalised) that `word` can be a case form of,
    including the word itself: 'Шульги' -> {'шулги', 'шулга', 'шулгя'}."""
    w = norm(word).strip("-")
    out = {w}
    for ending, bases, alt in _SURNAME_RULES:
        if not w.endswith(ending) or len(w) - len(ending) < 2:
            continue
        stem = w[: len(w) - len(ending)]
        stems = [stem]
        if alt and stem[-1] in _ALT_BACK:
            stems.append(stem[:-1] + _ALT_BACK[stem[-1]])
        for st in stems:
            for b in bases:
                out.add(st + b)
    return out


def same_surname(a: str, b: str) -> bool:
    """True when two written forms can be the same surname (exact mode)."""
    if not a or not b:
        return False
    return bool(surname_lemmas(a) & surname_lemmas(b))


def surname_key(tok: str) -> str:
    """Grouping key for a surname written in the nominative (father's cell)."""
    return norm(tok).strip("-")


def surname_core(tok: str) -> str:
    """Stem used by prefix mode: the nominative without its final vowel or -й
    ('Бугай' -> 'буга', 'Шульга' -> 'шулг', 'Третьяк' -> 'третяк')."""
    t = norm(tok).strip("-")
    for end in ("ий", "ой", "а", "я", "о", "й"):
        if t.endswith(end) and len(t) - len(end) >= 3:
            return t[: -len(end)]
    return t


# ---------------------------------------------------------------- months
_MONTH_FORMS = [
    # Russian nominative and genitive (pre-reform letters are folded by norm),
    # Ukrainian nominative and genitive, old «генварь»
    ("январь", "января", "генварь", "генваря", "січень", "січня"),
    ("февраль", "февраля", "лютий", "лютого"),
    ("март", "марта", "березень", "березня"),
    ("апрель", "апреля", "квітень", "квітня"),
    ("май", "мая", "майя", "травень", "травня"),
    ("июнь", "июня", "червень", "червня"),
    ("июль", "июля", "липень", "липня"),
    ("август", "августа", "серпень", "серпня"),
    ("сентябрь", "сентября", "вересень", "вересня"),
    ("октябрь", "октября", "жовтень", "жовтня"),
    ("ноябрь", "ноября", "листопад", "листопада"),
    ("декабрь", "декабря", "грудень", "грудня"),
]
_MONTH_ABBR = [("янв", "генв", "січ"), ("фев", "лют"), ("мар", "бер"), ("апр", "квіт"),
               ("мая", "трав"), ("июн", "черв"), ("июл", "лип"), ("авг", "серп"),
               ("сен", "сент", "вер"), ("окт", "жовт"), ("ноя", "нояб", "лис", "листоп"),
               ("дек", "груд")]


_MONTH_LOOKUP = {}
_MONTH_ABBR_LOOKUP = {}


def _build_month_lookup():
    for i, forms in enumerate(_MONTH_FORMS, start=1):
        for f in forms:
            _MONTH_LOOKUP[norm(f)] = i
    for i, forms in enumerate(_MONTH_ABBR, start=1):
        for f in forms:
            _MONTH_ABBR_LOOKUP[norm(f)] = i


_build_month_lookup()


def month_number(value):
    """Month as 1–12 from a month cell: «Январь», «января», «Генварь»,
    «січень», «січня», «Мартъ», «янв.», 3 or "3". None if not a month."""
    if value is None or value == "":
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value if 1 <= value <= 12 else None
    text = str(value).strip()
    if re.fullmatch(r"\d{1,2}(\.0)?", text):
        n = int(float(text))
        return n if 1 <= n <= 12 else None
    n = norm(text).strip(" .,")
    if n in _MONTH_LOOKUP:
        return _MONTH_LOOKUP[n]
    if str(value).strip().endswith(".") or len(n) <= 4:
        return _MONTH_ABBR_LOOKUP.get(n)
    return None


# ---------------------------------------------------------------- given names
def _load_name_groups() -> dict[str, str]:
    path = os.path.join(HERE, "given_names.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        groups = json.load(fh)
    canon = {}
    for group in groups:
        key = norm(group[0])
        for variant in group:
            canon[norm(variant)] = key
    return canon

NAME_CANON = _load_name_groups()
KNOWN_GIVEN = set(NAME_CANON.values())

def canon_given(name: str) -> str:
    n = norm(name)
    return NAME_CANON.get(n, n)

def _known(cands):
    for c in cands:
        if norm(c) in NAME_CANON:
            return NAME_CANON[norm(c)]
    return None

# patronymic endings, longest first; "a" = from a name in -а/-я
# (Ильич, Кузьминична, Никитин ← Илья, Кузьма, Никита)
_PATR_ENDINGS = [
    ("инична", "a"), ("овича", ""), ("евича", ""), ("ович", ""), ("евич", ""),
    ("овной", ""), ("евной", ""), ("овна", ""), ("евна", ""), ("ична", "a"),
    ("овой", ""), ("евой", ""), ("овою", ""), ("евою", ""), ("ову", ""), ("еву", ""),
    ("ова", ""), ("ева", ""), ("ого", ""), ("ому", ""), ("иной", "a"), ("ину", "a"),
    ("ина", "a"), ("ича", "a"), ("ов", ""), ("ев", ""), ("ин", "a"), ("ич", "a"),
]
_VOWELS = "аеиоуюяй"


def canon_patronymic(patr: str) -> str:
    """'Феодорова' / 'Федоров' / 'Федорович' -> canonical father's name 'феодор'.
    Handles the inserted «л» after a labial (Яковлев, Иевлев), a fleeting
    vowel (Павлов, Львов) and the short forms -ич / -инична / -ин
    (Ильич, Кузьминична, Никитин)."""
    n = norm(patr)
    root, kind = n, ""
    for ending, k in _PATR_ENDINGS:
        if n.endswith(ending) and len(n) - len(ending) >= 2:
            root, kind = n[: len(n) - len(ending)], k
            break
    roots = [root]
    epenthetic = len(root) >= 3 and root[-1] == "л" and root[-2] in "вбпмф"
    if epenthetic:
        roots.insert(0, root[:-1])
    fleeting = None
    if len(root) >= 2 and root[-1] in "лрвн" and root[-2] not in _VOWELS:
        fleeting = root[:-1] + "е" + root[-1]
        roots.append(fleeting)
    cands = []
    for r in roots:
        if kind == "a":
            cands += [r + "а", r + "я", r + "ия"]
        cands += [r, r + "ий", r + "ей", r + "ай", r + "й", r + "а", r + "о", r + "ия", r + "ь"]
    found = _known(cands)
    if found:
        return found
    # not in given_names.json: best guess at the nominative
    if kind == "a":
        return root + "а"
    if epenthetic:
        return root[:-1]
    if root[-1:] in "аеиоуюя":
        return root + "й"
    if fleeting and not any(c in _VOWELS for c in root):
        return fleeting
    return root


# case endings of given names -> endings of the nominative they may come from
_GIVEN_CASES = [
    ("ови", ("",)), ("еви", ("й",)), ("ом", ("",)), ("ем", ("й", "")), ("ою", ("а",)),
    ("ой", ("а",)), ("ею", ("я",)), ("ей", ("я",)),
    ("а", ("", "й")), ("я", ("й", "")), ("у", ("",)), ("ю", ("й", "я", "")),
    ("и", ("а", "я")), ("е", ("а", "я", "")),
]


def given_form(word: str):
    """Canonical given name if `word` is a known given name in any case
    (Якова, Николаю, Ильи, Павла, Іванові), else None. Patronymics and
    surnames (Петров, Иванова, Третьяка) are not taken for names."""
    n = norm(word).strip("-")
    if not n:
        return None
    if n in NAME_CANON:
        return NAME_CANON[n]
    for ending, bases in _GIVEN_CASES:
        if not n.endswith(ending) or len(n) - len(ending) < 2:
            continue
        stem = n[: len(n) - len(ending)]
        stems = [stem]
        # fleeting vowel: Павла -> Павел, Льва -> Лев
        if len(stem) >= 3 and stem[-1] in "лрвн" and stem[-2] not in "аеиоуюя":
            stems.append(stem[:-1] + "е" + stem[-1])
        for st in stems:
            for b in bases:
                if st + b in NAME_CANON:
                    return NAME_CANON[st + b]
    return None


def nominative_given(word: str) -> str:
    """Genitive/dative of a given name back to its canonical form: Михаила, Якову -> михаил, иаков."""
    return given_form(word) or norm(word)


def patronymic_prefix(father_name: str) -> str:
    """'Николай' -> 'никола', 'Тихон' -> 'тихон', 'Яков' -> 'яков'."""
    n = norm(father_name)
    n = re.sub(r"(ий|ей|ай|й|я|а|о)$", "", n)
    return n[: max(3, len(n))]

def patronymic_variants(father_name: str) -> set[str]:
    out = set()
    for variant, key in NAME_CANON.items():
        if key == canon_given(father_name):
            out.add(patronymic_prefix(variant))
    out.add(patronymic_prefix(father_name))
    return {p for p in out if len(p) >= 3}

# ---------------------------------------------------------------- matching
@dataclass
class Match:
    token: str
    score: float
    how: str

def match_surname(cell: str, query: str, mode: str = "fuzzy",
                  threshold: float = 0.82, same_start: bool = True) -> Match | None:
    """Best surname match of `query` among tokens of `cell`.

    exact  – the same surname in any case or as a wife's/widow's form
             (Шульга = Шульги = Шульжиха, Третьяк = Третяка = Третьякова);
             a different surname that only shares a stem is never exact
             (Малый ≠ Малина, Дубина ≠ Дубов)
    prefix – exact, or the word starts with the query stem (Бугай -> Бугаенко)
    fuzzy  – exact, prefix, or difflib ratio >= threshold (Грушак ~ Грушач);
             by default the first letter must agree (Грушак !~ Ушакова)
    Only exact matches get score 1.0.
    """
    qlemmas = surname_lemmas(query)
    qbase = norm(query).strip("-")
    qcore = surname_core(query)
    best = None
    for tok in tokens(cell):
        if len(tok) < 3:
            continue
        tlemmas = surname_lemmas(tok)
        if qlemmas & tlemmas:
            return Match(tok, 1.0, "exact")
        cand = None
        if mode in ("prefix", "fuzzy") and len(qcore) >= 4 and any(
                t.startswith(qcore) for t in tlemmas):
            cand = Match(tok, 0.95, "prefix")
        elif mode == "fuzzy":
            ratio = 0.0
            for t in tlemmas:
                if same_start and t[:1] != qbase[:1]:
                    continue
                ratio = max(ratio, difflib.SequenceMatcher(None, t, qbase).ratio())
            if ratio >= threshold:
                cand = Match(tok, min(round(ratio, 2), 0.99), "fuzzy")
        if cand and (best is None or cand.score > best.score):
            best = cand
    return best


def has_given(cell: str, given: str) -> bool:
    key = canon_given(given)
    return any(canon_given(t) == key for t in tokens(cell))

def has_patronymic(cell: str, father_name: str) -> bool:
    prefixes = patronymic_variants(father_name)
    for tok in tokens(cell):
        n = norm(tok)
        if any(n.startswith(p) and len(n) > len(p) for p in prefixes):
            return True
    return False

# ---------------------------------------------------------------- persons
PLACE_RE = re.compile(r"(?<!\w)(г\.|гор\.|города|села|с\.|деревни|хутора|из|уезда|губернии)\s+\S+", re.I)
UNCERTAIN_RE = re.compile(r"\(\?\)|\[[^\]]*\]")

# Estates and ranks (scan-transcribe/references/reading-guide.md, «Estates and
# ranks»), in every case and gender, as normalised word beginnings. They are
# dropped before the given name whatever the letter case: «Козак Яков Третьяк»
# is Яков. After the given name the same word is a surname («Иван Петров Козак»).
_ESTATE_STARTS = (
    "козак", "козач", "казак", "казач", "малоросс", "мещан", "мищан", "купец", "купц",
    "купч", "крестьян", "селян", "собственн", "казенн", "помещич", "государствен",
    "солдат", "рядов", "запасн", "отставн", "билетн", "бессрочн", "унтер", "офицер",
    "фелдфебел", "ефрейтор", "дворян", "почетн", "граждан", "корнетск", "внук",
    "однодвор", "вдов", "девиц", "дивиц", "жена", "законн",
)
_PATRONYMIC_END = re.compile(r"(ович|евич|овна|евна|ична|инична|ич|ов|ев|ова|ева|ин|ина)$")


def is_estate_word(word: str) -> bool:
    n = norm(word).strip("-")
    return any(n.startswith(e) for e in _ESTATE_STARTS) or any(
        part and any(part.startswith(e) for e in _ESTATE_STARTS) for part in n.split("-")[:1])


def looks_like_patronymic(word: str) -> bool:
    n = norm(word)
    if re.search(r"(ович|евич|овна|евна|ична)$", n):
        return True
    return bool(_PATRONYMIC_END.search(n)) and canon_patronymic(word) in KNOWN_GIVEN


def person_parts(cell: str):
    """(given, patronymic, surname) as written, from one person's text such as
    'козак города Борзны Яков Антониев Третьяк' or 'Козак Яков Третьяк'.
    Estate and rank words before the given name are dropped whatever their
    case; if the first word is not a known given name and a later one is,
    the parse starts at the known name."""
    text = UNCERTAIN_RE.sub("", PLACE_RE.sub("", str(cell or "")))
    words = [t.strip("-") for t in tokens(text) if len(t.strip("-")) > 1]
    first = next((i for i, w in enumerate(words) if w[:1].isupper() and given_form(w)), None)
    if first is None:
        # no known given name: fall back to capitalised words, minus estates
        caps = [w for w in words if w[:1].isupper()]
        while len(caps) > 1 and is_estate_word(caps[0]):
            caps = caps[1:]
        if len(caps) >= 3:
            return caps[-3], caps[-2], caps[-1]
        if len(caps) == 2:
            if looks_like_patronymic(caps[1]):
                return caps[0], caps[1], ""
            return caps[0], "", caps[1]
        if len(caps) == 1:
            return caps[0], "", ""
        return "", "", ""
    lead = [w for w in words[:first] if w[:1].isupper() and not is_estate_word(w)]
    given = words[first]
    rest = [w for w in words[first + 1:] if w[:1].isupper()]
    patr, surname = "", ""
    if rest and ((len(rest) > 1 and _PATRONYMIC_END.search(norm(rest[0])))
                 or (looks_like_patronymic(rest[0]) and (len(rest) > 1 or not lead))):
        patr, rest = rest[0], rest[1:]
    if rest:
        surname = rest[-1]
    elif lead:
        surname = lead[-1]          # surname written first: 'Третьяк Яков Антониев'
    return given, patr, surname


_PERSON_SPLIT = re.compile(r";|,|\s+и\s+|\s+і\s+|\s+та\s+")
_RELATION = re.compile(r"\s+(сын|сина|дочь|дочерь|дочка|младенец|младенца|дитя|ребенок|жена|вдова)\s+",
                       re.I)


_CHILD_WORDS = {"сын", "сина", "дочь", "дочерь", "дочка", "младенец", "младенца", "дитя", "ребенок"}


def split_persons(cell: str):
    """Split a cell into persons: «Иван Петров Бугай и девица Мария Иванова
    Шульга» -> two persons. A relation word keeps the dependant with its head:
    «Козака Петра Бугая жена Анна» -> ('Козака Петра Бугая', None, ''),
    ('Анна', 'Козака Петра Бугая', 'жена'). Returns (text, head, relation)."""
    out = []
    for part in _PERSON_SPLIT.split(str(cell or "")):
        part = part.strip()
        if not part:
            continue
        pieces = _RELATION.split(part)
        head = pieces[0].strip()
        if head:
            out.append((head, None, ""))
        for i in range(1, len(pieces) - 1, 2):
            dep = pieces[i + 1].strip()
            if dep:
                out.append((dep, head or None, pieces[i].lower()))
    return out


def person_matches(text, head, relation, surnames, mode="exact", threshold=0.82,
                   same_start=True, given=None, patronymic=None):
    """Best surname Match if one person satisfies every condition, else None.
    The surname may stand on the person or on their head (a child or wife
    named after the father/husband); a child's patronymic is the head's
    given name."""
    best = None
    for q in surnames:
        for where in (text, head):
            if not where:
                continue
            m = match_surname(where, q, mode, threshold, same_start)
            if m and (best is None or m.score > best.score):
                best = m
    if not best:
        return None
    g, p, _ = person_parts(text)
    if given and (not g or nominative_given(g) != canon_given(given)):
        return None
    if patronymic:
        want = canon_patronymic(patronymic) if looks_like_patronymic(patronymic) else canon_given(patronymic)
        have = canon_patronymic(p) if p else ""
        if not have and head and relation in _CHILD_WORDS:
            hg = person_parts(head)[0]
            have = nominative_given(hg) if hg else ""
        if have != want:
            return None
    return best


# ---------------------------------------------------------------- workbooks
SHEET_KIND = {"рождения": "birth", "браки": "marriage", "смерти": "death",
              "народження": "birth", "шлюби": "marriage", "смерть": "death",
              "смерті": "death", "двори": "household"}

# header -> role label (Ukrainian, for reports)
ROLE_COLUMNS = {
    "birth": {"Имя": "дитина", "Отец": "батько", "Мать": "мати",
              "Восприемники": "хрещені", "Примечания": "примітка"},
    "marriage": {"Жених": "наречений", "Невеста": "наречена",
                 "Поручители по женихе": "поручителі нареченого",
                 "Поручители по невесте": "поручителі нареченої",
                 "Примечания": "примітка"},
    "death": {"Умерший": "померлий", "Примечания": "примітка"},
    "household": {"Особа": "у дворі", "Примітка": "примітка"},
}

@dataclass
class Record:
    file: str
    year: str
    sheet: str
    kind: str
    row: int
    data: dict = field(default_factory=dict)
    file_year: str = "?"

    def get(self, *names, default=""):
        for n in names:
            v = self.data.get(n)
            if v not in (None, ""):
                return v
        return default

    @property
    def place(self) -> str:
        return str(self.get("Город/Село", "Место", "Місце")).strip()

    @property
    def household(self) -> str:
        return str(self.get("№ двору")).strip()

    @property
    def church_name(self) -> str:
        return str(self.get("Церковь", "Церква")).strip()

    @property
    def church_key(self) -> tuple:
        """Grouping key: churches of the same name in different places are
        different books (Троицкая in Борзна ≠ Троицкая in Оленовка)."""
        return (norm(self.place), norm(self.church_name))

    @property
    def church(self) -> str:
        """«place — church» for reports; one of them alone when the other is empty."""
        place, church = self.place, self.church_name
        if place and church:
            return f"{place} — {church}"
        return place or church

    @property
    def date(self):
        d = self.get("Дата рождения", "Дата", "Дата смерти")
        if d:
            return str(d)[:10]
        m, dd = self.get("Месяц"), self.get("День рожд.", "День", "День смерти")
        return f"{dd} {m}".strip()

    @property
    def number(self):
        parts = []
        for col, lab in (("№ (м)", "м"), ("№ (ж)", "ж"), ("№", "")):
            v = self.data.get(col)
            if v not in (None, ""):
                parts.append(f"{lab}{v}" if lab else str(v))
        return "/".join(parts)

    @property
    def image(self):
        return str(self.get("Файл"))

    @property
    def index_only(self) -> bool:
        """True when only an online index entry was seen, not the scan.
        Convention: «Файл» = "індекс: <link>" or a FamilySearch 1:1: link."""
        img = self.image.lower()
        return img.startswith(("індекс", "index")) or "/1:1:" in img

    @property
    def image_label(self) -> str:
        return f"{self.image} (лише індекс)" if self.index_only and not self.image.lower().startswith("індекс") else self.image

    def summary(self) -> str:
        d = self.data
        if self.kind == "birth":
            return (f"{d.get('Имя') or '?'} ({d.get('Пол') or '?'}); батько: "
                    f"{d.get('Звание отца') or ''} {d.get('Отец') or '—'}; мати: "
                    f"{d.get('Мать') or '—'}; хрещені: {d.get('Восприемники') or '—'}")
        if self.kind == "marriage":
            return (f"{d.get('Звание жениха') or ''} {d.get('Жених') or '?'} "
                    f"({d.get('Возраст жениха') or '?'}, {d.get('Браком (жених)') or '?'}) × "
                    f"{d.get('Звание невесты') or ''} {d.get('Невеста') or '?'} "
                    f"({d.get('Возраст невесты') or '?'}); поручителі: "
                    f"{d.get('Поручители по женихе') or '—'} | {d.get('Поручители по невесте') or '—'}")
        if self.kind == "death":
            return (f"{d.get('Умерший') or '?'}, {d.get('Возраст') or '?'} р., "
                    f"{d.get('Причина смерти') or ''}")
        if self.kind == "household":
            return (f"{d.get('Джерело') or '?'}, двір {d.get('№ двору') or '?'}: {d.get('Особа') or '?'} "
                    f"({d.get('Роль у дворі') or '?'}), {d.get('Вік') or '?'} р., {d.get('Стан') or ''}").strip(", ")
        return "; ".join(f"{k}: {v}" for k, v in d.items() if v)

YEAR_RE = re.compile(r"(1[6-9]\d\d)")

def year_of(path: str) -> str:
    m = YEAR_RE.findall(os.path.basename(path))
    return m[-1] if m else "?"

# book kinds as the person may write them (English, Russian, Ukrainian)
KIND_NAMES = {
    "birth": "birth", "births": "birth", "рождения": "birth", "рождение": "birth",
    "крещение": "birth", "народження": "birth", "хрещення": "birth",
    "marriage": "marriage", "marriages": "marriage", "браки": "marriage", "брак": "marriage",
    "бракосочетания": "marriage", "шлюби": "marriage", "шлюб": "marriage", "вінчання": "marriage",
    "death": "death", "deaths": "death", "смерти": "death", "смерть": "death", "смерті": "death",
    "умершие": "death", "погребение": "death", "поховання": "death",
    "household": "household", "двори": "household", "двір": "household", "дворы": "household",
}


def parse_kinds(values):
    """--kind values -> {'birth', 'marriage', 'death'}; None for all kinds."""
    if not values:
        return None
    out = set()
    for v in values:
        for part in str(v).split(","):
            key = part.strip().lower()
            if not key:
                continue
            if key not in KIND_NAMES:
                fail(f"Невідомий тип книги «{part.strip()}». Можна: народження / шлюби / смерті / двори "
                     "(або рождения / браки / смерти, birth / marriage / death / household).")
            out.add(KIND_NAMES[key])
    return out or None


def expand_paths(paths: list[str], require=True) -> list[str]:
    """Workbooks named by the arguments: files, globs or folders (searched
    recursively for .xlsx/.xlsm). A missing path, an old .xls file or a
    folder without workbooks is a user error."""
    out = []
    for p in paths:
        if os.path.isdir(p):
            found = sorted(glob.glob(os.path.join(p, "**", "*.xls*"), recursive=True))
            for f in found:
                if f.lower().endswith(".xls"):
                    print(f"Пропущено {f}: формат .xls (старий Excel) не читається — "
                          "збережіть файл як .xlsx.", file=sys.stderr)
            out += [f for f in found if f.lower().endswith((".xlsx", ".xlsm"))]
            continue
        matched = sorted(glob.glob(p)) if any(ch in p for ch in "*?[") else ([p] if os.path.exists(p) else [])
        if not matched:
            fail(f"Не знайдено: {p} — перевірте шлях до файлу або теки.")
        for f in matched:
            if f.lower().endswith(".xls"):
                fail(f"{f}: формат .xls (старий Excel) не читається — відкрийте файл в Excel "
                     "чи LibreOffice і збережіть як .xlsx.")
            if os.path.isdir(f):
                out += expand_paths([f], require=False)
            else:
                out.append(f)
    out = [p for p in out if not os.path.basename(p).startswith("~$")]
    if require and not out:
        fail(f"У {', '.join(paths)} немає жодного файлу .xlsx — нема в чому шукати.")
    return out


def open_workbook(path):
    try:
        return openpyxl.load_workbook(path, read_only=True, data_only=True)
    except (InvalidFileException, OSError, KeyError, ValueError) as e:
        fail(f"Не вдалося відкрити {path} як книгу Excel (.xlsx): {type(e).__name__}. "
             "Перевірте, що це справжній .xlsx, а не перейменований інший файл.")
    except Exception as e:  # zipfile.BadZipFile and the like
        fail(f"Не вдалося відкрити {path} як книгу Excel (.xlsx): {type(e).__name__}.")


def iter_records(paths: list[str], kinds: set[str] | None = None):
    for path in expand_paths(paths):
        wb = open_workbook(path)
        for ws in wb.worksheets:
            kind = SHEET_KIND.get(ws.title.strip().lower(), "other")
            if kinds and kind not in kinds:
                continue
            header = None
            for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
                if header is None:
                    if row and any(row):
                        header = [str(c).strip() if c is not None else f"col{j}"
                                  for j, c in enumerate(row)]
                    continue
                if not row or not any(c not in (None, "") for c in row):
                    continue
                data = {h: v for h, v in zip(header, row)}
                fy = year_of(path)
                # multi-year workbooks (e.g. imported online index) take the year
                # from the record's own date
                d = str(data.get("Дата рождения") or data.get("Дата") or data.get("Дата смерти")
                        or data.get("Рік") or "")
                year = d[:4] if YEAR_RE.fullmatch(d[:4] or "x") else fy
                yield Record(os.path.basename(path), year, ws.title,
                             kind, i, data, file_year=fy)
        wb.close()


def role_cells(rec: Record):
    cols = ROLE_COLUMNS.get(rec.kind)
    if not cols:
        for k, v in rec.data.items():
            if v:
                yield k, k, str(v)
        return
    for col, role in cols.items():
        v = rec.data.get(col)
        if v:
            yield col, role, str(v)
