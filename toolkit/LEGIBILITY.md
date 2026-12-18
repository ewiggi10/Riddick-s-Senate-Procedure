# Legibility check: which pages need more than govinfo's own scan

The owner's rules (December 2026, in their words where quoted):
- A cited page is shown exactly as govinfo gives it, only cut out of govinfo's file: "I would prefer you not alter a document other than chopping out the irrelevant pages … The only editing to a pdf should be done for legibility."
- A page hard to read in the original gets a retyped copy beside the untouched scan (README section 6), and only then: "Check for clean scan first before resorting to redoing a page".
- From 2026-12-15, after Adjournment's full check (306 Record pages, every one readable): "going forward can we assume the grey background documents are considered legible? Other sources can still get a legibility check but the grey background ones I think we should consider legible by default and not waste time checking them". So a scan in shades of grey or colour (govinfo's 8-bit JPEG or JPX pictures: the bound Record, the Senate Journal from the Serial Set, the Statutes at Large) is legible by default and is not looked at. Only black-and-white scans (1-bit pictures: Riddick's own pages, JBIG2) are checked. Pages with no picture are typeset text (rules, U.S. Code, the Constitution): nothing to check. If a grey page happens to look unreadable during other work, tell the owner; don't go looking.
- The owner left the judgment of what is readable to Claude and will look through the pages at the end and name any to redo.
- From the chapter after Amendments Between Houses on, no legibility check at all. The owner: "So i do plan on reading this whole thing when its all said and done. With that in mind, would it be faster to skip the readability check entirely? We already do that for the grey ones which is the bulk of the documents, and the rest i can just flag as I go and edit them later." Claude agreed, and the owner: "Yes that's fine. Just keep doing what youre doing and note it for next time." So the owner flags pages while reading; for a flagged page, look for a cleaner copy on govinfo first, else retype it (README section 6). And the black-and-white pages the check was mostly for, Riddick's own, are no longer shown at all (README, top).

## Main session, for one chapter (kept for reference: no chapter gets this check any more)

The chapter's files must hold govinfo's own pictures (cut, never converted: README section 3, "The owner's rule").

1. `python3 legib_pages.py <prefix> $SITE <out>` (from `$W/tool`; `$SITE` is the build's `pub/` or the files read from the chapter artifact; `<out>` a new folder such as `<scratchpad>/legib_<prefix>`). It sorts every page the chapter shows by its picture (`tone`: grey or colour, legible by default; `bw`: black and white, to check; `text`: typeset), draws the pages to check at 150 dpi grey into `<out>/pages/`, and splits them into `<out>/batchNN.txt` of 20. `--all` draws and batches the grey and colour scans too (the full check Adjournment had).
2. Look at the pages to check. A few dozen (Riddick's own pages, typically): look at them yourself. Many: one helper per batch (Agent tool, general-purpose, in the background), each with the brief below.
3. Look again yourself at every page rated `B?`, C or D, and at a few others of each batch. Write your own ratings, where they differ or settle a `B?`, into `<out>/review.json`: `{"rid_p15-1041_3": {"rating": "B", "why": "…"}}`. Write your own ratings of pages you looked at yourself into `<out>/results/main.jsonl` (the helpers' format, below).
4. `python3 legib_collect.py <prefix> <out> [<out>/review.json]`: writes `riddick/<prefix>_legibility.json` (every page, with its kind and rating: A to D, or `default` for a grey or colour scan, `text` for typeset text) and adds the Record pages rated C or D to `riddick/<prefix>_retype_show.txt`. It writes nothing until every page to check is rated once A, B, C or D. It lists hard-to-read pages that are not Record pages separately: retyping is built for Record pages only, so for those look for a cleaner copy (Riddick's pages: the Serial Set's scan of the book, README section 2), else tell the owner.
5. For each Record page rated C or D, look for a cleaner copy of the same page on govinfo first; else retype it (README section 6), then `retype_chapter.py repack`, test and publish.

Adjournment (2026-12-15, before the grey-default rule): all 306 Record pages were checked, by `--all`, in 16 batches by 16 helpers: 225 A, 81 B, none C or D (`riddick/adj_legibility.json`, the earlier format: Record pages only, no `kind`). Its 25 black-and-white pages (Riddick's own) were not checked; the owner asked for no more changes to Adjournment. What the helpers saw that is in the printing itself, not the scan (nothing to retype): vol. 124 p. 31488, a figure that never printed ("adjourned for … seconds"); vol. 53 p. 3760, a broken figure in "(H. DOC. NO. 855.)"; vol. 117 p. 12858, a "20" that looks like "2C"; vol. 62 p. 7967, "Lenroot" that looks like "Leuroot"; vol. 135 p. 16959, black boxes that are in govinfo's file.

Amendments Between Houses (2026-12-15, under the grey-default rule): its 307 black-and-white pages (Riddick's own, in its 15 cross-references to other chapters) were checked in 16 batches by 16 helpers: 290 A, 15 B, 2 `B?`, settled in `riddick/abh_legibility_review.json`. P. 436: footnote 25 is cut off at the foot of the scan but still reads "Mar. 3, 1913, 62-3, Record, p. 4673": B. P. 185 ("Appropriations"): C, type drops out along the right edge and footnote 190's figures are uncertain; the Serial Set's scan of the book is clean there ("3255–59", "May 6 and 15, 1914"), so the page was cut from it instead (`GPO_HARD`, README section 2) and rated A. Also cut off at an edge in the scan but readable: p. 153 footnote 4 (left edge), p. 262 footnote 62. In all (`riddick/abh_legibility.json`, 620 pages): 291 A, 16 B, 308 grey by default, 5 typeset; nothing to retype (`riddick/abh_retype_show.txt` lists none). The same day all of these pages of Riddick's were taken off the chapter (README, top), so none of them shows now.

## Brief for a rating helper

Fill in `<out>` (the folder `legib_pages.py` made), `<batch>` (for example `batch03`) and `<W>` (the work folder).

---
Legibility check of scanned pages

The owner reads old Senate documents on a website that shows govinfo's original scans. A page that is hard to read may get a retyped copy (slow, careful work), so only pages that really need it should get one. Your job: rate how readable each page of your list is, as a reader would see it on screen with zoom.

Your list: `<out>/<batch>.txt`, one page key per line.
- `<out>/pages/<key>.png`: the original scan at 150 dpi (a Record page is about 1250 x 1660 pixels). Open each with the Read tool.
- `python3 <W>/tool/legib_zoom.py <out> <key> <x0> <y0> <x1> <y1> <out>/zoom/<key>_a.png` makes a 2x close-up of part of a page (a pixel box of the page picture); then Read it. Put close-ups only in `<out>/zoom/`, named after the page key.

For each page:
1. Open the whole page. Look for areas where the type is faint or washed out, broken (letters missing pieces across many words), smeared or blotted, filled in (letters merged into blobs), blurred, or covered by stains, show-through or a fold. A grey or yellowed background and the odd speck are not problems if the type itself is clear.
2. Make one or two close-ups of the worst-looking part (and, if the page is all alike, of any dense small type such as a vote list or a quotation in small print). Try to read a few lines there word by word.
3. Rate it:
   - A: clear. Every line reads easily.
   - B: readable. Some broken or faint letters or specks, but every word can be made out without real effort.
   - C: hard. In some lines or a passage, words take real effort or guessing to make out, even zoomed in.
   - D: very hard. Large parts can't be read reliably.
   When unsure between B and C, write `B?` (someone will look again). Judge the type, not the page's age or colour. A fault in the printing itself (a figure that never printed, a broken letter in the type) is not the scan's: say so in "why", and rate the scan.

Write your results to `<out>/results/<batch>.jsonl`, one line per page, in your list's order:
`{"key": "<key>", "rating": "B", "why": "<at most 15 words>", "where": "<worst area, e.g. right column bottom, or ->"}`

Rules: change no file except your results file and your close-ups. Do not open any other folder. Rate every page on your list. Reply at the end with at most 6 lines: how many pages per rating, and the keys rated C, D or B?.
---
