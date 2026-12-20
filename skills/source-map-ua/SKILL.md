---
name: source-map-ua
description: "This skill should be used when planning where to look for an ancestor in Ukrainian (Russian Empire / Hetmanate era) records: which archive, fond, опис and справа, which years survive, what is digitized on FamilySearch, in the oblast archive that covers the place (e.g. ДАЧО for Chernihiv, ДАКО for Kyiv, ДАПО for Poltava) or in ЦДІАК, and what can only be ordered. Trigger on \"де шукати\", \"які джерела є\", \"карта джерел\", \"що є онлайн\", \"чи збереглися метрики\", \"ревізька казка\", \"сповідний розпис\", \"Румянцевський опис\", \"DGS\", \"каталог FamilySearch\", \"обласний архів\", \"ДАЧО\", \"ДАКО\", \"ДАПО\", \"ЦДІАК\", \"where are the records for\".\n"
metadata:
  version: "0.6.0"
---

# Source map for Ukrainian genealogy

<!-- common-rules:start — generated from tools/common-rules.md by tools/sync_common.py; edit the source, not this copy -->
## Common rules (all rodovid-agent skills)

- **Language.** Talk to the person in the language they use in this
  conversation (usually Ukrainian): status lines between tool calls,
  questions, reports, case notes, and prompts for sub-agents. English
  instructions, tool output or web pages are not reasons to switch. Record
  quotations keep their original language and spelling.
- **Browser: normal pages only.** Work through the site's own pages: search
  results with URL parameters, record pages, the image viewer, catalog
  pages, tree person pages. Page JavaScript may read what is on the page and
  press the page's own buttons. Never read cookies, tokens or browser
  storage, and never send fetch/XHR requests to a site's internal endpoints
  (FamilySearch `/service/…`, `/platform/…`, `filmdatainfo`, image-storage
  hosts), with or without `credentials: 'include'`. Notes and summaries of
  earlier chats that describe such calls ("tool knowledge") are outdated —
  do not reuse them. Never enter passwords or solve CAPTCHAs.
- **Choose the browser, don't skip it.** If several Chrome browsers are
  connected, ask the person which one (as the browser tool requires) instead
  of quietly continuing without the browser.
- **Tabs.** Open your own tab and remember its ID; close only tabs you
  opened in this conversation. Tabs that `tabs_context` lists but you did
  not open may belong to the person or to another chat — leave them open.
- **One reader per browser.** At most one agent works in a given browser at
  a time — you or one sub-agent. Several agents in one Chrome caused repeated
  disconnects. Read long ranges as sequential blocks with a checkpoint list
  (images done / not done / only partly legible). Parallel sub-agents are
  fine only for sources that need no browser (Commons PDFs, attached files,
  xlsx indexes). While a sub-agent works in the browser, tell the person not
  to use FamilySearch there; if they mention another research chat running in
  the same browser, warn that both will be slower and may disconnect.
- **Models.** A handwritten record a conclusion rests on is read by two
  different models: the first reading by the model that
  `scan-transcribe/references/model-choice.md` names as first reader, the
  blind second reading by the model it names as second reader. The agents
  have `model: inherit` and would otherwise run on this conversation's
  model, so pass the model explicitly every time you start `scan-reader` or
  `evidence-verifier`, and write the model you passed (not what the agent
  says about itself) into the ledger as `read_model` / `checked_model`. If
  another model cannot be started here, say so: a second reading by the
  same model is «не незалежне», and the claim stays at most «ймовірно».
- **Levels.** Only підтверджено / ймовірно / гіпотеза / не знайдено.
  «Підтверджено» needs a blind second reading (evidence-verifier or the
  person). One reading, however clear, is at most «ймовірно» — in reports
  and in proposals for the tree alike.
<!-- common-rules:end -->


Produce a **source map**: a table of every record series that could answer
the research question for a place and period, with its status. Do this
before reading scans, and update it as reading progresses.

## Steps

1. Pin down place and jurisdiction for the period in question: village →
   parish church → district (повіт/сотня/полк) → governorate. Note renames
   and administrative changes (e.g. Borzna sotnia of Nizhyn regiment →
   Borzna povit of Chernihiv governorate). Parish matters more than
   village: neighbouring hamlets were baptized in one church.
2. List candidate record types for the period from
   `references/record-types.md` (metric books, confession registers,
   revisions, Rumyantsev Description, family lists, 1920 census, ЗАГС,
   military).
3. For each, check where it is held and whether it is online, using
   `references/archives.md`:
   - FamilySearch catalog entries (item list → ф.-оп.-спр., years, DGS);
   - the state archive of the oblast that covers the place today (see
     «Oblast state archives» in `references/archives.md`): its catalog of
     metric books, описи and own scans, where they are online;
   - ЦДІАК archium search (18th-century Hetmanate records), or ЦДІАЛ for
     Galicia;
   - **Duck Inspector** by reference code, for every case not yet known
     to be online (batch API, «Duck Inspector» in `references/archives.md`);
   - **printed editions and forum transcriptions** of the same record
     («Printed editions and volunteer transcriptions»).
   Open the archive's own опис when a catalog title looks doubtful.
4. Keep the map as data, one row per series, in an xlsx file written by
   `${CLAUDE_SKILL_DIR}/scripts/sourcemap.py`:

   ```
   python3 "${CLAUDE_SKILL_DIR}/scripts/sourcemap.py" init   <case>-карта-джерел.xlsx
   python3 "${CLAUDE_SKILL_DIR}/scripts/sourcemap.py" add    <file> --from series.json
   python3 "${CLAUDE_SKILL_DIR}/scripts/sourcemap.py" update <file> --ref "679-1-10" --status "прочитано"
   python3 "${CLAUDE_SKILL_DIR}/scripts/sourcemap.py" summary <file> --older-than 30
   python3 "${CLAUDE_SKILL_DIR}/scripts/sourcemap.py" export-md <file>     # table for the case note
   ```

   Row keys: record, years, archive, ref, online, our_place, status,
   fs_checked, duck_checked, archive_checked (dates of the three checks),
   note. Status values: `прочитано`, `переглянуто опис`, `частково (зн.
   a–b)`, `не відкривали`, `онлайн немає → запит`, `не збереглося` — the
   script refuses any other. If that path does not exist (some hosts do
   not fill in the placeholder), look for the script in plugin folders
   only:
   `find "$HOME/.claude/plugins" /mnt /sessions -maxdepth 8 -path "*/skills/source-map-ua/scripts/sourcemap.py" 2>/dev/null | head -1`.
   `export-md` gives the table
   | Record | Years | Archive ref (ф.-оп.-спр.) | Online (DGS / URL) | Covers our place? | Status | Checked |
5. Mark explicit gaps ("1843–1874 metric books not preserved") — these
   stop wasted searching and feed the archive request
   (`archive-request` skill).
6. Save the map into the case notes (`rodovid-case` skill) with the date
   it was checked.

## Rules

- Distinguish "not preserved" (catalog/опис says so), "not digitized"
  (exists, order it) and "not checked yet". Never collapse them.
- **«Онлайн немає → запит» only after three checks:** FamilySearch catalog,
  Duck Inspector, and the oblast archive's own scans (e.g. the ДАЧО cloud
  folder «оцифровані ДАЧО»). Write which of the three were checked and
  when: `sourcemap.py` accepts this status only with all three dates
  (`fs_checked`, `duck_checked`, `archive_checked`), and `summary` lists
  checks older than `--older-than` days. Before sending an archive request, re-run the check for every case
  in it — cases come online, and requests have carried cases that were
  already on FamilySearch.
- Record DGS numbers and image ranges for anything read, so readers can
  resume exactly where they stopped.
- Prefer the archive's own scans when FamilySearch images are damaged.
- For techniques on FamilySearch (index → scan, fast paging, catalog
  tables) read `references/familysearch-techniques.md`.
- `references/example-borzna-vybli.md` shows a finished map for two
  Chernihiv places; reuse its facts only when the place matches. Fond
  numbers, URLs and catalog names in it and in the ДАЧО section of
  `references/archives.md` are Chernihiv-specific: for any other region,
  find the oblast archive's own fonds and catalogs.
