---
name: evidence-ledger
description: "This skill should be used whenever a genealogical finding is recorded, graded or reviewed: deciding whether a parent–child link is confirmed, probable or a hypothesis, keeping a colour-coded evidence table, or checking what a family-tree claim rests on. Trigger on \"наскільки це певно\", \"це доведено?\", \"рівень достовірності\", \"запиши знахідку\", \"таблиця доказів\", \"реєстр доказів\", \"на чому це тримається\", \"evidence\", \"confidence level\", \"is this proven\".\n"
metadata:
  version: "0.6.0"
---

# Evidence ledger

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


Every claim about a person ("X is the son of Y", "born ~1821", "died
before 1920") is one row with its source, who read it, who checked it, and
a confidence level. The ledger is what lets a human audit the agent's work.
Every research report ships with a ledger file — a markdown table alone is
not enough.

## The four levels — no others

| Level | Colour | Use when |
|---|---|---|
| `confirmed` · підтверджено | green E2EFDA | Read on the original scan **and** independently re-read by someone other than the first reader (evidence-verifier agent or the person) |
| `probable` · ймовірно | yellow FFF2CC | Scan read by one reader; or a key word is uncertain (?); or identity rests on several independent indirect matches; or **index only** (ceiling for index-only claims) |
| `hypothesis` · гіпотеза | orange FCE4D6 | Inference by elimination or from a single match; **records that contradict each other** (state both in the reasoning) |
| `not_found` · не знайдено | red F4CCCC | Searched and not found — state where, and whether that source is complete |

Do not invent other labels ("доведено", "невідомо", "суперечить",
"не підтверджено"). "доведено" is read as `confirmed` and must pass the
same gate; contradictions are `hypothesis` with both readings in the
reasoning; an unknown with no record is `not_found` with the list of places
searched.

A claim read on a scan by one agent stays `probable` until the verifier
re-reads it blind. If the verifier cannot run in this session, say so in
the report and leave the claim at `probable` — never upgrade on a single
reading, however clear the scan looks.

## Using the script

The script is `${CLAUDE_SKILL_DIR}/scripts/ledger.py` (next to this file).
If that path does not exist (some hosts do not fill in the placeholder),
look for the script in plugin folders only:
`find "$HOME/.claude/plugins" /mnt /sessions -maxdepth 8 -path "*/skills/evidence-ledger/scripts/ledger.py" 2>/dev/null | head -1`
— never search the whole disk.

```
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" init  <case>-докази.xlsx
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" add   <file> --from claims.json        # list of claims
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" set   <file> --id E007 --level confirmed --checked-by "evidence-verifier" \
                        --read-model <first reader's model> --checked-model <verifier's model> \
                        --compare-file <case>-звірка-E007.json
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" update <file> --id E007 --tree "так, <person ID>"   # any field: --link, --image, …
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" summary <file>                           # what still waits for the verifier
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" export-md <file>                         # table for the case note
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" check <file>                             # the gate over every row
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger.py" done <file>                              # Definition of done: what is open
```

Claim fields: person, claim, event, date, place, source (archive +
ф.-оп.-спр. + book), image, link, transcript (verbatim, the record's own
letters — `scan-transcribe/references/schema.md`, «Spelling»), level,
reasoning, read_by, read_model, checked_by, checked_model, checked_kind
(агент / людина / друковане видання), compare_file (the comparison of the
two readings, `scan-transcribe/scripts/compare_readings.py --out`), tree. `read_model` and
`checked_model` are the models you passed when starting the readers — not
what an agent says about itself.

The script enforces the gate and refuses the whole batch when any claim
breaks it:
- `confirmed` needs a scan (an image number, or a FamilySearch `3:1:`
  link — a `1:1:` index link is not a scan, and with it `image` must be a
  real image number, not «індекс»), `read_by`, and `checked_by` different
  from `read_by`;
- a check by an agent needs `read_model` and `checked_model`, and they must
  be different models, and a `compare_file` without disagreements,
  «(?)» or fields read by only one reader; a check by the person or a
  printed edition (`checked_kind`) needs no model and no comparison file;
- unknown level names and unknown claim fields are rejected (nothing is
  added, so a typo cannot drop data);
- the same person + claim + link as an existing row is refused: change the
  row with `update` instead (`--allow-duplicates` only for a real second
  record);
- every non-confirmed claim needs a source.

Use `update` whenever a row changes: the scan was opened (`--link`,
`--image`), the claim went into the tree (`--tree`), the reasoning grew.
The row goes through the gate again; never edit levels by hand in Excel.

`done` is run before every final report (`rodovid-case`, Definition of
done): it prints the open items and exits with 1 while any remain.

`check` runs the gate over every row — after the person edited the xlsx
by hand, or on a ledger from an older version: a row set to «підтверджено»
in Excel is not trusted until `check` passes it (exit code 1 otherwise).
Files from older versions open as they are; the new columns are added on
the first write, and columns are found by their header, not position.

`summary` lists claims waiting for the verifier, hypotheses already in the
tree, probable claims with no link, and «лише індекс» claims whose scan has
not been opened yet. Put the `export-md` table into the
case note and attach or save the xlsx next to it.

## Writing reasoning

State the chain, not the conclusion: "Діомид Прокофьев Шульга —
поручитель на шлюбі Тихона 1888 (скан, зн. 293) і на шлюбі Анни
Николаевни 1895 → Діомид, ймовірно, дядько обох → батько Тихона —
Николай Прокофьевич (єдиний вибельський Николай потрібного віку)". Name
what would confirm or refute it (a family list, a confession register).
