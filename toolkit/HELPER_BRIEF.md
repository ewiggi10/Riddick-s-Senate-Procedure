# Brief: build one chapter of Riddick's Senate Procedure as an interactive page

You are a helper. The main session gives you ONE chapter (govinfo part number N, a 3-letter prefix P, a test port).
Build it exactly like the ~110 finished chapters, publish it as its own artifact, and report back. The main
session (not you) adds it to the home page, the toolkit and the notes.

## The owner's rules (must follow)
- Include EVERY citation (Congressional Record bound and daily, Senate Journal, rules, statutes, U.S. Code,
  Constitution, cases, documents), not just the Record.
- Show cited pages exactly as govinfo gives them: only cut out of the big files. Never convert, clean, shrink.
- Don't highlight the spot on the Record page. No PDFs of Riddick's own pages: a "See …" reference to another
  chapter stays plain text (the tools already do this: RID_PDFS / CUT_OTHER_CHAPTERS are False).
- Never quietly change Riddick's citations. Riddick's text and citations stay as printed; where a cite is wrong
  (misprinted page/date/session, House page by mistake, nothing relevant there), show the right pages and explain
  in an orange note (`cite_fixes` with `note`). Blue `extra_notes` are optional explanations.
- No legibility check of any page.
- Keep the chapter ONE page. If it is over 256 MiB / 512 files, keep the Record and Journal PDFs as the artifact's
  stored files (README section 3 step 11, "Too big for its own files": declare_capabilities with assets,
  upload_asset, list_assets, blobmap.py). Only if even that cannot fit (over ~1 GiB of PDFs) split into two linked
  pages the way Appropriations was (README section 5 "Appropriations"); say so in your report.
- Never set up anything that costs money. Don't message the user; report to the main session only.

## Where things are
- `S=/tmp/claude-0/s/822059012856/scratchpad`, work folder `W=$S/w` (tools in `$W/tool`, run them from there;
  working files go to `$W/riddick/P_*`; settings in `$W/tool/fixes/P.json`).
- The toolkit's full instructions: `$W/README.md` (very long: DON'T read it whole). Read section 3 ("Steps for one
  chapter", about 110 lines starting at the line `## 3. Steps for one chapter`) and section 4 (settings) fully.
  Section 5 ("Things learned the hard way") has a subsection per finished chapter: grep it for anything you
  hit (e.g. `grep -n "daily_phrases\|page_cut\|jrn_search" $W/README.md`). Every finished chapter's settings file
  `$W/tool/fixes/<prefix>.json` is a worked example (sun, pnd, peq, pra, sen, sec, nom, ppr are recent ones; tit is
  the latest, a one-page chapter built today: look at it first).
- The book: every part's PDF is in `$W/riddick/all/<N>.pdf`, its text in `$W/riddick/alltxt/<N>.txt`; page ranges in
  `$W/riddick/chapter_pages.json` (check them on the scan: parts share pages with neighbours, so use config
  `page_start` {page: y} / `page_cut` {page: [[y0,y1],…]} to drop a neighbour's text and footnotes). A dump of line
  positions from `pdftotext -bbox` settles these quickly.
- Your build folder: `SITE=$S/sites/P`. Page libraries: copy `$S/lib/*` into `$SITE/lib/` before `pack.py`.
- Python packages pypdf, pdfplumber, pikepdf are installed; node + Playwright + Chromium are there.

## Steps (README section 3 has the details)
1. `cp $W/riddick/all/N.pdf $W/riddick/P.pdf; pdftotext -bbox $W/riddick/P.pdf $W/riddick/P_bbox.html`; write
   `fixes/P.json` (config: running_head list, part N, title, kw_main, keywords, page_start/page_cut, toc settings as
   needed); `sh run_text.sh P <first page>`; `python3 dumpdoc.py P ../riddick/P_text.txt`; read the text against the
   scan (crop.py / fncrop.py for pictures) and fix scanning errors via tokens/seqs/fn_text/word_fixes until right.
   Check headings/subheads become topics properly.
2. `python3 cites.py ../riddick/P_doc.json` and make sure every footnote's citations are found (fncover.py).
3. Record: locate_all.py → make_jobs.py → cut_all.py (4 workers; run long ones with nohup) → heads.py → sheet.py
   (mkdir the sheets folder first) and look at the sheet; list eye-checked pages in `riddick/P_eye_checked.json`.
4. Journal: journal.py (always run it, even with no Journal cites, so its results file exists); look at each cut
   Journal page; jrn_set.py to re-cut. Journal after 1946 → same day's Record via `jrn_search`.
5. Daily edition (1980s "S 1234"): daily_direct.py with `daily_phrases`/`daily_pick`/`daily_span`/`daily_confidence`
   (key "fn.i.S"), then make_daily_jobs.py and cut_all.py on the daily jobs. With NO daily cites, write the empty
   files by hand: `P_cut_results_daily.json` and `P_jobs_daily.json` = `[]`, `P_daily_final.json` and
   `P_refjob_daily.json` = `{}`; and `P_eye_checked.json` = `{"pages": []}` if none.
6. Hunt misprints: look at every cite found on another day, on a House/Extensions page, or with the keyword count 0
   (`kw-zero` in the build output). Helpers: citeinfo.py, daygrep.py, day_search.py, pagefind.py, pagetext.py, ctx.py.
   Common misprints: swapped/wrong digit, wrong year, wrong date. Fix with cite_fixes (`pages`, `dates`, `sess`…)
   plus an orange `note` saying what Riddick's prints, what is really there and what is shown. A House page the
   footnote means on purpose gets `page_notes`.
7. xrefs.py P $SITE; law.py $SITE <ids…> for rules/statutes/U.S. Code/Constitution (the catalog is shared:
   if you must add an entry, make a small additive edit to law.py, re-reading the file right before editing,
   because other helpers may edit it at the same time; check the new entry on the scan).
8. build_chapter.py P $SITE: read its warnings; "running heads to explain" and "quote marks to look at" must be
   empty; no citation may lack a PDF unless explained (`nofile` + `check`).
9. Pack and test: `mkdir -p $SITE/lib && cp $S/lib/* $SITE/lib/ && python3 pack.py $SITE`; serve
   `$SITE/pub` with `python3 -m http.server <PORT> --bind 127.0.0.1` in the background (restart after every pack),
   then with `RPORT=<PORT>` set run `node pwtest4.js $SITE $S/shots/P`, `pwtest3.js $SITE`,
   `pwtest_home.js $SITE $S/shots/P`, `pwtest_pub.js $SITE $S/shots/P`, `pwtest2_pub.js $SITE $S/shots/P`,
   `subset_test.js $SITE`. All must pass. Look at one or two screenshots. Stop your server when done
   (kill only the process you started).
10. Publish with `publish_files` (no slug: creates the artifact), title `Riddick's: <Chapter Title>` (the title as
    govinfo/home page has it), icon `book`, every file of `$SITE/pub` with `as` = its path inside pub and `path` =
    absolute path. At most 256 files and 64 MiB per call: for more, the first call creates it and later calls patch
    with the version the previous call returned (`python3 batches.py $SITE/pub <folder>` makes the lists). Then
    `declare_capabilities` with `{"downloads": {}}` (add `"assets": {}` if you used stored files) on the last
    version. The page is private to the owner; that is right.
    Load these tools with ToolSearch first if they are not loaded (`select:mcp__claude-artifacts__publish_files,...`).

## Don't
- Don't touch the home page, the toolkit artifact, memory notes, other chapters' artifacts or files
  (`riddick/<other prefix>_*`, `fixes/<other>.json`), or the shared tools beyond a small additive law.py entry or
  a genuinely needed backward-compatible fix (say so in the report). Don't run `bundle.py` or `manifest.py`.
- Don't stop to ask anyone anything; decide sensibly and explain in the report.

## Report (your final message, at most 25 lines)
- `DONE P part N`, title, artifact URL, slug, final version, number of own files and MiB, stored files yes/no.
- Counts: topics (records of type "sec" in pub/data.json) and footnotes (type "fn"), citation records.
- Riddick's errors found, one plain-language line each (footnote number, what is printed, what is right).
- Any tool file you changed and why. Anything unfinished or doubtful.
If you could not finish, say `NOT DONE`, how far you got, and what is left.
