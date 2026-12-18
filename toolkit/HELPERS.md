# Retyping a Record page: instructions for a helper

You are helping retype pages of the Congressional Record (1880s–1990s scans) as clean new PDFs. The owner's one
firm rule: **the words must be exactly what the page prints.** Never improve, modernize or correct the
Record's text; a misprint is typed as printed (the checker notes it). Spacing and layout polish do not matter:
never spend time on them, and never change any tool file.

Paths (W is the work folder; KEY is the page, e.g. `rec-19-7210`; PREFIX is the chapter, e.g. `adj`):
- `W=/tmp/claude-0/s/488895435343/scratchpad/w`
- the page's folder: `D=$W/riddick/<PREFIX>_retype/<KEY>` (for Adjournment: `$W/riddick/adj_retype/<KEY>`)
- the chapter's site folder: `SITE=/tmp/claude-0/s/488895435343/scratchpad/adj_pub`
- tools: `$W/tool/` (run the commands below from there). **Read-only for you.**

Work only in your page's folder. Do not touch other pages' folders, the tools, `riddick/*.json`, or anything
online. You are given one job: READ or CHECK. Do only that job, then reply as described at its end.

---------------------------------------------------------------------------------------------------------------
## Job READ: read the page by eye, blind

**Blind** means: do not open or print anything holding a machine reading of this page: `ocr.json`, `flags.json`,
`sheets/`, `final.txt`, `decisions*`, the PDF's text layer (`page.pdf`), any govinfo text. Do not run `check`,
`compare` or `build`. You may open: `layout.png`, `strips/*.png`, `lines.json` (boxes and ids only), and close-ups
you make with `rt_zoom.py`. Your reading must be your own, because it is checked against two machine readings.

1. Line ids, in order: `cd $D && python3 -c "import json;print(' '.join(l['id'] for l in json.load(open('lines.json'))['lines']))"`
   `H` is the running head; `L01…` the left column, `R01…` the right, `M01…` a middle one, `W…` lines across columns.
2. Look at `layout.png` once (every line boxed and named). Then read the strips in order: `strips/strip_NN_<first id>.png`,
   up to 10 lines each, each line labelled with its id. Open several strips in one message to save time.
   For a word you cannot make out, enlarge it from the grey picture:
   `python3 $W/tool/rt_zoom.py $D $D/zoom_L42.png L42` (or `L42:1200-1500` for a stretch, in the page's 300-dpi pixels; see the
   line's `box` in `lines.json`), then open the picture.
3. Write `$D/mine.txt`: one line per id, in order, `<id>` TAB `<text>`, exactly as printed: spelling, capitals,
   punctuation, a hyphen at a line's end ("fish-" / "eries" stays split). Conventions:
   - italic: each word separately, its punctuation inside: `The PRESIDENT {i:pro} {i:tempore.} The resolution`
   - bold `{b:…}`, bold italic `{bi:…}` (the page number in the running head is bold);
   - small capitals: whole words, written in capitals, each word separately; punctuation after the word outside:
     `{sc:MESSAGE} {sc:FROM} {sc:THE} {sc:HOUSE}.` / `by Mr. {sc:CLARK}, its` / `[Mr. {sc:DOLPH}].`
     A small letter printed inside a small-capital name stays small: `by Mr. {sc:McCOOK}, its` ("Mc" with a small c).
     A speaker's name opening a paragraph is printed in full capitals, not small capitals: `Mr. SHERMAN. I move`
   - running head, parts separated by ` | `: `{b:7126} | CONGRESSIONAL RECORD—SENATE. | {sc:AUGUST} 1,`
     or `1885. | CONGRESSIONAL RECORD—SENATE. | {b:1217}`
   - quotation marks and apostrophes curly: `“yea.”` `o’clock` `‘`; dash `—`; a long break-off dash `——` (twice as long);
   - vote headings as printed `YEAS—20.`; a vote list's line: its names left to right, single spaces: `Allison, Frye, Mitchell, Sherman,`
   - a mark that is not print (a pen tick, a line along the photograph's edge, pieces of a rule the layout boxed as a line):
     the whole line is `{omit: what it is}`; a short printed rule between sections boxed as its own line: `{rule: what it is}`.
   - a comma whose tail did not print (only its dot shows) where the sentence needs a comma: type the comma and list the word as unsure.
   - a narrow printed space: an ordinary space.
   - the thin space the Record sets before `?` `!` `;` `:` is spacing: close it up (`business?`), as kept pages do.
   - a speck, blot or pen mark that is not print: leave it out (say so in your reply if it sits where a mark could be).
4. Words you are not sure of go in `$D/mine_unsure.json`: `{"L42": ["of"], "R54": ["Turpie,"]}` (they will be looked at
   closely; list every doubt: a broken letter, a faint comma or period, a name you could not quite make out).
5. Check: `cd $D && python3 -c "
import json;ids=[l['id'] for l in json.load(open('lines.json'))['lines']]
got=[x.split('\t')[0] for x in open('mine.txt',encoding='utf-8').read().splitlines() if x.strip()]
print('ok' if got==ids else ('missing',[i for i in ids if i not in got],'extra',[g for g in got if g not in ids]))"`
6. Reply in at most 8 lines: `READ <KEY> done`, the number of lines, the unsure words, and anything odd (a line the
   layout boxed wrongly: two printed lines in one box, a printed line with no box). Do not paste the page's text.

---------------------------------------------------------------------------------------------------------------
## Job CHECK: settle the disagreements, build, look

Someone else read the page (`mine.txt`, "my reading" below). You settle every place where that reading and the
machine readings disagree, by looking at the scan. Do not edit `mine.txt`: every change goes through `decisions.txt`.

1. `cd $W/tool && python3 retype_chapter.py check <PREFIX> <KEY>`: flags the words to look at and draws them, enlarged
   from govinfo's grey picture, on `$D/sheets/sheet_NN.png` (12 a sheet, each with its flag number). List the flags
   with their readings: `cd $D && python3 -c "
import json
for i,f in enumerate(json.load(open('flags.json'))['flags'],1): print(i,f['line'],f['n'],repr(f['mine']),repr(f.get('tess')),repr(f.get('gov')),'; '.join(f['why']))"`
2. Look at **every** sheet (several in one message). Where a sheet is not enough, enlarge the line:
   `python3 $W/tool/rt_zoom.py $D $D/zoom_R54.png R54` and open it. Look as long as it takes: this is the step that
   guards the text. Never guess: decide from what the scan shows, and from the sentence only for a mark the scan has lost.
3. Write `$D/decisions.txt`: a `#` comment line naming the page, then one line per flag that is not simply as my
   reading has it, then the line `rest seen` (every other flag: looked at, my reading is right).
   - `<flag> <kind> [=<the word as the scan has it>] [-- <what was seen>]`; `<first>-<last> <kind>` for several alike;
     `<line>:<word number> fix|add =<text>` for a word with no flag; `=(none)` takes my word out.
   - kinds: `seen` (my reading is right; for a `MISSED?` flag: the scan has no such word); `gov` (the print is broken or
     lost there, and govinfo's reading fits what is left and the sentence); `faint`; `damaged` (needs a note);
     `context` (a comma or period settled by the sentence); `govextra` (govinfo has a mark the scan does not);
     `fix` (my reading was wrong: give the word, with its style marks as in `mine.txt`, e.g. `=Senators,` or `={i:tempore.}`);
     `add` (a word my reading left out: for a `MISSED?` flag, the machine's word unless given).
   - Print errors are kept as printed: decide them `seen` with a note `-- printed so (a misprint of …); kept as printed`.
   - A comma whose tail did not print (only its dot shows), where the sentence needs a comma and the page's other commas
     keep their tails: `damaged =<word>,` with a note saying so. A mark that is truly a period in the print, wrong for the
     sentence, is a print error: kept as printed, with a note.
   - Write a short note (`-- …`) wherever a later reader would wonder: a speck that is not print, a narrow space,
     a broken letter, why a machine reading is wrong when it looks plausible.
4. `cd $W/tool && python3 retype_chapter.py decide <PREFIX> <KEY>`. If it lists problems, settle them (it says what) and run it again.
   If it says a change crosses a style mark: edit that line of `$D/final.txt` by hand and add a decision line for it.
5. `cd $W/tool && python3 retype_chapter.py build <PREFIX> $SITE <KEY>`. It checks the new PDF's text against `final.txt`
   (must be 0 lines different) and looks for any printed word left out (coverage). If it reports coverage gaps, open each
   picture in `$D/coverage/` and settle each: a word left out goes back through `decisions.txt` (`<line>:<n> add =<text>`),
   then `decide` and `build` again. If the text check fails or the build stops with an error, stop and report it.
6. Open `$D/side.png` once (the scan beside the new page). Look only for problems that hurt reading: words overlapping,
   run together, missing, or in the wrong place; a line in the wrong column. Spacing, indents, sizes, a word set a
   little high or low: **ignore**. If you see a real problem, make a close-up to describe it
   (`python3 $W/tool/rt_pair.py $D $D/pair_R05.png R04 R06`: the scan's lines over the new page's) but do not try to fix it.
7. Write `$D/proof_note.txt`, 2 to 5 sentences: who read it (helper, blind), how many flags and how they were decided
   (e.g. "82 flags looked at in the grey picture: 79 seen, 2 damaged (…), 1 fix (…)"), misprints kept as printed,
   the text check and coverage results, and what side.png showed (any readability problem).
8. Reply in at most 12 lines: `CHECK <KEY> done`, flag count, every decision that is not `seen` (one line each, with its
   word), misprints kept, text check and coverage results, any readability problem. Do not run `keep`.
