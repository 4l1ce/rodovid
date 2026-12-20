# Index workbook schema

One workbook per district (повіт) and year: `<Повіт> <рік> рік метрики.xlsx`.
Three sheets for metric books (plus «Двори» for household lists); one row
per record. Column names are fixed (Russian, as in
the books) so that every script can read any year.

## Рождения (births)
Город/Село · Церковь · № (м) · № (ж) · Дата рождения (YYYY-MM-DD) · Месяц ·
День рожд. · День крещ. · Имя · Пол (М/Ж) · Звание отца · Отец · Мать ·
Вероисповедание · Восприемники · Файл · Примечания

- `№ (м)` / `№ (ж)`: the book's own counter, in the column the priest used
  (even if wrong — explain in Примечания).
- `Отец`: "Яков Антониев Третьяк" — given name, patronymic, surname as
  written; estate goes to `Звание отца` ("козак", "мещанин", "запасный
  рядовой", "отставной унтер-офицер", "крестьянин-собственник").
- `Мать`: as written, usually given name + patronymic ("Наталия Данилова").
- `Восприемники`: everyone, with estates, separated by ";" or " и ".

## Браки (marriages)
Город/Село · Церковь · № · Дата · Месяц · День · Звание жениха · Жених ·
Возраст жениха · Браком (жених) · Звание невесты · Невеста ·
Возраст невесты · Браком (невеста) · Поручители по женихе ·
Поручители по невесте · Файл · Примечания

## Смерти (deaths)
Город/Село · Церковь · № (м) · № (ж) · Дата смерти · Месяц · День смерти ·
День погреб. · Умерший · Пол · Возраст · Причина смерти · Файл · Примечания

- `Умерший` as written, including the relation for children:
  "Козака Якова Третяка сын Афанасий".

## Двори (household sources)
Confession registers, revision lists, the Rumyantsev Description, Cossack
lists. One row per person; the sheet is added to a workbook with
`index_writer.py add <file> --sheet household …` (it may sit next to the
metric sheets or in a workbook of its own):
Джерело · Рік · Місце · № двору · Особа · Роль у дворі · Вік · Стан ·
Примітка · Файл

- `Джерело`: the list and its archive reference ("Румянцевський опис,
  ЦДІАК 57-1-4"); one value per list, so the same list keeps one name.
- `Рік`: the year of the list, four digits.
- `№ двору`: as in the list (43, 823-в).
- `Особа`: as written ("Марія Игнатова Шулжиха", "Иван"); `Роль у дворі`:
  голова, дружина, син, дочка, невістка, брат, робітник, підсусідок, …
- `Вік`: as written (years; "4 міс." for infants).
- `households.py` (metric-index-search) lines up households across years
  by names and age growth.

## Spelling (the one rule; other files refer here)
- **Index workbooks: modern spelling**, so that searches find every
  year: in pre-1918 Russian ѣ → е, і → и, ѳ → ф, ѵ → и, no final ъ
  («Матвеева», not «Матвѣева»); Ukrainian text keeps і, ї, є. Names stay in the record's language and
  form — no translation and no merging of variants (Третяк stays Третяк,
  Иоанн stays Иоанн); when the original letters matter, copy the word as
  written into `Примечания`.
- **Ledger transcripts, quotations in reports and agent readings: the
  record's letters**, letter for letter (ѣ, і, ъ, ѳ as written;
  abbreviations expanded in square brackets: с[ы]нъ for сн҃ъ). The ledger column
  «Транскрипція (дослівно)» always follows this rule.
- The comparison of two readings (`compare_readings.py`) folds ѣ/е, і/и,
  final ъ and letter case, so the two conventions never count as a
  disagreement.

## Conventions
- `(?)` right after any uncertain word; `[неразборчиво]` for illegible
  parts; never guess silently.
- `Файл`: scan file name or image number (e.g. `020.png`, `зн. 293`); with
  FamilySearch the scan link `…/ark:/61903/3:1:…` (keep the DGS in the
  workbook name or Примечания). For rows taken from an online index
  without opening the scan: the index link `…/ark:/61903/1:1:…` or
  `індекс: <collection>` — the scripts then label the row «лише індекс».
- Online-index workbooks may hold many years in one file; the scripts take
  each record's year from its date column.
- `Примечания`: why a reading was chosen ("фамилия подтверждается
  поручителем Иваном Лукиным Блахой"), scribe errors, duplicates
  ("спред продублирован на 004.png"), later marginal notes
  ("свидетельство выдано 1901 № 1002"), monthly totals check.

## Agent notes file

The one format in which readers (`scan-reader`, `evidence-verifier` in
`blind-read` mode) hand over their work. The orchestrator gives the path in
the brief; the agent creates the file before the first image and adds a row
after every image, so a dropped connection costs one image, not the block.
`compare_readings.py`, `readlog.py` and `index_writer.py --from-agent-file`
read this file directly — no other format, and no copying into chat.

```
# Нотатки агента
- Джерело: <archive, ф.-оп.-спр., book>
- DGS: <film number, if any>
- Знімки: 121–140
- Вид читання: розмітка | пошук прізвищ | перше читання | сліпе друге читання | повний перепис
- Модель: <the model named in the brief — the one the agent was started with>
- Агент: scan-reader | evidence-verifier
- Книга: народження | шлюби | смерті | двори

## Знімки
| Знімок | Стан | Знайдено |
|---|---|---|
| 121 | прочитано | — |
| 122 | частково | нижня половина затерта |
<!-- end -->

## Поля
| Знімок | Запис | Поле | Прочитання | Що заважало читати |
|---|---|---|---|---|
| 293 | 5 | Жених | Тихонъ Николаевъ Шульга | — |
| 293 | 5 | Возраст жениха | 22 | цифра 2 перекрита плямою |
<!-- end -->

Лишилося: 135–140
```

- **Header.** One `- Key: value` line each. `Знімки` is the range of the
  brief; `Модель` is copied from the brief (the orchestrator records the
  model it passed, not the agent's own claim).
- **«Знімки».** One row per image in the order read. `Стан` is exactly one
  of `прочитано` / `частково` / `не прочитано`. `Знімок` is the viewer's
  image number («Снимок N»).
- **«Поля».** One row per field read: `Знімок`, `Запис` (entry number,
  household or line), `Поле`, `Прочитання` (the record's letters, `(?)`
  after an uncertain word), `Що заважало читати` (stain, fold, faded ink,
  cut edge; `—` if nothing). For metric books use the index column names
  above as `Поле` (Имя, Отец, Мать, Восприемники, Жених, Невеста, Умерший,
  Возраст, Дата рождения, …) so the rows can go straight into the index;
  put the scan link (`…/3:1:…`) as a field `Файл` when you have it. For
  households use the columns of «Двори».
- **«Лишилося: …»** — the images of the brief not yet read, when the block
  stops early. No line means the whole range was read.
- Add new rows above `<!-- end -->`; never rewrite earlier rows.
