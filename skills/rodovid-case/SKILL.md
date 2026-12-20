---
name: rodovid-case
description: "This skill should be used for any multi-step family-history research in Ukrainian / Russian-Empire records: tracing an ancestor, a surname line or a village, answering \"who was the father of …\", or continuing a research case from earlier notes. It orchestrates the source map, index search, scan reading, verification, evidence ledger, case notes, tree updates and archive requests. Trigger on \"досліди рід\", \"досліди гілку\", \"знайди батька\", \"хто батьки\", \"продовжимо дослідження\", \"родовід\", \"генеалогія\", \"шукаю предків\", \"простеж лінію\", \"research my ancestor\", \"trace the family\".\n"
metadata:
  version: "0.6.0"
---

# Running a genealogy research case

Work like a careful archivist with a QA mindset: every claim traceable to
an image, every gap explained, every reading that matters checked by a
second reader, every change to the tree approved.

A case is **not done** until the checklist at the end passes. If a step
cannot be done in this session, the report says which one and why, and the
affected claims stay at a lower level.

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
  disconnects. Read long ranges as sequential blocks, each with a notes file
  (images done / not done / only partly legible). Parallel sub-agents are
  fine only for sources that need no browser (Commons PDFs, attached files,
  xlsx indexes). While a sub-agent works in the browser, tell the person not
  to use FamilySearch there, to keep the Chrome window open (not minimised)
  and the screen on: otherwise screenshots hang. If they mention another
  research chat running in the same browser, warn that both will be slower
  and may disconnect.
- **The main session coordinates.** Searching online indexes, reading scans
  and verifying are done by agents: `index-searcher`, `scan-reader`,
  `evidence-verifier`. Every click in the main session costs as much as its
  whole context; an agent starts with an almost empty one. The main session
  plans, briefs the agents, reasons, and writes the ledger and the note. It
  opens the browser itself only for approved changes in the tree, and when
  the person asks to look at one place together, live.
- **Showing an entry.** When the person asks to see entries, send the saved
  fragments («Фрагмент» in the `scan-reader` or `evidence-verifier` report)
  with the transcription and the scan link; do not open the scan yourself.
  Send the files without reading them first: the reader's transcription is
  your text. For an entry with no saved fragment, start one `scan-reader`
  with the kind of reading *fragments*: image, entry or line, and which words
  to show. In one session, cropping three scans in the main session cost
  about 40 thousand tokens of context.
- **Levels.** Only підтверджено / ймовірно / гіпотеза / не знайдено.
  «Підтверджено» needs a blind second reading by a different model than the
  first (evidence-verifier), or by the person. One reading, however clear,
  or two by the same model, is at most «ймовірно» — in reports and in
  proposals for the tree alike.

## 0. Load the case
- Read existing case notes (project docs, memory, attached files) and
  list what is already established, what was rejected, and decisions the
  person made (e.g. "закрито: не шукати жіночі лінії"). Do not re-open
  closed questions unless asked.
- **Read only the notes the question is about.** Notes are read in full
  at every start, so each extra note costs its whole length for the rest of
  the session. If the project has a folder per place or branch, read the
  top-level notes of the one named, once each; look into other notes with
  `grep` for a name or a year, not whole. If the question names no place or
  branch («що далі?», «як швидше виростити дерево?»), do not read every
  note: read only the «Що лишилося» section of all of them in one command
  (`awk 'FNR==1{p=0; print "== " FILENAME} /^## /{p=/^## Що лишилося/} p' <notes>`)
  and the open issues, propose
  the next steps, and read a full note once the person picks one. In one
  session, reading every village's notes at the start cost about 35 thousand
  tokens.
- Restate the research question in one line: who, what link, which
  place and period. If two readings are possible, ask once.
- Create the task list with these stages: source map → search → read →
  **verify** → ledger → note.

## 1. Plan with a source map
Use the `source-map-ua` skill: list record series that could answer the
question, their years, archive refs, DGS numbers and status. Pick the
cheapest decisive source first (indexed > unindexed but small >
large unindexed > archive request).

## 2. Search indexes — into files, not into the conversation
- Transcribed xlsx indexes: use `metric-index-search` (`search_index.py`,
  `families.py`, and `coverage.py` before any "not found").
- Online indexes (FamilySearch search results): run the `index-searcher`
  agent. Its brief: who, surname variants, years, collections, roles, and a
  table file path in the scratchpad. It returns rows verbatim and draws no
  conclusions; you do. Queries under «Не виконано» are not "not found": run
  them again later or list them in «Що лишилося».
- **Agent files stay out of your context.** Work from the report; do not
  read the file again to see the same rows. If «Збіги» has more rows than the
  report shows, or the report does not say how many, read the file before you
  conclude anything. Whenever you read it, stop at `## Уся таблиця`
  (`sed '/^## Уся таблиця/q' <file>`) and search the rest with `grep` for a
  name or a year. To keep a file, copy it with a command, not by reading and
  rewriting it.
- **Split a broad sweep** («all marriages of a surname») into blocks by
  years, one `index-searcher` each; the limits are in the description of that
  agent.
- When a family or surname has **10 or more** index records, or you are
  reconstructing sibships, save the hits from the agent's table as rows with
  `scan-transcribe/scripts/index_writer.py` (schema in
  `scan-transcribe/references/schema.md`; `Файл` = the scan link `3:1:…`,
  or `індекс: 1:1:…` when only the index was seen). Pass the rows with a
  command that takes them from the file; do not read the table into your
  context. This script and `ledger.py` make the file's short links full; in a
  note or an agent's brief put `https://www.familysearch.org/ark:/61903/`
  before them yourself. Then run `families.py` on the rows — it catches the
  anomalies a manual reading misses (one mother under two fathers' names, a
  father too young for a child). Fewer records can stay in the case note's
  table.

## 3. Read scans — cheapest step that can answer first
Reading images is the expensive part of a case. Go down this ladder and
stop at the first step that answers the question (details in
`scan-transcribe`, «Reading economy»):

0. **Timeline and editions first.** Check that the event can fall in the
   years you plan to read (reasoning pattern 14), and whether a printed
   edition or forum transcription of the record exists (`source-map-ua`,
   archives.md) — it gives entry numbers to open directly and an
   independent reading.
1. **Titles before images.** Identify a case from the archive опис,
   catalog titles and finding aids (`source-scout`, typed text; the limits
   are in the agent's description; give a file path in the brief). Do not
   open a film just to learn which regiment or parish it is.
2. **Map before reading.** In a large unindexed case, find the section
   first: cover pages, the summary table of sotnias or parishes, and the
   order of sections in the same series for a neighbouring year. Read
   headings only.
3. **Names before details.** On the pages that matter, the first pass
   takes name and surname per line (plus estate or «вдова»). No numeric
   columns, no household detail.
4. **Second reading of target lines only**, not of the whole page.
5. **Disagreements to the person at once**, before starting further
   reading that depends on them.
6. **Full transcription only of the households found.**
7. **Continuous reading of running text** (deeds, court records, whole
   villages «на всяк випадок») is the last resort and needs approval.

**Say the size before spending it.** Before any run of more than 30 images
(one agent or several), tell the person: how many images, which step of the
ladder, what it can answer, and what the cheaper alternative is; then wait
for a yes. A «так, починай» for a plan covers the steps named in it, not
follow-up ranges the agents discover later. When a run ends without an
answer, report it and propose the next step; do not chain a new range
automatically.

Use `scan-transcribe`. Open the scan for every record a conclusion rests
on, through a `scan-reader`. Long ranges are read as **sequential
blocks**, one `scan-reader` at a time in the background and a new one for
each block — never several agents in the same browser. Copy the DGS, image
number and entry number from the reader's report — never from memory or an
older note; earlier notes have contained wrong image numbers.

**Block size:** the limits are in the description of the `scan-reader` agent.

**The reader's brief:**
- source (archive ref and kind of document), DGS, image range of this block;
- kind of reading: mapping, surname pass or full transcription;
- surnames with variants;
- people to notice, from the case note: godparents, in-laws, neighbours;
- notes file path: a new file per block in the scratchpad, not in the
  project.

**Between blocks** write the person one line: what was read, what was found,
what comes next. They can stop or redirect the search there. The next block
**within the approved range** starts without a new question; going outside
that range needs a yes.

**A reader that came back early** (its report has «Лишилося», or it hit its
turn limit and there is no report): read its notes file, then start a
**new** `scan-reader` from the first image that has no row there (or whose
row says «not read»), with a new notes file, up to a full block. Do not
resume the old agent — its context is already full — and do not read the
rest yourself. Images only partly legible go to «Що лишилося» for a re-read.

**An `index-searcher` or `source-scout` that came back early** («Не
виконано», «Лишилося», or no report): start a **new** agent with only what is
left, and a new file. Take what is left from the report; if there is none,
read the file as «Agent files stay out of your context» says. Within the
approved plan this needs no
new question.

**Two exceptions, for every agent** (`evidence-verifier` too). Do not start
another one now, it would fail the same way:
- **The browser was the reason** (screenshots hang, the extension is
  disconnected), or a reader read no new image. Ask the person to restore the
  Chrome window and keep the screen on, and start the new agent only after
  their answer.
- **The site limited requests** (429, results stopped loading). Tell the
  person, and continue later or list what is left in «Що лишилося».

## 4. Verify — mandatory
For every claim the answer depends on, and every claim proposed for the
tree, run the `evidence-verifier` agent (if the named agent is not
available, start a general-purpose agent with the instructions from the
plugin's `agents/evidence-verifier.md`). Give it only: the **scan** link
(`…/ark:/61903/3:1:…`) or the film-viewer link
(`/search/film/<DGS>?i=<n-1>`), the entry number, and which fields to read.
Never give it a `1:1:` index link — the index page shows a reading, so the
check stops being blind — and never the earlier reading, the expected
answer or the «people to notice» list of the reader's brief. You may say
which model did the first reading. For a reasoning review, which is a
separate run, paste the output of `ledger.py export-md` into the brief: the
verifier does not open xlsx files. Ask it also to confirm that DGS, image and
entry number match.
Give it the target lines only (the entries the claim rests on, plus «are
there other surnames beginning with the same letter on this page»), not
the whole page or range. Run it in the background when the person is
waiting, and say roughly how long it takes (about 2–3 minutes per scan).
- Agreement, and the verifier ran on a different model than the first
  reading (Fable and Opus) → the ledger can record `confirmed` with
  `checked_by: evidence-verifier`.
- Agreement on the same model (Opus and Opus) → `probable`, with
  `checked_by` «друге читання: Opus, не незалежне»; then ask the person (see
  below).
- Disagreement → keep `probable` or `hypothesis`, show both readings to the
  person.
- Verifier saw the index or the earlier reading → its check is not blind;
  the claim stays `probable`.
- Verifier could not run (no browser, agent tool unavailable, the person
  stopped it) → say so in the report; those claims stay `probable` at most.

**Asking the person** to settle a same-model agreement. Ask only about the
records the conclusion rests on, and never ask them to read old handwriting
from nothing. Show the entry as «Showing an entry» says, with the decisive
words line by line, in the spelling of the record, with unsure words marked
(?). Ask whether each line matches; where two readings differ, show both and
ask which one fits, or neither. A clear yes → `confirmed`, `checked_by`
«людина, звірено транскрипцію з фрагментом». Anything else («не видно», «не
знаю», or they put it off) leaves the record `probable` and in «Що
лишилося»; the search goes on.

## 5. Reason and grade
Apply `references/reasoning-patterns.md`. Record each claim in the ledger
with `evidence-ledger` (`ledger.py`, an xlsx file). Use only the four
levels: підтверджено / ймовірно / гіпотеза / не знайдено. Contradictory
records are `гіпотеза` with both readings; index-only claims are at most
`ймовірно`.

## 6. Report and save
- Answer the question first, with the level, then the evidence table
  (`ledger.py export-md`), what was verified and by whom, rejected
  candidates, anomalies, and what is left (online vs. archive).
- Save a case note in the format of `references/case-notes-format.md` to
  the person's project (or as a file), plus the ledger xlsx. Write a
  project document once per finished step, not after every agent report:
  each rewrite re-sends the whole document. Interim progress goes into the
  conversation and the agents' note files.
- When the step is written down and committed (or saved, if the project has
  no git), suggest `/clear` before the next one: the state is in the note,
  and an empty context makes the next step cheaper.
- If some decisive readings were not verified, the **first** next step you
  offer is the verification itself, with the number of records ("Запустити
  сліпу перевірку 4 записів?") — before any new search.
- Offer, do not perform: tree changes (`familysearch-tree-sync`, needs
  approval and only for verified or clearly labelled claims) and archive
  requests (`archive-request`).

## Guardrails
- No speculation presented as fact; hypotheses are labelled.
- Living people are not researched or published without the person's
  explicit wish; do not put them in shared trees.
- Do not reproduce copyrighted publications; cite and summarise.

## Definition of done (check before the final message)
- [ ] Every claim in the answer has a ledger row with one of the four levels.
- [ ] Every `підтверджено` was re-read blind by a different model than the
      first, or compared with the scan by the person; nothing was upgraded
      on a single reading or on two readings by the same model.
- [ ] Families reconstructed from 10+ index records went through
      `families.py`.
- [ ] Every scan citation (DGS, image, entry) was copied from the viewer in
      this session by an agent or checked by the verifier.
- [ ] Searching, reading, verifying and cropping fragments were done by
      agents; the main session used the browser only for approved tree
      changes and for looking at a place together with the person.
- [ ] Only your own browser tabs were closed; no two agents shared the
      browser.
- [ ] "Not found" statements name where it was searched and whether that
      source is complete (coverage).
- [ ] Case note and ledger xlsx saved; tree untouched unless approved.
- [ ] Steps that could not be done are listed in the report.
