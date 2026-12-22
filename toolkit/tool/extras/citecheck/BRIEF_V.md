# Brief: does the cited page back up what the book says?

Site: a public website of "Riddick's Senate Procedure" (1992). For every footnote citation it shows the cited pages of the Congressional Record or Senate Journal (govinfo.gov scans).
An earlier builder only checked that the page NUMBER and DATE match. Nobody checked that the page actually holds what the sentence says. That is your job, for one batch of about 200 citations.

## Your files
`/tmp/claude-0/s/242782356948/scratchpad/ver/b/<batch>_1.txt`, `_2.txt`, … (about 45,000 characters each; Read them all, in order). One entry per citation:
- `### <chapter> <id>`; `[section] … text before >> THE SENTENCE the footnote hangs on <<`
- `CITE:` what Riddick's prints; `SHOWN:` what the site shows; `NOTE:` notes visitors already see
- `«p. N» …` the one or two passages of the shown pages that best match the sentence, picked by a program from the scan's machine text (expect garbled letters). NOT the whole page.

## First pass: decide from the passages
Mark **ok** when the passage shows the event, ruling, order or practice the sentence describes, or plainly the same matter (a footnote often cites one of many examples; it need only be a fair instance of what the sentence says; the wording needn't match).
Everything else is **doubtful**: the passage is about something else, or shows the opposite, or no text.
Don't wave things through: an ok means you saw support. Don't be pedantic either: small paraphrase differences are Riddick's business, not ours.

## Second pass: look at each doubtful one
`cd /tmp/claude-0/s/242782356948/scratchpad/fix/tool` then:
- `python3 item.py <chapter> <cite id> full` : whole text of the shown pages (`png` as a 4th word also saves pictures: Read one if the text is unreadable). For long pages pipe through grep first: `| grep -n -i -C3 'quorum'`.
- `python3 day_search.py YYYY-MM-DD[,…] S 'regex'` : every Senate page of that day matching. `python3 pagefind.py <year>[,<year>] <page>…` : which day holds a page number. `python3 daygrep.py <date> <a page> 'regex'`.
Most doubtful ones turn out fine once you read the whole page: then they are ok. If the page really doesn't hold it, find the right page: the cited day first; then likely misprints (one digit off, digits swapped, neighbour page, same date in another year or session, the other pages in the same footnote). An event that starts on the shown page and ends on the next is ok as it is, unless the shown page has nothing of it.
Read `/tmp/claude-0/s/242782356948/scratchpad/fix/BRIEF_CITE.md` for how to decide and for the wording of notes BEFORE writing any decision. If a citation's only problem is that an existing NOTE is untrue, that is a decision too.
Limit: about 6 tool calls for one citation; then settle it as below.

## What to write
1. `/tmp/claude-0/s/242782356948/scratchpad/fix/dec/<batch>.json` : decisions, ONLY for citations where the site must change (form in BRIEF_CITE.md: ch, id, date, pages, notes, seen, sure). Two kinds:
   - *Right page found elsewhere*: show the right pages, with an orange note saying what Riddick's prints, what is really there, and what is shown now.
   - *Searched and not found*: keep `date` and `pages` exactly as they are now, and add an honest orange note, e.g. "This page is the one Riddick's cites, but it does not show the ruling described: it holds [what it holds]. We searched the Senate's proceedings for the day and did not find it." Only after you read the whole page and searched the day. Never for a mere difference of wording.
   Keep existing true notes word for word in `notes` (it is the COMPLETE list). For Senate Journal pages add `"src":"journal"`.
   If a citation shows more pages than Riddick's cites, or only some of the cited pages matter, leave it.
2. `/tmp/claude-0/s/242782356948/scratchpad/ver/out/<batch>.json` : `{"ok":["quorum 12.0", …], "unsure":[["quorum 13.1","why, in one line"], …]}`. `ok` = supported. `unsure` = you could not settle it (no change made). Every citation in the batch must be in exactly one of: ok, decisions, unsure.
Write both after each input file, so nothing is lost. At the end run `python3 /tmp/claude-0/s/242782356948/scratchpad/ver/acct.py <batch>`: MISSING and NOT IN BATCH must be empty.

Rules: Riddick's own text and citations are never changed, only explained. Don't edit the site's files, don't publish, don't delete anything, don't start other agents, don't message the user. Other helpers work at the same time on the same machine: no loops of downloads, one command at a time.
Final message, short: counts (ok / decisions / unsure), then one line per decision (id: old page → new page, or "not found": what the page holds instead), then the unsure ones.

## If your batch is Senate Journal citations (batches v18, v19, v20)
`item.py` does not print Journal pages. Use `python3 /tmp/claude-0/s/242782356948/scratchpad/ver/jtool.py` instead (run it with no arguments for its three uses: show / page / grep). The Journal is a bare record of actions in small type: a ruling often takes only one line
("The Vice President overruled the point of order"), so accept such a line as support. The same footnote usually also cites the Record for that day: `day_search.py` on that day tells you what happened. The Journal's text columns are sometimes interleaved.
In decisions give `"src":"journal"`, `date`, and `pages` (Journal page numbers), plus `"jrn":"73-2"` (Congress-session). If "number check" says False for a page, look at the picture of it before relying on its number.
