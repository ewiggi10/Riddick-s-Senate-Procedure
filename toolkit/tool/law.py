"""Senate rules, statutes and the Constitution: one shared citation record for each source, in any chapter.

Riddick's 1992 edition cites the rules and laws as they stood in 1992. Those editions are not on govinfo.gov, so each
source is cut from the closest edition there: the 1995 Senate Manual (SMAN-104) for the Standing Rules and the
Constitution, the 1994 U.S. Code, and the Statutes at Large.

Ids: rule-XXII, cba-305 (Budget Act section), usc-2-198 (title-section), stat-84-1193 (volume-page),
const-1-5 (article-section). build_chapter.py adds a record only for the sources a chapter cites.

Make a source's PDF (once; it goes into <site>/law/<id>.pdf):
    python3 law.py <site folder> rule-XXII usc-2-198 ...
A source that is not in the tables below needs a line added to SOURCES (where to cut it from), and a subject.
"""
import shutil, io, json, os, re, subprocess, sys, urllib.request

GOV = "https://www.govinfo.gov"

# Standing Rules of the Senate: each rule is one part ("granule") of the 1995 Senate Manual.
RULES = {  # numeral: (SMAN-104 part, subject)
    "I": ("pg1-2", "Appointment of a Senator to the Chair"), "II": ("pg2", "Presentation of credentials and questions of privilege"),
    "III": ("pg4", "Oaths"), "IV": ("pg4-2", "Commencement of daily sessions"), "V": ("pg5", "Suspension and amendment of the rules"),
    "VI": ("pg5-2", "Quorum—Absent Senators may be sent for"), "VII": ("pg6", "Morning business"), "VIII": ("pg7", "Order of business"),
    "IX": ("pg8", "Messages"), "X": ("pg8-2", "Special orders"), "XI": ("pg9", "Papers—Withdrawal, printing, reading of, and reference"),
    "XII": ("pg10", "Voting procedure"), "XIII": ("pg10-2", "Reconsideration"),
    "XIV": ("pg11", "Bills, joint resolutions, resolutions, and preambles thereto"), "XV": ("pg13", "Amendments and motions"),
    "XVI": ("pg14", "Appropriations and amendments to general appropriations bills"),
    "XVII": ("pg16", "Reference to committees; motions to discharge; reports of committees; and hearings available"),
    "XVIII": ("pg18", "Business continued"), "XIX": ("pg18-2", "Debate"), "XX": ("pg19", "Questions of order"),
    "XXI": ("pg20", "Session with closed doors"), "XXII": ("pg20-2", "Precedence of motions"),
    # Credentials and Oath of Office (2026-12-17): the rule on the privilege of the floor
    "XXIII": ("pg22", "Privilege of the floor"),
    "XXIV": ("pg23", "Appointment of committees"), "XXV": ("pg24", "Standing committees"), "XXVI": ("pg39", "Committee procedure"),
    "XXX": ("pg52", "Executive session—proceedings on treaties"),
    # Campaign Expenditures (2026-12-16): the rules its quoted Rule XLI names
    "XXVII": ("pg49", "Committee staff"), "XXVIII": ("pg50", "Conference committees; reports; open meetings"), "XXXIV": ("pg56", "Public financial disclosure"),
    "XXXVII": ("pg66-2", "Conflict of interest"), "XLI": ("pg75", "Political fund activity; definitions"),
    # Closed Doors (2026-12-16): the rules on closed sessions
    "XXIX": ("pg51", "Executive sessions"), "XXXI": ("pg53", "Executive session—proceedings on nominations"),
    # Committee on Ethics (2026-12-16): the code of official conduct, Rules XXXIV-XLII, which the chapter quotes
    "XXXV": ("pg58", "Gifts"), "XXXVI": ("pg66", "Outside earned income"),
    "XXXVIII": ("pg71", "Prohibition of unofficial office accounts"), "XXXIX": ("pg72", "Foreign travel"),
    "XL": ("pg73", "Franking privilege and radio and television studios"), "XLII": ("pg77", "Employment practices"),
    # Floor Privileges (2026-12-17): the rule on the Senate Chamber and the Senate wing, whose paragraph 2 the chapter quotes
    "XXXIII": ("pg55-2", "Senate Chamber—Senate wing of the Capitol"),
}
RULE_PAGES = {"XXXI": [1, 2], "XXIV": [1, 2], "XXXIV": [1, 2], "XXXVII": [1, 2, 3, 4, 5, 6]}   # Committee on Ethics quotes the whole of Rule XXXVII: its paragraph 12 ends on the sixth page   # the part's PDF pages to keep (default: all). Rule XXV's part runs 16 pages; Appropriations needs paragraph 1(b).
# Where a rule sits in its PDF (the Manual's parts start and end mid-page). Checked by reading each PDF.
RULE_WHERE = {
    "IV": "Rule IV starts on the first page, after Rule III.",
    "VII": "Rule VII starts on the first page; its paragraphs 4–6 are on the second page, where Rule VIII begins.",
    "VIII": "The first page starts with the end of Rule VII (paragraphs 4–6); Rule VIII follows on the same page, and Rules IX and X are on the second page.",
    "IX": "Rule IX is on this page, followed by Rule X.",
    "XII": "Paragraph 4, on unanimous consent for a final vote on a specified date, is at the bottom of the page.",
    "XIV": "Rule XIV starts on the first page, after the end of Rule XIII. Paragraphs 4–8 are on the second page; paragraphs 9 and 10 and the start of Rule XV are on the third.",
    "XVI": "Paragraph 4 begins at the bottom of the first page.",
    "XX": "Rule XX starts halfway down the first page.",
    "II": "Rule II starts in the lower half of the first page (Manual p. 2), after the end of Rule I. Paragraphs 1 and 2 are on that page; paragraph 3, with the recommended forms of the certificates of election and appointment, starts at its foot and runs to the end of the second page (p. 3). The third page (p. 4) begins Rule III.",
    "XXIII": "Rule XXIII starts in the lower half of the first page (Manual p. 22), after the end of Rule XXII, and ends on the second page, where Rule XXIV begins. “Senators elect” are in its list of persons admitted to the floor, on the first page.",
    "XXII": "Rule XXII starts on the first page, after the end of Rule XXI. Paragraph 1 lists the motions in their order of precedence; paragraph 2 is the cloture rule.",
    "XXV": "The first page holds the end of Rule XXIV (its paragraphs 2–4); Rule XXV begins halfway down that page and runs to the last page, where Rule XXVI begins. Paragraph 1(b), on the Committee on Appropriations and the bills referred to it, is near the top of the second page.",
    "XXVI": "The first page starts with the end of Rule XXV; Rule XXVI begins halfway down it and runs to the last page, where Rule XXVII begins. Paragraph 7(a), on committee voting, is near the middle of the rule; paragraph 10(a), on committee records, near its end.",
    "XXVII": "The first page starts with the end of Rule XXVI. Rule XXVII begins halfway down that page; paragraph 4, on the use of employees of other agencies by committees, is at the top of the second page, where Rule XXVIII begins.",
    "XXVIII": "The first page starts with the end of Rule XXVII. Rule XXVIII begins halfway down that page with paragraph 1, on presenting conference reports, and paragraph 2, on matter not committed to the conferees; paragraph 3 runs on to the second page, which holds paragraphs 4 (printing of reports and the explanatory statement), 5 (division of debate time) and 6 (open conference meetings), and the start of Rule XXIX. The Manual's footnote 19 says paragraph 1 was amended by S. Res. 28, 99–2, Feb. 27, 1986 (the words “when available on each Senator's desk”).",
    "XXXIV": "Rule XXXIV starts near the top of the first page and ends on the second.",
    "XXXVII": "The first page starts with the end of Rule XXXV and Rule XXXVI; Rule XXXVII begins near the bottom of that page. Paragraph 11, on who an employee's supervisor is, is on the last page shown.",
    "XLI": "Rule XLI starts at the top of the first page and ends at the top of the third, where Rules XLII and XLIII follow.",
    "XXIX": "The first page starts with the end of Rule XXVIII. Rule XXIX begins near the bottom of that page, and paragraph 2 at its foot; paragraphs 3–6 are on the second page, where Rule XXX begins. In this 1995 edition paragraph 5 also names employees and committees, wording added by S. Res. 363 of October 8, 1992 (the Manual's footnote 20 says so); Riddick's quotes the earlier wording.",
    "XXXI": "The first page starts with the end of Rule XXX. Rule XXXI begins near the bottom of that page; paragraph 2, on closed executive sessions, is at the top of the second page.",
    # Committee on Ethics (2026-12-16)
    "XXXV": "Rule XXXV starts low on the first page, under the end of Rule XXXIV, and runs to the last page, where Rules XXXVI and XXXVII begin. This 1995 edition prints the gift rule as rewritten by S. Res. 158 of July 28, 1995, effective January 1, 1996 (the Manual's footnote 25 says so): it is much longer than, and differs throughout from, the rule as Riddick's prints it.",
    "XXXVI": "The page starts with the end of Rule XXXV. Rule XXXVI, one paragraph, is in the middle of the page, and Rule XXXVII begins under it. The Manual's footnote 28 says the earlier Rule XXXVI was repealed by S. Res. 512 (Dec. 14, 1982) and the new language established by S. Res. 192, 102–1, Oct. 31, 1991.",
    "XXXVIII": "Rule XXXVIII starts low on the first page, under the end of Rule XXXVII, and ends on the second page, where Rule XXXIX begins.",
    "XXXIX": "The first page starts with the end of Rule XXXVIII; Rule XXXIX follows on the same page and ends on the second page, where Rule XL begins.",
    "XL": "The first page starts with the end of Rule XXXIX; Rule XL follows and ends on the third page, where Rule XLI begins.",
    "XLII": "The page starts with the end of Rule XLI. Rule XLII is in the upper half of the page, and Rule XLIII begins under it.",
    # Committees (2026-12-16)
    "XXIV": "The first page holds the end of Rule XXIII (the list of those admitted to the floor); Rule XXIV begins near its bottom, and paragraphs 2–4 are at the top of the second page, where Rule XXV begins.",
    "XXXIII": "The first page holds the end of Rule XXXI and all of Rule XXXII; Rule XXXIII begins near its foot, and its paragraph 2, on the Committee on Rules and Administration's rules for the Senate wing and the reporters' galleries, starts there and ends at the top of the second page, where Rule XXXIV begins.",
    "XXX": "The first page starts with the end of Rule XXIX. Rule XXX begins near the bottom of that page and runs on to the second page, where Rule XXXI begins.",
}
LAWNOTE_RULE = ("Riddick's 1992 edition was written under the Standing Rules as they stood then. That edition of the rules is not on "
                "govinfo.gov, so this is the rule's text from the 1995 Senate Manual, the closest edition there. The wording may differ in places.")

# Congressional Budget Act sections, as printed in the 1994 U.S. Code (the Act's own text of 1992 is not online as one text).
# Values: (U.S. Code section, the granule's name after "USCODE-1994-title2-", subject, a note on what to read there).
CBA = {"305": ("636", "chap17A-subchapI-sec636", "Provisions relating to consideration of concurrent resolutions on the budget",
               "Subsection (b) limits debate and divides control of the time, as an ordinary time agreement would."),
       "310": ("641", "chap17A-subchapI-sec641", "Reconciliation", "Subsection (e)(1) applies section 305's debate rules (2 U.S.C. 636) to reconciliation bills."),
       "904": ("621 note", "chap17A-sec621", "Exercise of rulemaking powers; waivers in the Senate",
               "The Code prints section 904 as a note under 2 U.S.C. 621, headed “Exercise of Congressional Rulemaking Power,” in the left column of this page. "
               "Subsections (b) and (c) say how the Act's provisions may be waived or suspended in the Senate."),
       # Appropriations, block 1 ("what the Congressional Budget Act of 1974 defines as budget authority") and block 55 (new spending authority).
       "3": ("622", "chap17A-sec622", "Definitions",
             "Section 622 starts in the right column, under the heading “§ 622. Definitions.” Paragraph (2)(A) defines “budget authority” as the authority provided by Federal law to incur financial obligations; the list goes on to the next page."),
       "401": ("651", "chap17A-subchapII-sec651", "Bills providing new spending authority",
               "Subsection (c), in the right column, defines “new spending authority” and “spending authority.”")}
# Cloture Procedure, block 143 ("An amendment in violation of Section 301 of the Congressional Budget Act ...")
CBA["301"] = ("632", "chap17A-subchapI-sec632", "Annual adoption of concurrent resolution on the budget",
              "Section 632 begins low in the left column of the first page, under the heading “§ 632. Annual adoption of concurrent resolution on the budget,” and runs on over the next pages; the notes after it give its history.")
CBA_PAGES = {"904": [3], "3": [1, 2], "401": [1]}     # the granule's PDF pages to keep (default: all)
LAWNOTE_CBA = ("The Budget Act as it stood in 1992 is not online as one text, so this is the section as printed in the 1994 edition of the "
               "U.S. Code, the closest edition on govinfo.gov. The Code numbers the Act's sections differently (section 305 of the Act is 2 U.S.C. 636).")

# Other U.S. Code sections, Statutes at Large pages and Constitution sections.
USC = {("2", "198"): dict(granule="USCODE-1994-title2-chap6-sec198", heading="Adjournment", code_page=205,
                          where="Section 198 starts in the first column, under the heading “§ 198. Adjournment”; the notes after it give its history.",
                          note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov."),
       ("1", "103"): dict(granule="USCODE-1994-title1-chap2-sec103", heading="Enacting or resolving words after first section", code_page=3,
                          where="Section 103 is on this page, under the heading “§ 103. Enacting or resolving words after first section”: “No enacting or resolving words shall be used in any section of an Act or resolution of Congress except in the first.”",
                          note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")}
STAT = {("84", "1193"): dict(granule="STATUTE-84-Pg1140", pdf_page=54, act="Legislative Reorganization Act of 1970",
                             law="Pub. L. 91-510", first_page=1140, section="461",
                             subject="Section 461: the yearly August adjournment, now 2 U.S.C. 198",
                             where="Section 461, which rewrote section 132 of the Legislative Reorganization Act of 1946 (2 U.S.C. 198), is on this page."),
        # Amendments, footnote 644. shown_page: the page cut when the printed page is wrong; misprint: the orange note saying so.
        ("61", "637"): dict(granule="STATUTE-61-Pg633", pdf_page=2, shown_page=634, act="Act of July 30, 1947, ch. 388",
                            law="Pub. L. 80-278", first_page=633, section="1",
                            subject="Title 1 of the U.S. Code enacted into law, including § 103 (1 U.S.C. 103)",
                            where="Section 103 of title 1, “No enacting or resolving words shall be used in any section of an Act or resolution of Congress except in the first,” is on this page.",
                            misprint="Riddick's prints “61 Stat. 637,” but the section quoted (1 U.S.C. 103) is on page 634 of volume 61, as Riddick's own page 226 says "
                                     "(“July 30, 1947, ch. 388, 61 Stat. 634”). Page 637 has other sections of the same Act, on printing the Code. So page 634 is shown.")}
# Appropriations, footnotes 10-12 (title 31 is in subtitles, so the granule names carry "subtitleII")
_T31 = "USCODE-1994-title31-subtitleII-chap11-sec"
USC[("31", "1105")] = dict(granule=_T31 + "1105", heading="Budget contents and submission to Congress", code_page=70,
                           where="Section 1105 starts on the first page, near the foot of the right-hand column, under the heading “§ 1105. Budget contents and submission to Congress”; subsection (a) lists what the President's budget must contain. The notes after the section run to the last page.",
                           note="Riddick's cites this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("31", "1107")] = dict(granule=_T31 + "1107", heading="Deficiency and supplemental appropriations", code_page=78,
                           where="Section 1107 is in the left-hand column, under the heading “§ 1107. Deficiency and supplemental appropriations”: “The President may submit to Congress proposed deficiency and supplemental appropriations …”",
                           note="Riddick's cites this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("31", "1105_1107")] = dict(granules=[(_T31 + "1105", None), (_T31 + "1106", [2])], granule=_T31 + "1105", heading="Budget, supplemental estimates, and deficiency and supplemental appropriations",
                                code_page=70, sec_label="§§ 1105–1107", copy="31 U.S.C. §§ 1105–1107 (1994)", save="31-USC-1105-1107-1994.pdf",
                                where="Section 1105 starts on the first page (page 70 of the Code); section 1106, on supplemental budget estimates and changes, starts on page 77; section 1107, on deficiency and supplemental appropriations, is on page 78.",
                                note="Riddick's cites this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")

# Statutes pages filled from a file (Appropriations, footnote 4: 41 pages), keyed "volume-page". Entries may also carry
# copy (the Copy text, for resolutions with no section), cited (Riddick's labels), pdf_pages/shown_pages (more than one page).
for _k, _v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stat_extra.json"), encoding="utf-8")).items():
    STAT[tuple(_k.split("-"))] = _v
# Public Laws cited by number only ("Pub. L. 86-118"; "Pub. L. 70, 82-1"): Congress-number -> the Statutes page shown (Appropriations fn 9)
PL = {("82", "70"): ("65", "111"), ("86", "77"): ("73", "159"), ("86", "118"): ("73", "266"), ("86", "224"): ("73", "454")}
# Committee on Ethics (2026-12-16): the Honoraria paragraph's "section 6 of the Legislative Branch Appropriations Act of 1992
# (Pub. L. 102-90, 105 Stat. at 450-51, Aug. 14, 1991)" and its "2 U.S.C. 441(i)", the section that act repealed
PL[("102", "90")] = ("105", "450")
STAT[("105", "450")] = dict(granule="STATUTE-105-Pg447", pdf_pages=[4, 5], shown_pages=[450, 451], pdf_page=4,
                            act="Legislative Branch Appropriations Act, 1992", law="Pub. L. 102-90", first_page=447, section="6",
                            subject="Section 6: pay rates, honoraria for Senators and Senate officers and employees, repeal of 2 U.S.C. 31-1 and 441i",
                            where="Section 6 begins near the foot of page 450 (“SEC. 6. (a) The rate of pay …”); subsection (b) amends the Ethics in Government Act's honoraria provisions to cover Senators and Senate officers and employees, and on page 451 subsection (c) repeals section 908 of the Supplemental Appropriations Act, 1983 (2 U.S.C. 31-1), and the next subsection repeals 2 U.S.C. 441i. Section 7 begins lower on page 451.",
                            copy="Legislative Branch Appropriations Act, 1992, Pub. L. No. 102-90, § 6, 105 Stat. 447, 450–51 (1991)")
# Committee on Ethics: sections named inside the quoted Rules XXXVIII and XXXIX (the first two pages of each)
USC[("2", "431")] = dict(granules=[("USCODE-1994-title2-chap14-subchapI-sec431", [1, 2])], granule="USCODE-1994-title2-chap14-subchapI-sec431",
                         heading="Definitions (Federal Election Campaign Act)", code_page=248, copy="2 U.S.C. § 431 (1994)", save="2-USC-431-1994.pdf",
                         where="Section 431, “Definitions,” starts in the first column of the first page; paragraph (4), “political committee,” and paragraph (8)(A), “contribution,” are in the right-hand column of that page. (These are the section's first two pages; it runs on for four more.)",
                         note="Riddick's quotes the rule's reference to this section as it stood in 1992. This is the section's text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("22", "1754")] = dict(granules=[("USCODE-1994-title22-chap24-subchapI-sec1754", [1, 2])], granule="USCODE-1994-title22-chap24-subchapI-sec1754",
                         heading="Foreign currencies (Mutual Security Act of 1954, section 502)", code_page=344, copy="22 U.S.C. § 1754 (1994)", save="22-USC-1754-1994.pdf",
                         where="Section 1754, “Foreign currencies,” starts at the top of the right-hand column of the first page; subsection (b), “Availability to Members and employees of Congress,” follows in the same column. (These are the section's first two pages.)",
                         note="Riddick's quotes the rule's reference to this section as it stood in 1992. This is the section's text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("2", "441")] = dict(granule="USCODE-1994-title2-chap14-subchapI-sec441i", heading="Repealed (limit on honoraria)", code_page=279, sec_label="§ 441i",
                         copy="2 U.S.C. § 441i (1994) (repealed)", save="2-USC-441i-1994.pdf",
                         where="Near the foot of the right-hand column: “§ 441i. Repealed. Pub. L. 102–90, title I, § 6(d), Aug. 14, 1991, 105 Stat. 451.” The note under it says the section, part of the Federal Election Campaign Act, “related to acceptance of excessive honorariums.”",
                         note="Riddick's writes “2 U.S.C. 441(i)”: the section is 441i of title 2. It had been repealed in 1991, as Riddick's says, so the 1994 edition of the U.S. Code, the closest edition on govinfo.gov, prints only the notice of its repeal.")
# Reports and documents in the Serial Set (Appropriations fns 8, 78, 79): id "doc-<series>-<Congress>-<number>-p<first page>"
DOCS = {"hrpt-46-147-p9": dict(pkg="SERIALSET-01982_00_00-148-0147-0000", pdf_pages=[9], shown=[9], serial="1982",
                               h="House Report No. 147, 46th Congress, 3d session", title="Power of the Senate to originate appropriation bills",
                               date="February 2, 1881", sub="Power of the Senate to originate appropriation bills (February 2, 1881) · U.S. Serial Set No. 1982",
                               where="Page 9 holds the passage Riddick's quotes: “From this brief summary it will be seen that the proposition was more than once presented to the convention to vest in the House of Representatives the exclusive privilege of originating ‘all money bills’ eo nomine, which was as often rejected.”",
                               copy="H.R. Rep. No. 46-147, at 9 (1881)", save="House-Report-46-147-p9.pdf", sort="1881"),
        "sdoc-96-27-p33": dict(nofile=True, h="Senate Document No. 96-27, 96th Congress, 1st session", title="History of the Committee on Rules and Administration, United States Senate",
                               sub="History of the Committee on Rules and Administration, United States Senate (1979), page 33",
                               check="The U.S. Serial Set on govinfo.gov has no Senate Documents of the 96th Congress (1979–80), so this page cannot be shown.",
                               copy="S. Doc. No. 96-27, at 33 (1979)", sort="1979a"),
        "sdoc-96-27-p45": dict(nofile=True, h="Senate Document No. 96-27, 96th Congress, 1st session", title="History of the Committee on Rules and Administration, United States Senate",
                               sub="History of the Committee on Rules and Administration, United States Senate (1979), pages 45–46",
                               check="The U.S. Serial Set on govinfo.gov has no Senate Documents of the 96th Congress (1979–80), so these pages cannot be shown.",
                               copy="S. Doc. No. 96-27, at 45–46 (1979)", sort="1979b"),
        # Censure fn 24: named with no page, so the id has no "-p<page>"
        "srpt-96-337": dict(nofile=True, h="Senate Report No. 96-337, 96th Congress, 1st session", title="Select Committee on Ethics, report on its investigation of Senator Herman E. Talmadge (to accompany S. Res. 249)",
                            sub="Select Committee on Ethics: investigation of Senator Herman E. Talmadge, to accompany S. Res. 249 (October 3, 1979)",
                            check="The U.S. Serial Set on govinfo.gov has no Senate Reports of the 96th Congress (1979–80), so this report cannot be shown. The Record of October 3, 1979 (p. 27191) lists it: “By Mr. STEVENSON, from the Select Committee on Ethics, without amendment: S. Res. 249. An original resolution concerning the Select Committee on Ethics’ investigation of Senator HERMAN E. TALMADGE (Rept. No. 96–337)”",
                            copy="S. Rep. No. 96-337 (1979)", sort="1979c"),
        # Cloture Procedure fns 2 and 94: the 1974 edition of this book, and the 95th Congress's Senate Manual
        "sp1974-93-ed-p209": dict(nofile=True, h="Senate Procedure, 1974 edition", title="Senate Procedure: Precedents and Practices (the 1974 edition of this book)",
                                  sub="Senate Procedure, 1974 edition, pages 209–212",
                                  check="govinfo.gov has only the 1992 edition of Riddick's Senate Procedure (this book), not the 1974 edition, and its U.S. Serial Set has no Senate Documents of the 93rd Congress (1973–74), so these pages cannot be shown.",
                                  copy="Floyd M. Riddick, Senate Procedure 209–212 (1974 ed.)", sort="1974a"),
        "sp1974-93-ed-p218": dict(nofile=True, h="Senate Procedure, 1974 edition", title="Senate Procedure: Precedents and Practices (the 1974 edition of this book)",
                                  sub="Senate Procedure, 1974 edition, pages 218–219",
                                  check="govinfo.gov has only the 1992 edition of Riddick's Senate Procedure (this book), not the 1974 edition, and its U.S. Serial Set has no Senate Documents of the 93rd Congress (1973–74), so these pages cannot be shown.",
                                  copy="Floyd M. Riddick, Senate Procedure 218–19 (1974 ed.)", sort="1974b"),
        "sman-95-1-p24": dict(nofile=True, h="Senate Manual, 95th Congress (Senate Document 95-1)", title="Senate Manual, 95th Congress",
                              sub="Senate Manual, 95th Congress (S. Doc. 95-1), page 24",
                              check="govinfo.gov has Senate Manuals only from the 104th Congress (1995) on, and its U.S. Serial Set has no Senate Documents volume of the 95th Congress (1977–78) holding the Manual, so this page cannot be shown. Rule XXII, paragraph 2, as it stands in the 1995 Manual, is linked from the chapter's opening.",
                              copy="Senate Manual, S. Doc. No. 95-1, at 24 (1977)", sort="1977")}
# Sections of the Senate Manual other than the Standing Rules (Charts Allowed on Senate Floor fn 1: "Rules and Manual United
# States Senate, Sen. Doc. 100-1, 100th Cong., section 98", the 1987 edition, not on govinfo.gov): id "sman-<section>",
# cut from the 1995 Manual (SMAN-104), where the section has the same number. Checked by reading the page.
SMAN = {"98": dict(granule="SMAN-104-pg175-2", pdf_pages=None, manual_page=175,
                   h="Senate Manual, section 98",
                   subject="Rules for Regulation of the Senate Wing of the United States Capitol, Rule XVII: Use of display materials in the Senate Chamber",
                   where="Section 98, Rule XVII of the Rules for Regulation of the Senate Wing, “Use of Display Materials in the Senate Chamber,” starts in the middle of the page, under Rule XVI (the section number, 98, stands at the right of its heading). It limits graphic displays to charts, photographs or renderings no larger than 36 by 48 inches, on an easel next to the Senator's desk or at the rear of the Chamber, only while the Senator is in debate, and no more than two at a time. The rule's footnote 2, at the foot of the page, says it took effect July 25, 1986 and was amended Nov. 4, 1993.",
                   note="Riddick's cites the 1987 Senate Manual (Senate Document 100-1, 100th Congress), which is not on govinfo.gov. This is section 98 of the 1995 Senate Manual, the closest edition there: the same section, Rule XVII of the Rules for Regulation of the Senate Wing. The rule was amended on Nov. 4, 1993, after the 1987 edition, so the wording may differ from what Riddick's cites.",
                   copy="Senate Manual, S. Doc. No. 104-1, § 98 (1995)", save="Senate-Manual-sec-98-1995.pdf", sort="098"),
        # Committee on Aging: the heading "Senate Resolution 4, 95th Congress, as Amended" over section 104 of that
        # resolution (the Special Committee on Aging), which the 1995 Manual prints as section 79.16 (pp. 141-143).
        "79.16": dict(granule="SMAN-104-pg141-2", pdf_pages=None, manual_page=141,
                   h="Senate Manual, section 79.16",
                   subject="Standing orders: S. Res. 4, 95th Congress, section 104, Special Committee on Aging",
                   where="Section 79.16, “Special Committee on Aging,” starts low on the first page (p. 141), under section 79.15, the opening of S. Res. 4, the Committee System Reorganization Amendments of 1977; the top of that page is the end of section 79.14. Section 104 runs on through p. 142 and ends near the top of p. 143 with “(e) (Executed.)”; section 79.17, the Committee on Indian Affairs, begins under it. The Manual's footnotes say the section was amended by S. Res. 78 (Feb. 11, 1977) and S. Res. 376 (Mar. 6, 1978), that the rule references in paragraph (a)(2) were changed by S. Res. 274 (1979) and S. Res. 389 (1980), and that paragraph 3(b) of Rule XXV gives the committee's current membership.",
                   note="Riddick's prints section 104 of Senate Resolution 4, 95th Congress, as amended, without naming an edition. This is the same section as printed in the 1995 Senate Manual (the standing orders of the Senate), the closest edition on govinfo.gov. Its wording differs in small ways from Riddick's: the Manual reads “a standing committee” (Riddick's: “the standing committee”), “paragraphs 1, 7(a)(1)–(2), 9, and 10(a) of rule XXVI” (“paragraph 1, …”), “contingent fund” (“contingent funds”), “individual consultations” (“individual consultants”), “Subpenas … the signature of the chairman” (“Subpoenas … the signatures”).",
                   copy="S. Res. 4, 95th Cong. § 104 (1977), Senate Manual, S. Doc. No. 104-1, § 79.16 (1995)", save="Senate-Manual-sec-79.16-1995.pdf", sort="079.16"),
        # Committee on Indian Affairs: the heading "Senate Resolution 4, 95th Congress, as Amended" (section 105 of the
        # resolution: the Manual's section 79.17, pp. 143-145, granule SMAN-104-pg143; p. 145 also holds sections 79.18-79.19)
        "79.17": dict(granule="SMAN-104-pg143", pdf_pages=None, manual_page=143,
                   h="Senate Manual, section 79.17",
                   subject="Standing orders: S. Res. 4, 95th Congress, section 105, Committee on Indian Affairs",
                   where="Section 79.17, “Committee on Indian Affairs,” starts low on the first page (p. 143), under the end of section 79.16 (the Special Committee on Aging). Section 105 runs on through p. 144 and ends near the top of p. 145 with subsection (d) and the list of the resolutions that made and changed it; sections 79.18 and 79.19 follow on that page. The Manual's footnotes say the committee's name was changed from “Select Committee on Indian Affairs” by S. Res. 71 (Feb. 24, 1993), that paragraph 3(c) of Rule XXV gives its current membership, and that the rule reference in paragraph (a)(4) was changed from “paragraph 6” by S. Res. 274 (1979).",
                   note="Riddick's prints section 105 of Senate Resolution 4, 95th Congress, as amended, without naming an edition. This is the same section as printed in the 1995 Senate Manual (the standing orders of the Senate), the closest edition on govinfo.gov. Its wording differs in places from Riddick's: the Manual has a committee of “seven members, four” from the majority and “three” from the minority (Riddick's: “ten members, six … four”; the Manual's footnote sends the reader to Rule XXV for the current membership), “from among the members of the minority party” (“from among members”), “rule XXV of the Standing Rules of the Senate” (“of the Standing Committees of the Senate”), “All proposed legislation, messages” (no comma in Riddick's), “to take depositions and other testimony” (“depositions, and other”) and “signing the subpena” (“subpoena”). The Manual also prints subsection (d), on the committee's planned end in 1984, which Riddick's leaves out.",
                   copy="S. Res. 4, 95th Cong. § 105 (1977), Senate Manual, S. Doc. No. 104-1, § 79.17 (1995)", save="Senate-Manual-sec-79.17-1995.pdf", sort="079.17"),
        # Committee on Ethics: the headings "Senate Resolution 338, 88th Congress, as Amended" (the resolution creating the
        # Select Committee on Ethics: the Manual's section 79, pp. 114-122) and "Senate Resolution 400, 94th Congress, as
        # Amended" (section 8(c)-(e) of the resolution creating the Select Committee on Intelligence: section 79.13; the
        # quoted subsections are on Manual pp. 136-137, PDF pages 9-10 of the part)
        "79": dict(granule="SMAN-104-pg114", pdf_pages=None, manual_page=114,
                   h="Senate Manual, section 79",
                   subject="Standing orders: S. Res. 338, 88th Congress, as amended, Select Committee on Ethics",
                   where="Section 79, “Select Committee on Ethics,” starts near the top of the first page (p. 114), under the end of the section before it, and runs to p. 122, where the list of the resolutions that made it (S. Res. 338, 88–2, July 24, 1964, and its amendments to 1981) closes it and section 79.1 begins. Subsection (d) reads “(Repealed by S. Res. 271, 96–1, Oct. 31, 1979.)”, as in Riddick's.",
                   note="Riddick's prints S. Res. 338, 88th Congress, as amended, without naming an edition. This is the same resolution as printed in the 1995 Senate Manual (the standing orders of the Senate), the closest edition on govinfo.gov. It was amended again after 1992, so its wording differs in places from Riddick's: for example, the Manual's subsection (c) on the quorum is longer, and it reads “a chairman or a vice chairman” where Riddick's reads “a chairman and a vice chairman.”",
                   copy="S. Res. 338, 88th Cong. (1964), Senate Manual, S. Doc. No. 104-1, § 79 (1995)", save="Senate-Manual-sec-79-1995.pdf", sort="079"),
        "79.13": dict(granule="SMAN-104-pg128-2", pdf_pages=[9, 10], manual_page=136,
                   h="Senate Manual, section 79.13 (S. Res. 400, section 8)",
                   subject="Standing orders: S. Res. 400, 94th Congress, as amended, Select Committee on Intelligence, section 8(c)–(e)",
                   where="These are pp. 136–137 of section 79.13, “Select Committee on Intelligence” (the section begins on p. 128). Section 8(c)(1), “No information in the possession of the select committee …”, starts at the top of p. 136; subsections (d) and (e), on the Select Committee on Standards and Conduct (now the Committee on Ethics), follow and end on p. 137, where section 9 begins. The Manual's footnote 1, at the foot of p. 136, says the Select Committee on Standards and Conduct was renamed the Select Committee on Ethics by S. Res. 4, 95–1, Feb. 4, 1977.",
                   note="Riddick's prints subsections (c) to (e) of section 8 of S. Res. 400, 94th Congress, as amended, adding “[Committee on Ethics]” in brackets. This is the same passage as printed in the 1995 Senate Manual (the standing orders of the Senate), the closest edition on govinfo.gov; only these two pages of the long section 79.13 are shown.",
                   copy="S. Res. 400, 94th Cong. § 8 (1976), Senate Manual, S. Doc. No. 104-1, § 79.13 (1995)", save="Senate-Manual-sec-79.13-1995.pdf", sort="079.13")}
# ---- Committee on Intelligence (2026-12-16) ----
# The heading "Senate Resolution 400, 94th Congress, as Amended": the whole of the Manual's section 79.13 (pp. 128-139;
# "79.13" above is only pp. 136-137, for Committee on Ethics). Id "sman-79.13-all"; "sec" is the section number shown.
SMAN["79.13-all"] = dict(granule="SMAN-104-pg128-2", pdf_pages=list(range(1, 13)), manual_page=128, sec="79.13",
    h="Senate Manual, section 79.13",
    subject="Standing orders: S. Res. 400, 94th Congress, as amended, Select Committee on Intelligence",
    where="Section 79.13, “Select Committee on Intelligence,” starts in the lower half of the first page (p. 128), under section 79.12 (consultants for the Committee on Appropriations), and runs to p. 139, where the list of the resolutions behind it (“S. Res. 400, 94–2, May 19, 1976; S. Res. 4, 95–1, Feb. 4, 1977”) closes it and section 79.14 begins. Its footnotes say paragraph 3(b) of Rule XXV gives the committee's current membership, that the rule references in sections 2(c) and 8 were changed by S. Res. 274 (1979) and S. Res. 389 (1980), and that the Select Committee on Standards and Conduct was renamed the Select Committee on Ethics by S. Res. 4, 95–1, Feb. 4, 1977.",
    note="Riddick's prints S. Res. 400, 94th Congress, as amended, without naming an edition. This is the same resolution as printed in the 1995 Senate Manual (the standing orders of the Senate), the closest edition on govinfo.gov. Read side by side, the two differ only in small ways: Riddick's reads “In making such reports” (the Manual: “report”), “on which said reports are based” (“such reports”), “any member signing the subpena” (“subpenas”), “as to security of such information” (“as to the security”), “shall release to such individuals” (“individual”), “a significant breach of confidentiality, or” (no comma), “and recommended appropriate action” (“recommend”), “provide for disclosure of” (“provide from disclosure of”), and “through, (D)” with a comma. Riddick's adds “[now Committee on Ethics]” in brackets in section 8(e), and leaves out section 13(d) and the Manual's footnotes.",
    copy="S. Res. 400, 94th Cong. (1976), Senate Manual, S. Doc. No. 104-1, § 79.13 (1995)", save="Senate-Manual-sec-79.13-1995.pdf", sort="079.13")
# "Public Law 96-450. Section 407(b) of that Act amended the National Security Act of 1947 ..." (Intelligence Authorization Act for 1981)
PL[("96", "450")] = ("94", "1981")
STAT[("94", "1981")] = dict(granule="STATUTE-94-Pg1975", pdf_pages=[7, 8], shown_pages=[1981, 1982], pdf_page=7,
    act="Intelligence Authorization Act for Fiscal Year 1981", law="Pub. L. 96-450", first_page=1975, section="407",
    subject="Section 407: amendment of section 662 of the Foreign Assistance Act; new title V of the National Security Act of 1947, accountability for intelligence activities",
    where="Section 407 starts in the upper half of page 1981: subsection (a) amends section 662 of the Foreign Assistance Act of 1961, and subsection (b) adds to the National Security Act of 1947 the new “TITLE V—ACCOUNTABILITY FOR INTELLIGENCE ACTIVITIES,” whose section 501, “Congressional Oversight,” begins on the same page (the margin notes “50 USC 413”) and runs on to page 1982, the page that ends the Act.",
    copy="Intelligence Authorization Act for Fiscal Year 1981, Pub. L. No. 96-450, § 407, 94 Stat. 1975, 1981–82 (1980)")
# "Foreign Intelligence Surveillance Act of 1978 (Pub. L. 95-911)": the Act is Pub. L. 95-511; its section 108 is on 92 Stat. 1795
STAT[("92", "1795")] = dict(granule="STATUTE-92-Pg1783", pdf_page=13, act="Foreign Intelligence Surveillance Act of 1978",
    law="Pub. L. 95-511", first_page=1783, section="108",
    subject="Section 108: congressional oversight; the Attorney General's semiannual reports on electronic surveillance",
    where="Section 108 starts in the lower half of the page: “SEC. 108. (a) On a semiannual basis the Attorney General shall fully inform the House Permanent Select Committee on Intelligence and the Senate Select Committee on Intelligence concerning all electronic surveillance under this title.”",
    misprint="Riddick's prints “Pub. L. 95-911.” The Foreign Intelligence Surveillance Act of 1978 is Public Law 95-511 (October 25, 1978), as the head of every page of the Act in the Statutes at Large reads; the 95th Congress's public laws end at number 95-630, so there is no 95-911. This is the page of Public Law 95-511 that holds the section Riddick's describes, section 108(a).",
    copy="Foreign Intelligence Surveillance Act of 1978, Pub. L. No. 95-511, § 108, 92 Stat. 1783, 1795")
USC[("50", "401")] = dict(granules=[("USCODE-1994-title50-chap15-sec401", [1, 2])], granule="USCODE-1994-title50-chap15-sec401",
    heading="Congressional declaration of purpose (National Security Act of 1947)", code_page=50, copy="50 U.S.C. § 401 et seq. (1994)", save="50-USC-401-1994.pdf",
    where="Section 401, “Congressional declaration of purpose,” the first section of the National Security Act of 1947 in the Code, starts in the left column of the first page, under the table of the chapter's sections (which lists, under subchapter III, section 413, “Congressional oversight,” the title V that Riddick's quotes); the notes after it, with the Act's short title, run on to the second page. (These are the first two of the section's fourteen pages, most of them notes.)",
    note="Riddick's cites the National Security Act of 1947 by its place in the U.S. Code, “50 U.S.C. 401 et seq.” This is the start of the Act in the 1994 edition of the Code, the closest edition on govinfo.gov. The title V that Riddick's quotes is section 413 of title 50.")
USC[("22", "2422")] = dict(granule="USCODE-1994-title22-chap31-subchapIII_2-partIII-sec2422", heading="Repealed (Central Intelligence Agency operations in foreign countries)", code_page=672,
    copy="22 U.S.C. § 2422 (1994) (repealed)", save="22-USC-2422-1994.pdf",
    where="In the left column: “§ 2422. Repealed. Pub. L. 102–88, title VI, § 601, Aug. 14, 1991, 105 Stat. 441.” The note under it says the section (section 662 of the Foreign Assistance Act of 1961, as amended by Pub. L. 96–450, § 407(a)) “prohibited funding of activities of the Central Intelligence Agency, other than intelligence gathering, without Presidential finding of importance to national security of United States,” and refers to section 414 of title 50.",
    note="Riddick's says the executive branch “is also required by section 662 of the Foreign Assistance Act of 1961 (22 U.S.C. 2422), as amended” to inform the select committee. That section was repealed by the Intelligence Authorization Act for Fiscal Year 1991 (Pub. L. 102–88, August 14, 1991), before this edition of Riddick's was published in 1992, and the presidential-finding rule moved to section 503 of the National Security Act (50 U.S.C. 413b). The 1994 edition of the U.S. Code, the closest edition on govinfo.gov, prints only the notice of its repeal.")
# The Record page named in the text: "(Congressional Record, June 28, 1980, p. S8819, daily ed.)"; the daily edition is not on
# govinfo for 1980, so the bound Record's page holding the same proceedings (p. 17700) is shown.
DOCS["rec-1980-06-28-p17700"] = dict(pkg="GPO-CRECB-1980-pt14", url=f"{GOV}/content/pkg/GPO-CRECB-1980-pt14/pdf/GPO-CRECB-1980-pt14-1-1.pdf",
    pdf_pages=[110], shown=[17700],
    h="Congressional Record, June 28, 1980", title="Intelligence Authorization Act for Fiscal Year 1981: the classified Schedule of Authorizations",
    sub="Daily edition p. S 8819, shown in the permanent edition: vol. 126, part 14, page 17700 · Senate, June 28, 1980",
    cap=["Congressional Record (bound), vol. 126, page 17700"],
    notes_before=[dict(w=False, t="Riddick's cites the daily edition of the Record, page S 8819. The daily edition of 1980 is not on govinfo.gov, so this is the same day's proceedings in the permanent (bound) edition, where they are printed on other page numbers. That day the Senate took up the Intelligence Authorization Act for fiscal year 1981, and page 17700 prints its section 102: “The amounts authorized to be appropriated under this Act for the conduct of the intelligence activities of the agencies listed in subsection (a) are those listed in the classified Schedule of Authorizations for fiscal year 1981 prepared by the Select Committee on Intelligence. That Schedule of Authorizations shall be made available to the Committee on Appropriations of the Senate and House of Representatives and to the President. The President shall provide for suitable distribution of the Schedule, or of appropriate portions of the Schedule, within the executive branch.” Riddick's passage restates it. It was found by searching the whole day's Senate pages (17591–17732) for “Schedule of Authorizations”: this is the only page that has it.")],
    where="Section 102(b) of the bill, quoted above, is in the right-hand column of the page, under section 102(a)'s list of agencies.",
    checks=[dict(ok=True, t="Cut from the permanent Congressional Record on govinfo.gov: vol. 126, part 14, Senate proceedings of June 28, 1980 (pp. 17591–17732), page 17700."),
            dict(ok=True, t="Page number and date confirmed on the scan.")],
    links=[dict(t="The Senate's proceedings of June 28, 1980 on govinfo.gov", href=f"{GOV}/app/details/GPO-CRECB-1980-pt14/GPO-CRECB-1980-pt14-1-1")],
    copy="126 Cong. Rec. 17700 (1980) (daily ed. June 28, 1980, at S8819)", save="Congressional-Record-1980-06-28-p17700.pdf", sort="1980a")
# "(Annual Report to the Senate of the Select Committee on Intelligence, 1977, S. Rep. No. 95-217, pp. 17-19.)"
# Concurrent Resolutions fn 2: the Judiciary Committee's 1897 report on concurrent resolutions, page 6 (Serial No. 3475)
DOCS["srpt-54-1335-p6"] = dict(pkg="SERIALSET-03475_00_00-038-1335-0000", pdf_pages=[6], shown=[6], serial="3475",
    h="Senate Report No. 1335, 54th Congress, 2d session", title="Inquiry in regard to river and harbor act (concurrent resolutions)",
    date="January 26, 1897", sub="Committee on the Judiciary: Inquiry in regard to river and harbor act (January 26, 1897) · U.S. Serial Set No. 3475",
    notes_before=[dict(w=False, t="The report answers the Senate’s resolution of February 20, 1896 (Senate Journal, p. 145, which footnotes 3 and 8 cite), asking whether concurrent resolutions generally must be submitted to the President. Its sentence begins at the foot of page 5 (“They [concurrent resolutions] have not been used (except as hereinbefore stated) for the purposes of enacting legislation,”) and runs on at the top of page 6, shown here. Riddick’s quotes it with two small differences: the report says “to adjourn longer than three days” (Riddick’s: “3 days”) and “set apart by law for the uses of the two Houses” (Riddick’s: “use”).")],
    where="The top of page 6: “… but to express the sense of Congress upon a given subject, to adjourn longer than three days, to make, amend, or suspend joint rules, and to accomplish similar purposes, in which both Houses have a common interest, but with which the President has no concern. They are frequently used in ordering the printing of documents, in paying therefor, and in incurring and paying other expenses where the moneys necessary therefor have previously been appropriated and set apart by law for the uses of the two Houses.”",
    copy="S. Rep. No. 54-1335, at 6 (1897)", save="Senate-Report-54-1335-p6.pdf", sort="1897")
DOCS["srpt-95-217-p17"] = dict(nofile=True, h="Senate Report No. 95-217, 95th Congress, 1st session", title="Annual Report to the Senate of the Select Committee on Intelligence (1977)",
    sub="Annual Report to the Senate of the Select Committee on Intelligence, 1977, pages 17–19",
    check="The U.S. Serial Set on govinfo.gov has only one volume of Senate Reports of the 95th Congress (1977–78), Serial No. 13200-5, which holds the Revenue Act of 1978 report, so this report cannot be shown",
    copy="S. Rep. No. 95-217, at 17–19 (1977)", sort="1977a")
# ---- Committee on Small Business (2026-12-16) ----
# "the Small Business Act (15 U.S.C. 631 ff.) and the Small Investment Act (15 U.S.C. 661 ff.)"
USC[("15", "631")] = dict(granules=[("USCODE-1994-title15-chap14A-sec631", [1, 2])], granule="USCODE-1994-title15-chap14A-sec631",
    heading="Declaration of policy (Small Business Act)", code_page=514, copy="15 U.S.C. § 631 et seq. (1994)", save="15-USC-631-1994.pdf",
    where="Chapter 14A, “Aid to Small Business,” opens on the first page with its table of sections; section 631, “Declaration of policy,” starts at the foot of the right-hand column (“The essence of the American economic system of private enterprise is free competition.”) and runs on through the second page. (These are the first two of the twenty pages the section and its notes take; the note on p. 517 says that title II of the act of July 30, 1953 was made “a separate act to be known as the ‘Small Business Act’,” which this chapter of the Code holds.)",
    note="Riddick's cites the Small Business Act by its place in the U.S. Code, “15 U.S.C. 631 ff.” (“and following”). This is the start of the Act in the 1994 edition of the Code, the closest edition on govinfo.gov.")
USC[("15", "661")] = dict(granules=[("USCODE-1994-title15-chap14B-subchapI-sec661", [1])], granule="USCODE-1994-title15-chap14B-subchapI-sec661",
    heading="Congressional declaration of policy (Small Business Investment Act of 1958)", code_page=665, copy="15 U.S.C. § 661 et seq. (1994)", save="15-USC-661-1994.pdf",
    where="Chapter 14B's first section, § 661, “Congressional declaration of policy,” starts at the top of the left-hand column: the policy “to improve and stimulate the national economy in general and the small-business segment thereof in particular by establishing a program to stimulate and supplement the flow of private equity capital and long-term loan funds …”. Its source note reads “Pub. L. 85–699, title I, § 102, Aug. 21, 1958, 72 Stat. 689,” and the right-hand column lists the short titles of the “Small Business Investment Act” amendments.",
    note="Riddick's calls the Act “the Small Investment Act (15 U.S.C. 661 ff.).” The Act the Code holds at section 661 and after is the Small Business Investment Act of 1958 (Pub. L. 85–699), as the notes on this page name it. This is its first section in the 1994 edition of the Code, the closest edition on govinfo.gov.")
_R50 = f"{GOV}/content/pkg/GPO-CRECB-1950-pt2/pdf/GPO-CRECB-1950-pt2-12-1.pdf"
DOCS["rec-1950-02-20-p1943"] = dict(pkg="GPO-CRECB-1950-pt2", url=_R50, pdf_pages=[39, 40], shown=[1943, 1944],
    h="Congressional Record, February 20, 1950", title="S. Res. 58, 81st Congress: the Select Committee on Small Business created",
    sub="Vol. 96, part 2, pages 1943–1944 · Senate, February 20, 1950 · S. Res. 58 agreed to",
    cap=["Congressional Record (bound), vol. 96, page 1943", "Congressional Record (bound), vol. 96, page 1944"],
    where="On page 1943, right-hand column, the clerk reads Senator Wherry's amendment in the nature of a substitute: “That there is hereby created a select committee to be known as the Committee on Small Business and to consist of 13 Senators to be appointed by the President of the Senate …,” with the duty “to study and survey by means of research and investigation all problems of American small-business enterprises …,” the words Riddick's quotes. At the foot of page 1944's left-hand column the substitute is agreed to, 56 yeas to 26 nays, and then: “The question now is on agreeing to Senate Resolution 58 as amended. The resolution as amended was agreed to.” Its title was amended to “Resolution creating a Select Committee on Small Business.”",
    checks=[dict(ok=True, t="Cut from the permanent Congressional Record on govinfo.gov: vol. 96, part 2, Senate proceedings of February 20, 1950 (pp. 1905–1981), pages 1943–1944."),
            dict(ok=True, t="Page numbers and date confirmed on the scan.")],
    links=[dict(t="The Senate's proceedings of February 20, 1950 on govinfo.gov", href=f"{GOV}/app/details/GPO-CRECB-1950-pt2/GPO-CRECB-1950-pt2-12-1")],
    copy="96 Cong. Rec. 1943–44 (1950)", save="Congressional-Record-1950-02-20-p1943.pdf", sort="1950a")
DOCS["rec-1976-04-29-p11823"] = dict(pkg="GPO-CRECB-1976-pt10", url=f"{GOV}/content/pkg/GPO-CRECB-1976-pt10/pdf/GPO-CRECB-1976-pt10-2-1.pdf",
    pdf_pages=[86], shown=[11823],
    h="Congressional Record, April 29, 1976", title="S. Res. 104, 94th Congress: legislative jurisdiction for the Select Committee on Small Business",
    sub="Vol. 122, part 10, page 11823 · Senate, April 29, 1976 · S. Res. 104 agreed to",
    cap=["Congressional Record (bound), vol. 122, page 11823"],
    where="In the middle column the roll call ends, 71 yeas to 12 nays: “So the resolution (S. Res. 104), as amended was agreed to, as follows: … Resolved, That S. Res. 58, Eighty-first Congress, agreed to February 20, 1950, as amended, is amended to read as follows: ‘That there is hereby created a select committee to be known as the Committee on Small Business, to consist of seventeen Senators to be appointed in the same manner and at the same time as the chairman and members of the standing committees of the Senate at the beginning of the Ninety-fifth Congress …’.” The new text runs into the right-hand column; it is the text Riddick's prints, except that it says “seventeen Senators” where Riddick's says “nine” (the number was cut to fourteen and then to nine by S. Res. 4 in 1977, also shown under the heading). Senator Nelson, the committee's chairman, then says: “the Senate has today agreed to Senate Resolution 104, conferring legislative jurisdiction on that committee.”",
    checks=[dict(ok=True, t="Cut from the permanent Congressional Record on govinfo.gov: vol. 122, part 10, Senate proceedings of April 29, 1976 (pp. 11738–11857), page 11823."),
            dict(ok=True, t="Page number and date confirmed on the scan.")],
    links=[dict(t="The Senate's proceedings of April 29, 1976 on govinfo.gov", href=f"{GOV}/app/details/GPO-CRECB-1976-pt10/GPO-CRECB-1976-pt10-2-1")],
    copy="122 Cong. Rec. 11823 (1976)", save="Congressional-Record-1976-04-29-p11823.pdf", sort="1976a")
DOCS["rec-1977-02-04-p3694"] = dict(pkg="GPO-CRECB-1977-pt3", url=f"{GOV}/content/pkg/GPO-CRECB-1977-pt3/pdf/GPO-CRECB-1977-pt3-5-1.pdf",
    pdf_pages=[39], shown=[3694],
    h="Congressional Record, February 4, 1977", title="S. Res. 4, 95th Congress, section 103: the Select Committee on Small Business cut to nine members",
    sub="Vol. 123, part 3, page 3694 · Senate, February 4, 1977 · S. Res. 4 (Committee System Reorganization Amendments of 1977), section 103",
    cap=["Congressional Record (bound), vol. 123, page 3694"],
    notes_before=[dict(w=False, t="Shown because it explains a difference between Riddick's text and the 1976 resolution: Riddick's says the committee is “to consist of nine Senators,” while S. Res. 104 of 1976 says “seventeen.” This page holds section 103 of S. Res. 4, 95th Congress, which the Senate agreed to on February 4, 1977 (the vote is on p. 3691, shown in the chapter Committee on Intelligence).")],
    where="In the right-hand column: “SEC. 103. (a) Senate Resolution 58, Eighty-first Congress, agreed to February 20, 1950, is amended— (1) by striking out ‘seventeen’ in the first sentence and inserting in lieu thereof ‘fourteen’ …” and lower down, in subsection (b), effective in the first session of the Ninety-sixth Congress, “(2) Senate Resolution 58, Eighty-first Congress, agreed to February 20, 1950, is amended— (A) by striking out ‘fourteen’ in the first sentence and inserting in lieu thereof ‘nine’.” The table of select committees in the middle column also lists “Small Business … 14.”",
    checks=[dict(ok=True, t="Cut from the permanent Congressional Record on govinfo.gov: vol. 123, part 3, Senate proceedings of February 4, 1977 (pp. 3656–3751), page 3694."),
            dict(ok=True, t="Page number and date confirmed on the scan.")],
    links=[dict(t="The Senate's proceedings of February 4, 1977 on govinfo.gov", href=f"{GOV}/app/details/GPO-CRECB-1977-pt3/GPO-CRECB-1977-pt3-5-1")],
    copy="123 Cong. Rec. 3694 (1977)", save="Congressional-Record-1977-02-04-p3694.pdf", sort="1977b")
# The heading "Senate Resolution 272, 82d Congress": the resolution is S. Res. 272 of the 81st Congress, 2d session,
# reported and agreed to May 26, 1950 (p. 7770); S. Res. 272 of the 82d Congress (1952) is a National Prayer Day resolution.
DOCS["rec-1950-05-26-p7770"] = dict(pkg="GPO-CRECB-1950-pt6", url=f"{GOV}/content/pkg/GPO-CRECB-1950-pt6/pdf/GPO-CRECB-1950-pt6-8-1.pdf",
    pdf_pages=[3], shown=[7770],
    h="Congressional Record, May 26, 1950", title="S. Res. 272, 81st Congress: additional powers for the Select Committee on Small Business",
    sub="Vol. 96, part 6, page 7770 · Senate, May 26, 1950 · S. Res. 272 agreed to",
    cap=["Congressional Record (bound), vol. 96, page 7770"],
    notes_before=[dict(w=True, t="Riddick's heading reads “Senate Resolution 272, 82d Congress.” The resolution it prints was S. Res. 272 of the 81st Congress, 2d session: submitted by Senator Sparkman on May 11, 1950, and reported and agreed to on May 26, 1950, on this page, word for word as Riddick's quotes it. It names “Senate Resolution 58, agreed to February 20, 1950,” of the same Congress, and its $10,000 was the committee's money “until the 30th of June,” as Senator Hayden says here. S. Res. 272 of the 82d Congress (1952) was a different resolution, favoring a National Prayer Day (Congressional Record index, vol. 98, History of Bills and Resolutions).")],
    where="In the left-hand column, under the heading “ADDITIONAL POWERS FOR SELECT COMMITTEE ON SMALL BUSINESS”: Senator Hayden reports Senate Resolution 272 from the Committee on Rules and Administration with an amendment (inserting “$10,000”), the amendment is agreed to, and “The resolution, as amended, was agreed to, as follows: Resolved, That the Select Committee on Small Business, created by Senate Resolution 58, agreed to February 20, 1950 …” through sections 2, 3 and 4. Where Riddick's prints “* * *” at the end of the first section, the Record has one more sentence: “The cost of stenographic services to report such hearings shall not be in excess of 25 cents per 100 words.”",
    checks=[dict(ok=True, t="Cut from the permanent Congressional Record on govinfo.gov: vol. 96, part 6, Senate proceedings of May 26, 1950 (pp. 7768–7821), page 7770."),
            dict(ok=True, t="Page number and date confirmed on the scan.")],
    links=[dict(t="The Senate's proceedings of May 26, 1950 on govinfo.gov", href=f"{GOV}/app/details/GPO-CRECB-1950-pt6/GPO-CRECB-1950-pt6-8-1")],
    copy="96 Cong. Rec. 7770 (1950)", save="Congressional-Record-1950-05-26-p7770.pdf", sort="1950b")
CONST = {("I", "5"): dict(granule="SMAN-104-pg889", pdf_pages=(5, 6), subject="Powers and duties of each House",
                          where="Section 5 starts on the first page. Clause 4, “Neither House, during the Session of Congress, shall, without the Consent of the other, adjourn for more than three days…,” is at the top of the second page.")}
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5}


def page_count(site, pdf):
    out = subprocess.run(["pdfinfo", os.path.join(site, pdf)], capture_output=True, text=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", out).group(1))


def record(site, cid):
    """The citation record for one source (the same shape as a Record citation's, with k = its index group)."""
    if cid.endswith("_m"):
        # the same source reached through a misprinted citation (Congressional Budget: "Pub. L. 99-344" for 93-344):
        # its own record, so the orange note about the misprint shows only where the misprint is
        r = record(site, cid[:-2]); r["id"] = cid; return r
    pdf = f"law/{cid}.pdf"
    kind, rest = cid.split("-", 1)
    if kind == "rule":
        rn = rest
        part, subject = RULES[rn]
        n = page_count(site, pdf)
        name = f"Rule {rn}"
        return dict(type="cite", id=cid, k="rule", h=f"Standing Rules of the Senate, {name}", d="", file=pdf,
                    sub=f"{subject} · Senate Manual, 1995 edition", cap=[f"Senate Manual, page {i + 1} of {n}" for i in range(n)],
                    notes=[dict(w=False, t=LAWNOTE_RULE)] + ([dict(w=False, t=RULE_WHERE[rn])] if rn in RULE_WHERE else []),
                    checks=[dict(ok=True, t=f"Cut from the Senate Manual (1995) on govinfo.gov, the part holding {name}.")],
                    links=[dict(t="Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-{part}")],
                    copy=f"Standing Rules of the Senate, {name}", save=f"Senate-{name.replace(' ', '-')}-1995.pdf",
                    ix=dict(g="rule", sort=f"{len(rn):02d}{rn}", date="", c=f"{name}: {subject}"))
    if kind == "cba":
        sec = rest
        usc, gsuf, subject, extra = CBA[sec]
        n = page_count(site, pdf)
        grh = sec.startswith("grh"); sn = sec[3:] if grh else sec
        act = "Balanced Budget and Emergency Deficit Control Act of 1985" if grh else "Congressional Budget Act of 1974"
        note = LAWNOTE_CBA if not grh else ("The 1985 Act as it stood in 1992 is not online as one text, so this is the section as printed in the 1994 edition of the "
                                             f"U.S. Code, the closest edition on govinfo.gov. The Code numbers the Act's sections differently (section {sn} of the Act is 2 U.S.C. {usc}).")
        return dict(type="cite", id=cid, k="cba", h=f"{act}, § {sn}", d="", file=pdf,
                    sub=f"2 U.S.C. § {usc} · {subject} · U.S. Code, 1994 edition", cap=[f"U.S. Code page {i + 1} of {n}" for i in range(n)],
                    notes=[dict(w=False, t=note), dict(w=False, t=extra)],
                    checks=[dict(ok=True, t=f"Cut from the 1994 U.S. Code on govinfo.gov: title 2, § {usc}.")],
                    links=[dict(t="This section on govinfo.gov", href=f"{GOV}/app/details/USCODE-1994-title2/USCODE-1994-title2-{gsuf}")],
                    copy=f"{act} § {sn}, 2 U.S.C. § {usc} (1994)", save=f"{'GRH-Act' if grh else 'Budget-Act'}-sec-{sn}-2USC{usc.replace(' ', '-')}.pdf",
                    ix=dict(g="cba", sort=(f"z{int(re.match(r'[0-9]+', sn).group(0)):05d}{sn}" if grh else f"{int(re.match(r'[0-9]+', sn).group(0)):05d}"),
                            date="", c=(f"1985 Act § {sn}" if grh else f"§ {sn}") + f" (2 U.S.C. § {usc}): {subject}"))
    if kind == "usc":
        title, sec = rest.split("-")
        s = USC[(title, sec)]
        n = page_count(site, pdf)
        pkg = re.match(r"USCODE-\d+-title\d+", s["granule"]).group(0)
        sl = s.get("sec_label", f"§ {sec}")
        return dict(type="cite", id=cid, k="usc", h=f"{title} U.S.C. {sl}", d="", file=pdf,
                    sub=f"{s['heading']} · U.S. Code, {s.get('edition', '1994')} edition, title {title}, page {s['code_page']}",
                    cap=s.get("cap") or [f"U.S. Code, title {title}, page {s['code_page'] + i}" for i in range(n)],
                    # Mileage Pay (2026-12-17): 'misprint' is an orange note where Riddick's section number is wrong; 'cap' names pages that are not in a row
                    notes=([dict(w=True, t=s["misprint"])] if s.get("misprint") else []) + [dict(w=False, t=s["note"]), dict(w=False, t=s["where"])],
                    checks=[dict(ok=True, t=f"Cut from the {s.get('edition', '1994')} U.S. Code on govinfo.gov: title {title}, {sl}.")],   # Senate Legal Counsel: 'edition' (28 U.S.C. 1365 from the 1995 edition)
                    links=[dict(t="This section on govinfo.gov", href=f"{GOV}/app/details/{pkg}/{s['granule']}")],
                    copy=s.get("copy") or f"{title} U.S.C. § {sec} (1994)", save=s.get("save") or f"{title}-USC-{sec}-1994.pdf",
                    ix=dict(g="usc", sort=f"{int(title):03d}{int(re.match(r'\d+', sec).group(0)):06d}{sec}", date="", c=f"{title} U.S.C. {sl}: {s['heading']}"))
    if kind == "stat":
        vol, page = rest.split("-")
        s = STAT[(vol, page)]
        pkg = s["granule"].rsplit("-Pg", 1)[0]
        shown = str(s.get("shown_page", page))
        spl = (f"pages {s['shown_pages'][0]}–{s['shown_pages'][-1]}") if s.get("shown_pages") else f"page {shown}"
        lp = s.get("label_page", page)      # 104 Stat.'s pages are numbered "1388-602" (id page "1388.602")
        return dict(type="cite", id=cid, k="stat", h=f"{s.get('label_vol', vol)} Stat. {lp}", d="", file=pdf,
                    sub=f"{s['act']} ({s['law']}) · {s['subject']} · Statutes at Large, vol. {vol}",
                    cap=[f"Statutes at Large, vol. {s.get('label_vol', vol)}, page {p}" for p in s.get("shown_pages", [shown])],
                    notes=([dict(w=True, t=s["misprint"])] if s.get("misprint") else []) + [dict(w=False, t=s["where"])],
                    checks=[dict(ok=True, t=(f"Cut from the Statutes at Large on govinfo.gov: {spl} of volume {vol}, in the {s['act']}, which starts on page {s['first_page']}." if s['section']
                                            else f"Cut from the Statutes at Large on govinfo.gov: {spl} of volume {vol}. The {s['act']} ({s['law']}) starts on page {s['first_page']}.")),
                            dict(ok=True, t=f"Page number{'s' if s.get('shown_pages') else ''} {spl.split(' ', 1)[1]} confirmed on the scan.")],
                    links=[dict(t="The whole Act on govinfo.gov", href=f"{GOV}/app/details/{pkg}/{s['granule']}")],
                    copy=s.get("copy") or f"{s['act']}, {s['law'].replace('Pub. L.', 'Pub. L. No.')}, § {s['section']}, {vol} Stat. {s['first_page']}, {shown}",
                    save=s.get("save") or f"{s.get('label_vol', vol)}-Stat-{shown}.pdf",     # Senate Legal Counsel: 'save' (several sections of one Act start on one page)
                    ix=dict(g="stat", sort=f"{int(vol):04d}{float(page):012.3f}", date="", c=f"{vol} Stat. {lp}: {s['act']}" + (f", § {s['section']}" if s['section'] else f" ({s['law']})")))
    if kind == "doc":
        s = DOCS[rest]
        if s.get("nofile"):
            return dict(type="cite", id=cid, k="doc", h=s["h"], d="", file=None, sub=s["sub"], cap=[],
                        notes=[dict(w=True, t="This document is not on govinfo.gov, so its page cannot be shown here. " + s["check"].split(", so")[0] + ".")],
                        checks=[dict(ok=False, t=s["check"])], links=[], copy=s["copy"], save=None,
                        ix=dict(g="doc", sort=s["sort"], date="", c=f"{s['h']}: {s['title']} (not on govinfo.gov)"))
        return dict(type="cite", id=cid, k="doc", h=s["h"], d="", file=pdf, sub=s["sub"],
                    cap=s.get("cap") or [f"{s['h'].split(',')[0]}, page {p}" for p in s["shown"]],
                    notes=s.get("notes_before", []) + [dict(w=False, t=s["where"])],
                    checks=s.get("checks") or [dict(ok=True, t=f"Cut from U.S. Serial Set No. {s['serial']} on govinfo.gov: page{'s' if len(s['shown']) > 1 else ''} {', '.join(map(str, s['shown']))} of the report."),
                            dict(ok=True, t=f"Page number{'s' if len(s['shown']) > 1 else ''} confirmed on the scan.")],
                    links=s.get("links") or [dict(t="The whole report on govinfo.gov", href=f"{GOV}/app/details/{s['pkg']}")],
                    copy=s["copy"], save=s["save"], ix=dict(g="doc", sort=s["sort"], date="", c=f"{s['h']}: {s['title']}"))
    if kind == "sman":
        s = SMAN[rest]
        n = page_count(site, pdf)
        return dict(type="cite", id=cid, k="sman", h=s["h"], d="", file=pdf,
                    sub=f"{s['subject']} · Senate Manual, 1995 edition, page {s['manual_page']}",
                    cap=[f"Senate Manual, page {s['manual_page'] + i}" for i in range(n)],
                    notes=[dict(w=False, t=s["note"]), dict(w=False, t=s["where"])],
                    checks=[dict(ok=True, t=f"Cut from the Senate Manual (1995) on govinfo.gov, the part holding section {s.get('sec', rest)}."),
                            dict(ok=True, t=f"Section number {s.get('sec', rest)} and page number{'s' if n > 1 else ''} {s['manual_page']}{('–' + str(s['manual_page'] + n - 1)) if n > 1 else ''} confirmed on the page{'s' if n > 1 else ''}.")],
                    links=[dict(t="This part of the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/{s['granule']}")],
                    copy=s["copy"], save=s["save"], ix=dict(g="sman", sort=s["sort"], date="", c=f"Section {s.get('sec', rest)}: {s['subject']}"))
    if kind == "const":
        art, sec = rest.split("-")
        a = [k for k, v in ROMAN.items() if str(v) == art][0]
        s = CONST[(a, sec)]
        n = page_count(site, pdf)
        return dict(type="cite", id=cid, k="const", h=f"Constitution of the United States, Article {a}, Section {sec}", d="", file=pdf,
                    sub=f"{s['subject']} · as printed in the Senate Manual, 1995 edition",
                    cap=[f"Senate Manual (the Constitution), page {i + 1} of {n}" for i in range(n)],
                    notes=[dict(w=False, t=s["where"])],
                    checks=[dict(ok=True, t="Cut from the text of the Constitution printed in the Senate Manual (1995) on govinfo.gov.")],
                    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/{s['granule']}")],
                    copy=f"U.S. Const. art. {a}, § {sec}", save=f"US-Constitution-art-{a}-sec-{sec}.pdf",
                    ix=dict(g="const", sort=f"{ROMAN[a]:02d}{int(sec):03d}", date="", c=f"Article {a}, Section {sec}: {s['subject']}"))
    raise KeyError(cid)


def ref_id(r):
    """The source id for a citation or a mention parsed by cites.py (kind rule / const / usc / stat)."""
    if r["kind"] == "rule": return f"rule-{r['rule']}"
    if r["kind"] == "const": return f"const-{ROMAN[r['art']]}-{r['sec']}"
    if r["kind"] == "usc": return f"usc-{r['title']}-{r['sec']}"
    if r["kind"] == "stat": return f"stat-{r['vol']}-{r['page']}"
    if r["kind"] == "doc": return f"doc-{r['series']}-{r['cong']}-{r['num']}" + (f"-p{r['first']}" if r["first"] else "")
    if r["kind"] == "sman": return f"sman-{r['sec']}"
    if r["kind"] == "pl": return "stat-%s-%s" % PL[(r["cong"], r["num"])]
    if r["kind"] == "lawid": return r["id"]
    raise KeyError(r["kind"])


# ---- making the PDFs ----
def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=120).read()


def make(site, cid):
    if cid.endswith("_m"):                  # a misprinted citation's copy of a source (record() above)
        n = make(site, cid[:-2]); shutil.copyfile(os.path.join(site, "law", cid[:-2] + ".pdf"), os.path.join(site, "law", cid + ".pdf")); return n
    from pypdf import PdfReader, PdfWriter
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from slim import slim
    kind, rest = cid.split("-", 1)
    if kind == "rule":
        data = _get(f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-{RULES[rest][0]}.pdf"); pages = RULE_PAGES.get(rest)
    elif kind == "usc":
        u = USC[tuple(rest.split("-"))]
        if u.get("granules"):          # several sections in one file: [(granule, pages to keep or None), ...]
            from pypdf import PdfReader, PdfWriter
            w = PdfWriter()
            for g, keep in u["granules"]:
                rd = PdfReader(io.BytesIO(_get(f"{GOV}/content/pkg/{re.match(r'USCODE-[0-9]+-title[0-9]+', g).group(0)}/pdf/{g}.pdf")))
                for i in (keep or range(1, len(rd.pages) + 1)): w.add_page(rd.pages[i - 1])
            buf = io.BytesIO(); w.write(buf); data = buf.getvalue(); pages = None
        else:
            g = u["granule"]
            data = _get(f"{GOV}/content/pkg/{re.match(r'USCODE-[0-9]+-title[0-9]+', g).group(0)}/pdf/{g}.pdf"); pages = None
    elif kind == "stat":
        s = STAT[tuple(rest.split("-"))]
        data = _get(f"{GOV}/content/pkg/{s['granule'].rsplit('-Pg', 1)[0]}/pdf/{s['granule']}.pdf"); pages = s.get("pdf_pages") or [s["pdf_page"]]
    elif kind == "doc":
        s = DOCS[rest]
        if s.get("nofile"): return
        data = _get(s.get("url") or f"{GOV}/content/pkg/{s['pkg']}/pdf/{s['pkg']}.pdf"); pages = s["pdf_pages"]
    elif kind == "sman":
        s = SMAN[rest]
        data = _get(f"{GOV}/content/pkg/SMAN-104/pdf/{s['granule']}.pdf"); pages = s["pdf_pages"]
    elif kind == "const":
        art, sec = rest.split("-")
        s = CONST[([k for k, v in ROMAN.items() if str(v) == art][0], sec)]
        data = _get(f"{GOV}/content/pkg/SMAN-104/pdf/{s['granule']}.pdf"); pages = list(range(s["pdf_pages"][0], s["pdf_pages"][1] + 1))
    elif kind == "cba":
        data = _get(f"{GOV}/content/pkg/USCODE-1994-title2/pdf/USCODE-1994-title2-{CBA[rest][1]}.pdf"); pages = CBA_PAGES.get(rest)
    else:
        raise KeyError(cid)
    if pages:
        rd, w = PdfReader(io.BytesIO(data)), PdfWriter()
        for p in pages:
            pg = rd.pages[p - 1]
            # govinfo's digital-signature widget (/Annots, "USGPOSignature") points back at the whole source file, so
            # copying it drags the whole volume along (Congressional Approvals: 16.8 MB for two U.S. Reports pages).
            # It is not part of the page; cut_all.py's pages drop it the same way (cutrange.py).
            # Contributions for Senatorial Candidates (2026-12-17): a Statutes granule's first page carries it too (Pub. L.
            # 95-521: 13 pages came to 10 MB with it, the whole 62-page granule); dropped for "stat" as well.
            if kind in ("doc", "stat") and "/Annots" in pg: del pg["/Annots"]
            w.add_page(pg)
        buf = io.BytesIO(); w.write(buf); data = buf.getvalue()
    os.makedirs(os.path.join(site, "law"), exist_ok=True)
    open(os.path.join(site, "law", cid + ".pdf"), "wb").write(data)
    return len(data)


# ---- Committees (2026-12-16) ----
# Footnote 121: "See Public Law 86-272, Title II, approved Sept. 14, 1959" (state taxation of interstate income; Title II
# directs the Senate Finance and House Judiciary Committees to study it, acting separately or jointly)
PL[("86", "272")] = ("73", "555")
# Concurrent Resolutions (p. 447): "pursuant to Public Law 521 of the 78th Congress" (the Federal-Aid Highway Act of 1944, section 2)
STAT[("58", "838")] = dict(granule="STATUTE-58-Pg838-2", pdf_pages=[1, 2], shown_pages=[838, 839], pdf_page=1,
    act="Federal-Aid Highway Act of 1944", law="Pub. L. 78-521", first_page=838, section="2",
    subject="Section 2: the post-war highway program, to start after the war emergency ends or a concurrent resolution finds it relieved",
    where="Public Law 521 (chapter 626, approved December 20, 1944) begins in the lower half of page 838. Its section 2, on page 839, defines the first post-war fiscal year as the one ending on June 30 after the date the President proclaims as the end of the war emergency, “or following the date on which the Congress by a concurrent resolution of the two Houses finds as a fact that the war emergency hereinbefore referred to has been relieved to an extent that will justify proceeding with the highway construction program provided for by this Act, whichever date is the earliest.” House Concurrent Resolution 81 of 1945 (footnote 23) made that finding.",
    copy="Federal-Aid Highway Act of 1944, Pub. L. No. 78-521, § 2, 58 Stat. 838, 839")
STAT[("73", "555")] = dict(granule="STATUTE-73-Pg555", pdf_pages=[1, 2], shown_pages=[555, 556], pdf_page=1,
    act="Act of September 14, 1959 (state taxation of income from interstate commerce)", law="Pub. L. 86-272", first_page=555, section="201",
    subject="Title I: limits on state net income taxes on income from interstate commerce; Title II: study and report by congressional committees",
    where="Public Law 86-272 begins in the upper half of page 555, under the end of Public Law 86-271. Its Title II, “Study and Report by Congressional Committees,” is on page 556: section 201 directs the House Committee on the Judiciary and the Senate Committee on Finance, “acting separately or jointly, or both,” to study state taxation of income from interstate commerce, and section 202 sets their report for July 1, 1962.",
    copy="Act of Sept. 14, 1959, Pub. L. No. 86-272, tit. II, 73 Stat. 555, 556")


# "The following, quoted from 31 U.S.C. 719, 720 and 734 sets forth the law on supplying reports and giving aid to
# congressional committees" (Committees, p. 411): the three sections in the 1994 Code
USC[("31", "719")] = dict(granule="USCODE-1994-title31-subtitleI-chap7-subchapII-sec719", heading="Comptroller General reports", code_page=48,
    copy="31 U.S.C. § 719 (1994)", save="31-USC-719-1994.pdf",
    where="Section 719 starts in the left column of the first page. The three subsections Riddick's quotes are in the right column: (g), on the copies of each report the Comptroller General delivers to committees; (h), on the monthly and yearly lists of reports; and (i), on explaining a report to a committee on request.",
    note="Riddick's quotes three passages of 31 U.S.C. 719 without their subsection letters, under bracketed headings of its own: subsection (i) (“Assistance by General Accounting Office to Congressional Committees”), (g) (“General Accounting Office Reports to Committees of Congress”) and (h) (“Monthly and Annual Reports”). This is the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("31", "720")] = dict(granule="USCODE-1994-title31-subtitleI-chap7-subchapII-sec720", heading="Agency reports", code_page=49,
    copy="31 U.S.C. § 720 (1994)", save="31-USC-720-1994.pdf",
    where="Section 720, “Agency reports,” begins near the foot of the first page, under the notes to section 719, and runs on to the second page: subsection (b) requires the head of an agency to answer the Comptroller General's recommendations within 60 days, to the Committees on Governmental Affairs and Government Operations and, with the first request for appropriations, to the Committees on Appropriations.",
    note="Riddick's quotes section 720 under the heading “[Agency Reports].” This is the 1994 edition of the U.S. Code, the closest edition on govinfo.gov; the House committee there named “Government Operations” was renamed in 1995, as the Code's note says.")
USC[("31", "734")] = dict(granule="USCODE-1994-title31-subtitleI-chap7-subchapIII-sec734", heading="Assignments and details to Congress", code_page=53,
    copy="31 U.S.C. § 734 (1994)", save="31-USC-734-1994.pdf",
    where="Section 734, “Assignments and details to Congress,” is in the right column of the first page, under the notes to section 733: “The Comptroller General may assign or detail an officer or employee of the General Accounting Office to full-time continuous duty with a committee of Congress …”.",
    note="Riddick's quotes section 734(a) under the heading “[Assignment of General Accounting Office Employees With Committees].” This is the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")

# ---- Conferences and Conference Reports (2026-12-16) ----
# "Cleaves' Manual, Senate Manual, p. 181 of 96th Congress" (fns 34, 208, 215, 219) and "p. 153 of the 93d Congress"
# (fn 314): Cleaves' Manual of the Law and Practice in Regard to Conferences and Conference Reports, printed in every
# Senate Manual. govinfo has Manuals only from 1995 on; there it is SMAN-104-pg187 (Manual pp. 187-199).
_CLV = f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg187.pdf"
_CLV_CHECKS = [dict(ok=True, t="Cut from the Senate Manual (1995) on govinfo.gov, the part holding Cleaves' Manual (pages 187–199)."),
               dict(ok=True, t="Page numbers confirmed on the scan.")]
_CLV_LINKS = [dict(t="Cleaves' Manual in the 1995 Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg187")]
DOCS["cleaves-96-man-p181"] = dict(url=_CLV, pdf_pages=[5, 6], shown=[191, 192],
    h="Cleaves' Manual on Conferences, in the Senate Manual", title="Cleaves' Manual of the Law and Practice in Regard to Conferences and Conference Reports",
    sub="Senate Manual, 1995 edition, pages 191–192 (Riddick's cites page 181 of the 96th Congress's Manual)",
    cap=["Senate Manual (1995), page 191", "Senate Manual (1995), page 192"],
    notes_before=[dict(w=False, t="Riddick's cites page 181 of the Senate Manual of the 96th Congress (1979–80), which is not on govinfo.gov. govinfo has Senate Manuals only from 1995 on. These are the same paragraphs of Cleaves' Manual as printed in the 1995 Senate Manual, where they fall on pages 191–192.")],
    where="Page 191, in the middle: “It is also almost the invariable practice to select managers from the members of the committee which considered the bill. * * * But sometimes in order to give representation to a strong or prevailing sentiment in the House the Speaker goes outside the ranks of the committee” (the passage Riddick's quotes, footnote 34). Page 192, under “Instructions to Conferees”: paragraph 21 (section 147), “It is in order to instruct conferees, and the resolution of instruction should be offered after the House has voted to insist and ask a conference and before the conferees have been appointed” (footnote 208), citing among others “40th Cong., 2d sess., S. Jour., p. 119”; paragraph 25 (section 151), “The motion to instruct conferees is amendable” (footnote 215), citing the same Journal page; and paragraph 26 (section 152), “A conference report may be received although it may be in violation of instructions given to the conferees” (footnote 219).",
    checks=_CLV_CHECKS, links=_CLV_LINKS,
    copy="Cleaves' Manual, Senate Manual, S. Doc. No. 104-1, at 191–92 (1995)", save="Cleaves-Manual-Senate-Manual-1995-p191.pdf", sort="1995a")
DOCS["cleaves-93-man-p153"] = dict(url=_CLV, pdf_pages=[5], shown=[191],
    h="Cleaves' Manual on Conferences, in the Senate Manual", title="Cleaves' Manual of the Law and Practice in Regard to Conferences and Conference Reports",
    sub="Senate Manual, 1995 edition, page 191 (Riddick's cites page 153 of the 93d Congress's Manual)",
    cap=["Senate Manual (1995), page 191"],
    notes_before=[dict(w=False, t="Riddick's cites page 153 of the Senate Manual of the 93d Congress (1973–74), which is not on govinfo.gov. govinfo has Senate Manuals only from 1995 on. This is the same passage of Cleaves' Manual as printed in the 1995 Senate Manual, where it falls on page 191.")],
    where="Page 191, in the lower half, the paragraph marked 143.4 in the margin: “The managers of the two Houses while in conference vote separately, the majority determining the attitude to be taken toward the propositions of the other House.” These are the words Riddick's quotes.",
    checks=_CLV_CHECKS, links=_CLV_LINKS,
    copy="Cleaves' Manual, Senate Manual, S. Doc. No. 104-1, at 191 (1995)", save="Cleaves-Manual-Senate-Manual-1995-p191-sec143.pdf", sort="1995b")

# Congress (part 32): "Under the Constitution, Congress meets on January 3" (text, p. 494): the Twentieth Amendment, section 2.
DOCS["const-amdt20-s2"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg907.pdf", pdf_pages=[13], shown=[919],
    h="Constitution of the United States, Amendment XX, Section 2", title="Twentieth Amendment, Section 2: Congress assembles on January 3",
    sub="As printed in the Senate Manual, 1995 edition, page 919",
    cap=["Senate Manual (1995), page 919"],
    notes_before=[dict(w=False, t="Riddick's names no section here; the rule that Congress meets on January 3 unless it sets another day by law is section 2 of the Twentieth Amendment. Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="In the lower half of the page, under “AMENDMENT [XX]” (Senate Manual section 790): “SECTION 2. The Congress shall assemble at least once in every year, and such meeting shall begin at noon on the 3d day of January, unless they shall by law appoint a different day.”",
    checks=[dict(ok=True, t="Cut from the amendments to the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 907–927)."),
            dict(ok=True, t="Page number 919 and the amendment's heading confirmed on the scan.")],
    links=[dict(t="The amendments to the Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg907")],
    copy="U.S. Const. amend. XX, § 2", save="US-Constitution-amendment-XX-sec-2.pdf", sort="0020")


# ---- Congressional Approvals and Disapprovals (part 33, 2026-12-16) ----
# Supreme Court decisions named in the text, from govinfo's United States Reports (USREPORTS-<vol>).
_USR = f"{GOV}/content/pkg"
DOCS["usrep-462-919"] = dict(url=f"{_USR}/USREPORTS-462/pdf/USREPORTS-462-919.pdf", pdf_pages=[1, 41], shown=[919, 959],
    h="Immigration and Naturalization Service v. Chadha, 462 U.S. 919 (1983)", title="INS v. Chadha: the legislative veto struck down (June 23, 1983)",
    sub="United States Reports, vol. 462, pages 919 and 959 · decided June 23, 1983",
    cap=["United States Reports, vol. 462, page 919", "United States Reports, vol. 462, page 959"],
    notes_before=[dict(w=False, t="The whole decision runs from page 919 to page 1013 of volume 462. Shown here are its first page and the page where the Court’s opinion ends with its holding.")],
    where="Page 919 opens the case: “Immigration and Naturalization Service v. Chadha et al.,” “Decided June 23, 1983,” and the syllabus begins: “Section 244(c)(2) of the Immigration and Nationality Act (Act) authorizes either House of Congress, by resolution, to invalidate the decision of the Executive Branch …”. On page 959, part V of the Court’s opinion: “We hold that the congressional veto provision in § 244(c)(2) is severable from the Act and that it is unconstitutional. Accordingly, the judgment of the Court of Appeals is Affirmed.” Justice Powell’s concurrence begins below it: “The Court’s decision, based on the Presentment Clauses, Art. I, § 7, cls. 2 and 3, apparently will invalidate every use of the legislative veto.”",
    checks=[dict(ok=True, t="Cut from the United States Reports on govinfo.gov: the decision INS v. Chadha, 462 U.S. 919 (98 pages), its first and 41st pages."),
            dict(ok=True, t="Page numbers 919 and 959 and the decision date confirmed on the scan.")],
    links=[dict(t="The whole decision on govinfo.gov", href=f"{GOV}/app/details/USREPORTS-462/USREPORTS-462-919")],
    copy="INS v. Chadha, 462 U.S. 919, 959 (1983)", save="INS-v-Chadha-462-US-919.pdf", sort="1983a")
DOCS["usrep-463-1216"] = dict(url=f"{_USR}/USREPORTS-463/pdf/USREPORTS-463.pdf", pdf_pages=[1200], shown=[1216],
    h="Process Gas Consumers Group v. Consumer Energy Council of America; United States Senate v. Federal Trade Commission, 463 U.S. 1216 (1983)",
    title="The Supreme Court’s orders of July 6, 1983, affirming the rulings against the Natural Gas Policy Act and FTC vetoes",
    sub="United States Reports, vol. 463, page 1216 (orders) · July 6, 1983",
    cap=["United States Reports, vol. 463, page 1216"],
    notes_before=[dict(w=False, t="Riddick’s names no case here. On July 6, 1983 the Supreme Court decided both matters in one order, printed among its orders on page 1216 of volume 463, without an opinion of its own (Justice White’s dissent follows on pages 1216–1219). govinfo.gov files the orders only inside the whole volume, so this page was cut from the volume’s PDF.")],
    where="Under “July 6, 1983 — Affirmed on Appeal”: in Nos. 81-2008, 81-2020, 81-2151 and 81-2171 (Process Gas Consumers Group and others v. Consumer Energy Council of America) the “Judgment … affirmed”; and in Nos. 82-935 and 82-1044 (United States Senate and United States House of Representatives v. Federal Trade Commission) the “Judgment … affirmed.” The note at the end gives the appeals court decisions affirmed: “218 U. S. App. D. C. 34, 673 F. 2d 425” (the Natural Gas Policy Act’s one-House veto) and “223 U. S. App. D. C. 386, 691 F. 2d 575” (the Federal Trade Commission Improvements Act’s two-House veto).",
    checks=[dict(ok=True, t="Cut from the United States Reports on govinfo.gov: vol. 463 (October Term 1982, June 24 through September 27, 1983), the orders section, PDF page 1200 of the whole volume."),
            dict(ok=True, t="Page number 1216 and the date July 6, 1983 confirmed on the scan.")],
    links=[dict(t="Volume 463 of the United States Reports on govinfo.gov", href=f"{GOV}/app/details/USREPORTS-463")],
    copy="Process Gas Consumers Grp. v. Consumer Energy Council of Am., 463 U.S. 1216 (1983) (mem.); U.S. Senate v. FTC, 463 U.S. 1216 (1983) (mem.)",
    save="463-US-1216-orders-1983-07-06.pdf", sort="1983b")
# Nominations (part 88, 2026-12-17), fn 57: "see Supreme Court decision on right of Mr. Smith to his office" (no case named)
DOCS["usrep-286-6"] = dict(url=f"{_USR}/USREPORTS-286/pdf/USREPORTS-286-6.pdf", pdf_pages=[1, 2, 44], shown=[6, 7, 49],
    h="United States v. Smith, 286 U.S. 6 (1932)", title="United States v. Smith: George Otis Smith keeps his office (May 2, 1932)",
    sub="United States Reports, vol. 286, pages 6, 7 and 49 · decided May 2, 1932",
    cap=["United States Reports, vol. 286, page 6", "United States Reports, vol. 286, page 7", "United States Reports, vol. 286, page 49"],
    notes_before=[dict(w=False, t="Riddick’s names no case here. The decision on Mr. Smith’s right to his office is United States v. George Otis Smith, decided May 2, 1932; it runs from page 6 to page 49 of volume 286. Shown here are its first two pages (the case’s heading and the syllabus, which sums up the holding) and its last page, with the judgment. The top of page 6 is the end of the case before it.")],
    where="Halfway down page 6: “United States v. George Otis Smith. Certificate from the Court of Appeals of the District of Columbia. No. 694. Argued March 21, 22, 1932.—Decided May 2, 1932.” The syllabus, running onto page 7, sums up the holding: when the Senate had confirmed a nomination and on the same day by unanimous consent had the President notified, and the President had commissioned the nominee, who took the oath and entered upon his duties, the Senate could not then reconsider the confirmation and so remove him. At the top of page 49: “The judgment of the Supreme Court of the District is Affirmed.” (The next case, General Motors Acceptance Corp. v. United States, begins below it.)",
    checks=[dict(ok=True, t="Cut from the United States Reports on govinfo.gov: the decision United States v. Smith, 286 U.S. 6 (44 pages), its first, second and last pages."),
            dict(ok=True, t="Page numbers 6, 7 and 49 and the decision date confirmed on the scan.")],
    links=[dict(t="The whole decision on govinfo.gov", href=f"{GOV}/app/details/USREPORTS-286/USREPORTS-286-6")],
    copy="United States v. Smith, 286 U.S. 6 (1932)", save="United-States-v-Smith-286-US-6.pdf", sort="1932a")
DOCS["const-art2-s2c2"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[11, 12], shown=[899, 900],
    h="Constitution of the United States, Article II, Section 2, Clause 2", title="Article II, Section 2: the President nominates, with the Senate's advice and consent",
    sub="As printed in the Senate Manual, 1995 edition, pages 899–900",
    cap=["Senate Manual (1995), page 899", "Senate Manual (1995), page 900"],
    notes_before=[dict(w=False, t="Riddick's quotes the part of Article II, section 2, clause 2, that concerns nominations. Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="Clause 2 (Senate Manual section 762.10) begins at the foot of page 899: “He shall have Power, by and with the Advice and Consent of the Senate, to make Treaties, provided two-thirds of the Senators present concur; and he shall nominate, and by and with the Advice and Consent of the Senate, shall appoint Ambassadors, other public Ministers …”, and runs onto the top of page 900: “… and Consuls, Judges of the supreme Court, and all other Officers of the United States, whose Appointments are not herein otherwise provided for, and which shall be established by Law …”.",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page numbers 899 and 900 and the text of the clause confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. II, § 2, cl. 2", save="US-Constitution-art-II-sec-2-cl-2.pdf", sort="0002-2")
USC[("5", "5503")] = dict(granule="USCODE-1994-title5-partIII-subpartD-chap55-subchapI-sec5503", heading="Recess appointments", code_page=377,
    where="Section 5503 is at the foot of the left-hand column, under the heading “§ 5503. Recess appointments”, and runs into the right-hand column: subsection (a), “Payment for services may not be made from the Treasury of the United States to an individual appointed during a recess of the Senate to fill a vacancy in an existing office …”, its three exceptions, and subsection (b), on submitting the nomination “not later than 40 days after the beginning of the next session of the Senate.” (govinfo.gov's file for the section is this one page, which also holds the end of § 5502 and the start of § 5504.)",
    note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
DOCS["usrep-480-678"] = dict(url=f"{_USR}/USREPORTS-480/pdf/USREPORTS-480-678.pdf", pdf_pages=[1, 2, 8], shown=[678, 679, 685],
    h="Alaska Airlines, Inc. v. Brock, 480 U.S. 678 (1987)", title="Alaska Airlines v. Brock: a legislative veto severed from the Airline Deregulation Act (March 25, 1987)",
    sub="United States Reports, vol. 480, pages 678, 679 and 685 · decided March 25, 1987",
    cap=["United States Reports, vol. 480, page 678", "United States Reports, vol. 480, page 679", "United States Reports, vol. 480, page 685"],
    notes_before=[dict(w=False, t="The whole decision runs from page 678 to page 697 of volume 480. Shown here are the syllabus (pages 678–679) and page 685, which holds both passages Riddick’s quotes. Riddick’s prints the first quotation with a capital “The” and the second with “executive” in small letters; the Court’s text reads “the unconstitutional provision must be severed …” and “to the Executive or to an independent agency.”")],
    where="Page 678: “Alaska Airlines, Inc., et al. v. Brock, Secretary of Labor, et al.,” “Decided March 25, 1987”; the syllabus describes § 43(f)(3) of the Airline Deregulation Act, under which a final regulation of the Employee Protection Program takes effect “unless during that period either House of Congress adopts a resolution disapproving it,” and holds: “Section 43(f)(3)’s legislative-veto provision is severable from the remainder of the EPP program.” Page 679: “Blackmun, J., delivered the opinion for a unanimous Court.” Page 685, the lower half: “Some delegations of power to the Executive or to an independent agency may have been so controversial or so broad that Congress would have been unwilling to make the delegation without a strong oversight mechanism. The final test, for legislative vetos as well as for other provisions, is the traditional one: the unconstitutional provision must be severed unless the statute created in its absence is legislation that Congress would not have enacted.”",
    checks=[dict(ok=True, t="Cut from the United States Reports on govinfo.gov: the decision Alaska Airlines, Inc. v. Brock, 480 U.S. 678 (20 pages), its 1st, 2d and 8th pages."),
            dict(ok=True, t="Page numbers 678, 679 and 685 and the decision date confirmed on the scan.")],
    links=[dict(t="The whole decision on govinfo.gov", href=f"{GOV}/app/details/USREPORTS-480/USREPORTS-480-678")],
    copy="Alaska Airlines, Inc. v. Brock, 480 U.S. 678, 685 (1987)", save="Alaska-Airlines-v-Brock-480-US-678.pdf", sort="1987a")
DOCS["newhaven-809-f2d-900"] = dict(nofile=True, h="City of New Haven v. United States, 809 F.2d 900 (D.C. Cir. 1987)",
    title="The deferral authority of the 1974 Impoundment Control Act held to fall with its legislative veto",
    sub="City of New Haven v. United States; National League of Cities v. Pierce; City of Chicago v. Department of Housing and Urban Development · U.S. District Court for the District of Columbia (1986) and Court of Appeals for the D.C. Circuit (January 20, 1987)",
    check="These are decisions of the lower federal courts (the district court’s, 634 F. Supp. 1449 (D.D.C. 1986), and the court of appeals’, 809 F.2d 900 (D.C. Cir. 1987), which decided the three cases together), printed in the Federal Supplement and the Federal Reporter; govinfo.gov does not have those reporters or court opinions of those years, so they cannot be shown",
    copy="City of New Haven v. United States, 809 F.2d 900 (D.C. Cir. 1987), aff’g 634 F. Supp. 1449 (D.D.C. 1986)", sort="1987b")

# Statutes at Large pages for the Public Laws the chapter names (found and checked by four helpers, each page number
# confirmed on the scan; 'misprint' holds the orange note where Riddick's description or title differs from the law).
STAT[('87', '556')] = {'granule': 'STATUTE-87-Pg555', 'pdf_pages': [2, 3], 'shown_pages': [556, 557], 'pdf_page': 2, 'act': 'War Powers Resolution', 'law': 'Pub. L. 93-148', 'first_page': 555, 'section': '5', 'subject': 'Section 5: congressional action; removal of forces by concurrent resolution', 'where': 'Section 5 (“Congressional Action”) begins in the middle of page 556. Section 5(c) starts in the last lines of page 556 and ends at the top of page 557: “at any time that United States Armed Forces are engaged in hostilities outside the territory of the United States, its possessions and territories without a declaration of war or specific statutory authorization, such forces shall be removed by the President if the Congress so directs by concurrent resolution.”', 'copy': 'War Powers Resolution, Pub. L. No. 93-148, § 5, 87 Stat. 555, 556–57 (1973)', 'misprint': 'Riddick’s says the President may be directed “by a resolution enacted into law,” but the 1973 law (section 5(c)) says “by concurrent resolution,” which is not presented to the President. Riddick’s wording describes the later, post-1983 approach, not this text.'}
STAT[('87', '557')] = {'granule': 'STATUTE-87-Pg555', 'pdf_pages': [3, 4], 'shown_pages': [557, 558], 'pdf_page': 3, 'act': 'War Powers Resolution', 'law': 'Pub. L. 93-148', 'first_page': 555, 'section': '6, 7', 'subject': 'Sections 6 and 7: congressional priority procedures for joint and concurrent resolutions', 'where': 'Section 6 (“Congressional Priority Procedures for Joint Resolution or Bill”) begins near the top of page 557. Section 6(b) says a joint resolution or bill reported by the committee “shall become the pending business of the House in question (in the case of the Senate the time for debate shall be equally divided between the proponents and the opponents), and shall be voted on within three calendar days thereafter, unless such House shall otherwise determine by yeas and nays.” Section 7, for concurrent resolutions, begins in the lower half of page 557 with the same “within three calendar days” rule and ends at the top of page 558.', 'copy': 'War Powers Resolution, Pub. L. No. 93-148, §§ 6–7, 87 Stat. 555, 557–58 (1973)'}
STAT[('88', '408')] = {'granule': 'STATUTE-88-Pg399-2', 'pdf_pages': [10], 'shown_pages': [408], 'pdf_page': 10, 'act': 'Department of Defense Appropriation Authorization Act, 1975', 'law': 'Pub. L. 93-365', 'first_page': 399, 'section': '709', 'subject': 'Section 709: export of DOD-developed goods, technology and techniques; disapproval by concurrent resolution', 'where': 'Section 709 fills page 408. In section 709(c), in the middle of the page, if the President disagrees with a Defense Secretary’s recommendation to stop an export to a controlled country, the export application may be approved after 60 days of continuous session “unless within such 60 day period Congress has adopted a concurrent resolution disapproving the application for the export of such goods, technology, or techniques.”', 'copy': 'Department of Defense Appropriation Authorization Act, 1975, Pub. L. No. 93-365, § 709, 88 Stat. 399, 408 (1974)'}
STAT[('89', '860')] = {'granule': 'STATUTE-89-Pg849', 'pdf_pages': [12], 'shown_pages': [860], 'pdf_page': 12, 'act': 'International Development and Food Assistance Act of 1975', 'law': 'Pub. L. 94-161', 'first_page': 849, 'section': '310', 'subject': 'Section 310: human rights; termination of assistance by concurrent resolution (new section 116 of the Foreign Assistance Act of 1961)', 'where': 'Section 310, in the upper third of page 860, inserts a new section 116 (“Human Rights”) into the Foreign Assistance Act of 1961. Section 116(a) bars aid to a government that “engages in a consistent pattern of gross violations of internationally recognized human rights,” and section 116(b), in the middle of the page, provides that if either committee or either House disagrees with the Administrator’s justification “it may initiate action to terminate assistance to any country by a concurrent resolution under section 617 of this Act.”', 'copy': 'International Development and Food Assistance Act of 1975, Pub. L. No. 94-161, § 310, 89 Stat. 849, 860 (1975)'}
STAT[('90', '741')] = {'granule': 'STATUTE-90-Pg729', 'pdf_pages': [13, 14, 15], 'shown_pages': [741, 742, 743], 'pdf_page': 13, 'act': 'International Security Assistance and Arms Export Control Act of 1976', 'law': 'Pub. L. 94-329', 'first_page': 729, 'section': '211', 'subject': 'Section 211: congressional review of arms sales (new section 36(b) of the Arms Export Control Act); objection by concurrent resolution', 'where': 'Section 211 (begun on page 740) rewrites section 36 of the Foreign Military Sales Act, which this same law renames the Arms Export Control Act. Section 36(b)(1) begins near the bottom of page 741: for “any letter of offer to sell any defense articles or services under this Act for $25,000,000 or more, or any major defense equipment for $7,000,000 or more,” the President must first send Congress a certification. In the upper part of page 743 it provides: “The letter of offer shall not be issued if the Congress, within thirty calendar days after receiving such certification, adopts a concurrent resolution stating that it objects to the proposed sale, unless the President states in his certification that an emergency exists …”', 'copy': 'International Security Assistance and Arms Export Control Act of 1976, Pub. L. No. 94-329, § 211, 90 Stat. 729, 741–43 (1976)', 'misprint': 'Riddick’s calls it the “International Security Assistance and Arms Control Act of 1976”; the law’s short title is the “International Security Assistance and Arms Export Control Act of 1976” (Riddick’s leaves out “Export”).'}
STAT[('100', '9')] = {'granule': 'STATUTE-100-Pg9', 'pdf_pages': [1], 'shown_pages': [9], 'pdf_page': 1, 'act': 'Act of February 12, 1986', 'law': 'Pub. L. 99-247', 'first_page': 9, 'section': '1(b)', 'subject': 'Section 1(b): arms-sale objections in section 36(b) of the Arms Export Control Act changed to joint resolutions', 'where': 'The Act’s title says it requires “that congressional vetoes of certain arms export proposals be enacted into law.” Subsection (b), in the upper middle of page 9, amends section 36(b) of the Arms Export Control Act “by striking out “adopts a concurrent resolution stating that it objects to” and inserting in lieu thereof “enacts a joint resolution prohibiting”,” and inserts “joint” before “resolution” in paragraph (2).', 'copy': 'Act of Feb. 12, 1986, Pub. L. No. 99-247, § 1(b), 100 Stat. 9, 9 (1986)'}
STAT[('90', '1255')] = {'granule': 'STATUTE-90-Pg1255', 'pdf_pages': [1, 2], 'shown_pages': [1255, 1256], 'pdf_page': 1, 'act': 'National Emergencies Act', 'law': 'Pub. L. 94-412', 'first_page': 1255, 'section': '202', 'subject': 'Section 202: termination of national emergencies by concurrent resolution', 'where': 'Section 202(a), at the bottom of page 1255, provides that a national emergency declared by the President “shall terminate if— (1) Congress terminates the emergency by concurrent resolution; or (2) the President issues a proclamation terminating the emergency.” Page 1256 continues with the effect of termination, the six-month review vote in subsection (b), and the expedited procedures for such concurrent resolutions in subsection (c).', 'copy': 'National Emergencies Act, Pub. L. No. 94-412, § 202, 90 Stat. 1255, 1255–56 (1976)'}
STAT[('99', '448')] = {'granule': 'STATUTE-99-Pg405', 'pdf_pages': [44], 'shown_pages': [448], 'pdf_page': 44, 'act': 'Foreign Relations Authorization Act, Fiscal Years 1986 and 1987', 'law': 'Pub. L. 99-93', 'first_page': 405, 'section': '801', 'subject': 'Section 801: termination of national emergencies by joint resolution', 'where': 'Section 801 (“Termination of National Emergencies by Joint Resolution”), in the lower half of page 448, amends section 202 of the National Emergencies Act so that an emergency ends if “there is enacted into law a joint resolution terminating the emergency,” and replaces “concurrent” with “joint” in subsections (a), (b) and (c).', 'copy': 'Foreign Relations Authorization Act, Fiscal Years 1986 and 1987, Pub. L. No. 99-93, § 801, 99 Stat. 405, 448 (1985)'}
STAT[('91', '308')] = {'granule': 'STATUTE-91-Pg308', 'pdf_pages': [1, 2], 'shown_pages': [308, 309], 'pdf_page': 1, 'act': 'International Navigational Rules Act of 1977', 'law': 'Pub. L. 95-75', 'first_page': 308, 'section': '3', 'subject': 'Section 3: proclamation of the International Regulations; amendments may be disapproved by concurrent resolution', 'where': 'Section 3(d)(1), at the bottom of page 308, provides that if “the Congress adopts a resolution of disapproval, such resolution shall be transmitted to the President and shall constitute an objection by the United States to the proposed amendment.” Section 3(d)(2), at the top of page 309, defines “resolution of disapproval” as “a concurrent resolution initiated by either House of the Congress.”', 'copy': 'International Navigational Rules Act of 1977, Pub. L. No. 95-75, § 3, 91 Stat. 308, 308–09 (1977)', 'misprint': 'The law does not let Congress disapprove the President’s proclamation of the International Regulations; the concurrent resolution of disapproval applies only to proposed amendments to those Regulations, and it counts as a United States objection to the amendment.'}
STAT[('91', '1628')] = {'granule': 'STATUTE-91-Pg1625', 'pdf_pages': [4], 'shown_pages': [1628], 'pdf_page': 4, 'act': 'Act of December 28, 1977 (title II: International Emergency Economic Powers Act)', 'law': 'Pub. L. 95-223', 'first_page': 1625, 'section': '207', 'subject': 'Section 207: savings provision; powers end if Congress terminates the emergency by concurrent resolution', 'where': 'Section 207(b), in the lower half of page 1628, provides that the continued authorities “may not continue to be exercised under this section if the national emergency is terminated by the Congress by concurrent resolution pursuant to section 202 of the National Emergencies Act and if the Congress specifies in such concurrent resolution that such authorities may not continue to be exercised under this section.”', 'copy': 'Act of Dec. 28, 1977, Pub. L. No. 95-223, § 207, 91 Stat. 1625, 1628 (1977)', 'misprint': 'The Act (whose title II is the International Emergency Economic Powers Act) does not itself create the termination resolution: emergencies declared under section 202 are ended by concurrent resolution under section 202 of the National Emergencies Act, and this law only refers to that procedure (section 207(b)).'}
STAT[('92', '139')] = {'granule': 'STATUTE-92-Pg120', 'pdf_pages': [20, 21], 'shown_pages': [139, 140], 'pdf_page': 20, 'act': 'Nuclear Non-Proliferation Act of 1978', 'law': 'Pub. L. 95-242', 'first_page': 120, 'section': '308', 'subject': 'Section 308: congressional review procedures (new section 130 of the Atomic Energy Act of 1954)', 'where': 'Section 308, in the lower half of page 139, adds a new section 130 to the Atomic Energy Act of 1954, which covers the President’s submissions under “subsection 123 d., 126 a. (2), 126 b. (2), 128 b., 129, 131 a. (3), or 131 f. (1) (A)” (agreements for cooperation, exports, and spent-fuel arrangements) and a resolution “stating in substance that the Congress approves or disapproves such submission.” Subsection f., near the bottom of page 140, says “the term ‘resolution’ means a concurrent resolution of the Congress.”', 'copy': 'Nuclear Non-Proliferation Act of 1978, Pub. L. No. 95-242, § 308, 92 Stat. 120, 139–40 (1978)'}
STAT[('99', '160')] = {'granule': 'STATUTE-99-Pg120', 'pdf_pages': [41, 42], 'shown_pages': [160, 161], 'pdf_page': 41, 'act': 'Export Administration Amendments Act of 1985 (titles I and II); title III: Nuclear Agreements for Cooperation', 'law': 'Pub. L. 99-64', 'first_page': 120, 'section': '301', 'subject': 'Section 301: agreements for nuclear cooperation reviewed by joint resolution', 'where': 'Section 301(b), in the upper half of page 160, amends section 123 d. of the Atomic Energy Act of 1954 “by striking out ‘adopts a concurrent resolution’ and inserting in lieu thereof ‘adopts, and there is enacted, a joint resolution’.” The new subsection 130 i., at the top of page 161, defines that “joint resolution” as one stating “That the Congress (does or does not) favor the proposed agreement for cooperation.”', 'copy': 'Export Administration Amendments Act of 1985, Pub. L. No. 99-64, § 301, 99 Stat. 120, 160–61 (1985)', 'misprint': 'The 1985 change to a joint resolution covers only proposed agreements for cooperation (section 123 d.); the concurrent-resolution reviews of spent-fuel arrangements and of exports were not changed by this law. Also, the short title “Export Administration Amendments Act of 1985” covers only titles I and II; the nuclear amendment is in title III.'}
STAT[('99', '139')] = {'granule': 'STATUTE-99-Pg120', 'pdf_pages': [20, 21], 'shown_pages': [139, 140], 'pdf_page': 20, 'act': 'Export Administration Amendments Act of 1985', 'law': 'Pub. L. 99-64', 'first_page': 120, 'section': '110', 'subject': 'Section 110: short supply controls; crude oil exports and agricultural export controls need a joint resolution', 'where': 'Section 110(a), near the bottom of page 139, amends the crude oil provision (section 7(d)) so that exports go ahead only if Congress “agrees to a joint resolution which approves such exports on the basis of those findings, and which is thereafter enacted into law.” Section 110(d), in the lower half of page 140, rewrites section 7(g)(3) so that controls on an agricultural commodity stay in effect only if “the Congress, within 60 days after the date of its receipt of the report, adopts a joint resolution pursuant to paragraph (4) approving the imposition of the export controls.”', 'copy': 'Export Administration Amendments Act of 1985, Pub. L. No. 99-64, § 110, 99 Stat. 120, 139–40 (1985)'}
STAT[('92', '2341')] = {'granule': 'STATUTE-92-Pg2143', 'pdf_pages': [199], 'shown_pages': [2341], 'pdf_page': 199, 'act': 'Education Amendments of 1978', 'law': 'Pub. L. 95-561', 'first_page': 2143, 'section': '1212', 'subject': 'Section 1212: control of paperwork; procedures subject to disapproval under section 431 of the General Education Provisions Act', 'where': 'Section 1212 adds a new section 400A to the General Education Provisions Act; its subsection (e)(2), in the upper part of page 2341, provides that the procedures “shall be considered regulations for the purpose of section 431 and shall be submitted subject to disapproval in accordance with section 431(e) of this Act for a period of not to exceed 60 days.”', 'copy': 'Education Amendments of 1978, Pub. L. No. 95-561, § 1212, 92 Stat. 2143, 2341 (1978)', 'misprint': 'This law has no disapproval resolution of its own: the review of education regulations by concurrent resolution is in section 431 of the General Education Provisions Act (enacted in 1974), which this law does not amend; it only makes rules under it subject to that review (for example section 1212, and section 1138 on page 2327).'}
STAT[('94', '393')] = {'granule': 'STATUTE-94-Pg374', 'pdf_pages': [20], 'shown_pages': [393], 'pdf_page': 20, 'act': 'Federal Trade Commission Improvements Act of 1980', 'law': 'Pub. L. 96-252', 'first_page': 374, 'section': '21', 'subject': 'Section 21: congressional review of FTC rules; disapproval by concurrent resolution', 'where': 'Section 21(a)(2), in the lower half of page 393, provides that an FTC final rule “shall become effective in accordance with its terms unless, before the end of the period of 90 calendar days of continuous session after the date such final rule is submitted to the Congress, both Houses of the Congress adopt a concurrent resolution disapproving such final rule.”', 'copy': 'Federal Trade Commission Improvements Act of 1980, Pub. L. No. 96-252, § 21, 94 Stat. 374, 393 (1980)'}
STAT[('94', '1213')] = {'granule': 'STATUTE-94-Pg1208', 'pdf_pages': [6, 7, 8], 'shown_pages': [1213, 1214, 1215], 'pdf_page': 6, 'act': 'Multiemployer Pension Plan Amendments Act of 1980', 'law': 'Pub. L. 96-364', 'first_page': 1208, 'section': '102', 'subject': 'Section 102: new ERISA section 4022A; premium schedules approved, or supplemental premiums disapproved, by concurrent resolution', 'where': 'Section 102 inserts a new section 4022A into the Employee Retirement Income Security Act of 1974. On page 1213, subsection (f)(2)(B) provides that “The revised schedule of increased premiums referred to in subparagraph (A)(ii) or (A)(iii) shall go into effect as approved by the Congress by concurrent resolution,” and (f)(3)(B) does the same for revised schedules that raise guarantees. For the voluntary supplemental program, subsection (g)(4), at the foot of page 1214 and top of page 1215, says no revised premium schedule “shall go into effect unless— (i) the revised schedule is submitted to the Congress, and (ii) a concurrent resolution described in subparagraph (B) is not adopted before the close of the 60th legislative day after such schedule is submitted,” the resolution reading “That the Congress disapproves the revised premium schedule ….” (A parallel approval rule for revised premium schedules is in section 105, amending section 4006(a)(2), on page 1264.)', 'copy': 'Multiemployer Pension Plan Amendments Act of 1980, Pub. L. No. 96-364, § 102, 94 Stat. 1208, 1213–15 (1980)', 'misprint': 'Riddick’s calls it the “Multiemployer Pension Public Plan Amendments Act of 1980”; the law’s short title (section 1) is the “Multiemployer Pension Plan Amendments Act of 1980” — there is no “Public” in it.'}
STAT[('100', '242')] = {'granule': 'STATUTE-100-Pg82', 'pdf_pages': [161], 'shown_pages': [242], 'pdf_page': 161, 'act': 'Consolidated Omnibus Budget Reconciliation Act of 1985', 'law': 'Pub. L. 99-272', 'first_page': 82, 'section': '11005', 'subject': 'Section 11005: PBGC premium schedules to be approved or disapproved by joint resolution instead of concurrent resolution', 'where': 'Section 11005 is in title XI, the “Single-Employer Pension Plan Amendments Act of 1986.” Its subsection (c), headed “APPROVAL BY JOINT RESOLUTION OF RECOMMENDATIONS OF THE PENSION BENEFIT GUARANTY CORPORATION,” fills most of page 242: it strikes out “the Congress approves such revised schedule by a concurrent resolution” in section 4006(a)(2) and inserts “a joint resolution approving such revised schedule is enacted,” and in section 4022A(f) and (g)(4) replaces “concurrent” with “joint” throughout, so a disapproval resolution now ends “is hereby disapproved.”', 'copy': 'Consolidated Omnibus Budget Reconciliation Act of 1985, Pub. L. No. 99-272, § 11005(c), 100 Stat. 82, 242 (1986)'}
STAT[('92', '641')] = {'granule': 'STATUTE-92-Pg629', 'pdf_pages': [13, 40], 'shown_pages': [641, 668], 'pdf_page': 13, 'act': 'Outer Continental Shelf Lands Act Amendments of 1978', 'law': 'Pub. L. 95-372', 'first_page': 629, 'section': '205, 208', 'subject': 'Sections 205 and 208: one-House disapproval of new bidding systems; concurrent-resolution disapproval of oil and gas exports', 'where': 'Section 205 rewrites section 8(a) of the Outer Continental Shelf Lands Act; in the middle of page 641, new paragraph (4)(A) says “The Secretary of Energy shall submit any bidding system authorized in subparagraph (H) of paragraph (1) to the Senate and House of Representatives. The Secretary may institute such bidding system unless either the Senate or the House of Representatives passes a resolution of disapproval within thirty days after receipt of the bidding system.” Section 208 adds a new section 28, “LIMITATION ON EXPORT,” to that Act; in the middle of page 668, subsection (c) provides that “If the Congress within such time period passes a concurrent resolution of disapproval stating disagreement with the President’s finding concerning the national interest, further exports made pursuant to such Presidential finding shall cease.”', 'copy': 'Outer Continental Shelf Lands Act Amendments of 1978, Pub. L. No. 95-372, §§ 205, 208, 92 Stat. 629, 641, 668 (1978)'}
STAT[('92', '3370')] = {'granule': 'STATUTE-92-Pg3350', 'pdf_pages': [21, 23, 31], 'shown_pages': [3370, 3372, 3380], 'pdf_page': 21, 'act': 'Natural Gas Policy Act of 1978', 'law': 'Pub. L. 95-621', 'first_page': 3350, 'section': '122, 202, 206', 'subject': 'Sections 122, 202 and 206: concurrent resolutions on reimposed price controls; one-House disapproval of incremental pricing rules and exemptions', 'where': 'Section 122, in the lower half of page 3370, lets “The President, in accordance with subsection (c)(1), or the Congress, in accordance with subsection (c)(2),” reimpose maximum lawful prices; a Presidential order takes effect “unless during such 30 calendar days of continuous session of Congress, the Congress adopts a concurrent resolution of disapproval,” and Congress itself acts “by the adoption of a concurrent resolution” (section 122(c)(2), top of page 3371). Section 202(c), in the lower half of page 3372, lets the Commission’s pass-through amendment take effect “unless, during such 30 day period of continuous session of Congress, either House of the Congress adopts a resolution of disapproval”; section 206(d)(2), in the upper half of page 3380, applies the same one-House veto to “Any rule which provides for any exemption under this subsection.” (Section 507, page 3406, gives the wording of all three resolutions.)', 'copy': 'Natural Gas Policy Act of 1978, Pub. L. No. 95-621, §§ 122, 202, 206, 92 Stat. 3350, 3370–72, 3380 (1978)'}
STAT[('93', '518')] = {'granule': 'STATUTE-93-Pg503', 'pdf_pages': [16, 18], 'shown_pages': [518, 520], 'pdf_page': 16, 'act': 'Export Administration Act of 1979', 'law': 'Pub. L. 96-72', 'first_page': 503, 'section': '7', 'subject': 'Section 7: concurrent resolution approving crude oil exports; concurrent resolution disapproving curbs on farm exports', 'where': 'Section 7 (short supply controls). Subsection (d), “DOMESTICALLY PRODUCED CRUDE OIL,” on page 518, bars export of crude oil carried through the Trans-Alaska pipeline unless “the President reports such findings to the Congress and the Congress, within 60 days thereafter, agrees to a concurrent resolution approving such exports on the basis of the findings.” Subsection (g)(3), in the upper half of page 520, provides that if export authority “is exercised to prohibit or curtail the export of any agricultural commodity,” the President reports it, and “If the Congress, within 30 days after the date of its receipt of such report, adopts a concurrent resolution disapproving such prohibition or curtailment, then such prohibition or curtailment shall cease to be effective.”', 'copy': 'Export Administration Act of 1979, Pub. L. No. 96-72, § 7, 93 Stat. 503, 518, 520 (1979)', 'misprint': 'Riddick’s speaks of “the President’s proposal for domestic production of crude oil”; section 7(d) is about exports of domestically produced crude oil (oil shipped through the Trans-Alaska pipeline), which need a concurrent resolution approving them. It also credits the farm-export curbs to the Commerce Secretary, while section 7(g)(3) speaks of export authority conferred on the President (and has the President report to Congress).'}
STAT[('76', '899')] = {'granule': 'STATUTE-76-Pg872', 'pdf_pages': [28], 'shown_pages': [899], 'pdf_page': 28, 'act': 'Trade Expansion Act of 1962', 'law': 'Pub. L. 87-794', 'first_page': 872, 'section': '351', 'subject': 'Section 351: tariff relief found by the Tariff Commission imposed by concurrent resolution if the President declines', 'where': 'Section 351(a)(2), in the upper half of page 899, provides that if the President does not proclaim the increase found by the Tariff Commission, “such increase or imposition shall take effect … upon the adoption by both Houses of the Congress … by the yeas and nays by the affirmative vote of a majority of the authorized membership of each House, of a concurrent resolution stating in effect that the Senate and House of Representatives approve the increase in, or imposition of, any duty or other import restriction on the article found and reported by the Tariff Commission.”', 'copy': 'Trade Expansion Act of 1962, Pub. L. No. 87-794, § 351, 76 Stat. 872, 899 (1962)'}
STAT[('90', '2750')] = {'granule': 'STATUTE-90-Pg2743', 'pdf_pages': [8, 9, 10], 'shown_pages': [2750, 2751, 2752], 'pdf_page': 8, 'act': 'Federal Land Policy and Management Act of 1976', 'law': 'Pub. L. 94-579', 'first_page': 2743, 'section': '203, 204', 'subject': 'Sections 203(c) and 204(c): large land sales and withdrawals subject to disapproval by concurrent resolution', 'where': 'Section 203(c), in the middle of page 2750, provides that where “a tract of the public lands in excess of two thousand five hundred acres has been designated for sale,” the sale may go ahead only after ninety days “and then only if the Congress has not adopted a concurrent resolution stating that such House does not approve of such designation.” Section 204(c)(1), at the top of page 2752, provides that a withdrawal “aggregating five thousand acres or more” shall terminate “if the Congress has adopted a concurrent resolution stating that such House does not approve the withdrawal.”', 'copy': 'Federal Land Policy and Management Act of 1976, Pub. L. No. 94-579, §§ 203(c), 204(c), 90 Stat. 2743, 2750–52 (1976)'}
STAT[('72', '433')] = {'granule': 'STATUTE-72-Pg426-2', 'pdf_pages': [8], 'shown_pages': [433], 'pdf_page': 8, 'act': 'National Aeronautics and Space Act of 1958', 'law': 'Pub. L. 85-568', 'first_page': 426, 'section': '302', 'subject': "Section 302: President's transfer of related functions to NASA, subject to disapproval by concurrent resolution", 'where': 'Section 302 (“Transfer of Related Functions”), in the middle of page 433, lets the President transfer to the Administration “any functions … of any other department or agency of the United States”; under subsection (c), after December 31, 1958, no transfer may be made until sixty days of session have “expired without the adoption by the Congress of a concurrent resolution stating that the Congress does not favor such transfer.”', 'copy': 'National Aeronautics and Space Act of 1958, Pub. L. No. 85-568, § 302, 72 Stat. 426, 433 (1958)'}
STAT[('91', '45')] = {'granule': 'STATUTE-91-Pg39', 'pdf_pages': [7, 8], 'shown_pages': [45, 46], 'pdf_page': 7, 'act': 'Emergency Unemployment Compensation Extension Act of 1977', 'law': 'Pub. L. 95-19', 'first_page': 39, 'section': '401', 'subject': "Section 401: separate vote in each House to approve or disapprove the President's salary recommendations", 'where': 'Section 401, in title IV (“Federal Salary Act Amendments of 1977”) at the bottom of page 45, rewrites section 225(i) of Public Law 90-206 so that “each House shall conduct a separate vote on each of the recommendations of the President … and shall thereby approve or disapprove the recommendations”; the recommendations take effect only “If both Houses approve by majority vote.” The section ends at the top of page 46.', 'copy': 'Emergency Unemployment Compensation Extension Act of 1977, Pub. L. No. 95-19, § 401, 91 Stat. 39, 45–46 (1977)', 'misprint': "Riddick's says the salary recommendations may be disapproved by a resolution of either Chamber, but section 401 of this law instead requires a recorded vote in each House and lets the recommendations take effect only if both Houses approve them; it names no resolution. Either House can still block them by voting no, but the one-House disapproval resolution Riddick's describes was the earlier rule in section 225(i) of Pub. L. 90-206, which this law replaced."}
STAT[('99', '1322')] = {'granule': 'STATUTE-99-Pg1185', 'pdf_pages': [138, 139], 'shown_pages': [1322, 1323], 'pdf_page': 138, 'act': 'Joint Resolution of December 19, 1985 (further continuing appropriations for fiscal year 1986)', 'law': 'Pub. L. 99-190', 'first_page': 1185, 'section': '135', 'subject': 'Section 135: salary recommendations take effect unless disapproved by joint resolution', 'where': "Section 135, in the lower half of page 1322, amends the Federal Salary Act of 1967; subsection (e) replaces section 225(i) so that the President's recommendations “shall be effective … unless any such recommendation is disapproved by a joint resolution agreed to by the Congress not later than the last day of the 30-day period.” The section ends near the top of page 1323.", 'copy': 'Joint Resolution of Dec. 19, 1985, Pub. L. No. 99-190, § 135(e), 99 Stat. 1185, 1322–23 (1985)', 'misprint': 'The joint resolution did replace the congressional vote on salary recommendations, but what it replaced was the 1977 rule requiring both Houses to approve the recommendations, not a one-House veto. It also amends section 225(i) of the Federal Salary Act of 1967, the provision Pub. L. 95-19 had rewritten, rather than amending Pub. L. 95-19 itself.'}
STAT[('88', '566')] = {'granule': 'STATUTE-88-Pg484', 'pdf_pages': [83, 84], 'shown_pages': [566, 567], 'pdf_page': 83, 'act': 'Education Amendments of 1974', 'law': 'Pub. L. 93-380', 'first_page': 484, 'section': '509', 'subject': 'Section 509: education regulations subject to disapproval by concurrent resolution (new section 431(d) of the General Education Provisions Act)', 'where': 'Section 509, at the bottom of page 566, amends section 431 of the General Education Provisions Act. The new subsection 431(d)(1), in the upper part of page 567, provides that a standard, rule, regulation, or requirement “shall become effective not less than forty-five days after such transmission unless the Congress shall, by concurrent resolution, find that the standard, rule, regulation, or requirement is inconsistent with the Act from which it derives its authority, and disapprove” it.', 'copy': 'Education Amendments of 1974, Pub. L. No. 93-380, § 509(a)(2), 88 Stat. 484, 566–67 (1974)', 'misprint': "Riddick's says “Department of Education regulations,” but there was no Department of Education in 1974 (it was created in 1979); the provision covers rules and regulations for education programs, issued at the time mainly by the Commissioner of Education. The law also allows disapproval only if Congress finds a regulation inconsistent with the Act that authorizes it."}
STAT[('92', '1752')] = {'granule': 'STATUTE-92-Pg1705', 'pdf_pages': [48], 'shown_pages': [1752], 'pdf_page': 48, 'act': 'Airline Deregulation Act of 1978', 'law': 'Pub. L. 95-504', 'first_page': 1705, 'section': '43', 'subject': 'Section 43: employee protection program rules subject to disapproval by either House', 'where': 'Section 43 (“Employee Protection Program”) begins on page 1750; its subsection (f)(3), in the lower half of page 1752, provides that rules and regulations under the section “shall become effective 60 legislative days after the date of such submission, unless during that 60-day period either House adopts a resolution stating that that House disapproves such rules or regulations.”', 'copy': 'Airline Deregulation Act of 1978, Pub. L. No. 95-504, § 43(f)(3), 92 Stat. 1705, 1752 (1978)'}
STAT[('88', '334')] = {'granule': 'STATUTE-88-Pg297', 'pdf_pages': [38, 39], 'shown_pages': [334, 335], 'pdf_page': 38, 'act': 'Impoundment Control Act of 1974 (title X of the Congressional Budget and Impoundment Control Act of 1974)', 'law': 'Pub. L. 93-344', 'first_page': 297, 'section': '1013', 'subject': 'Section 1013: proposed deferrals of budget authority, disapproved by an impoundment resolution of either House', 'where': 'Section 1013 (“Disapproval of Proposed Deferrals of Budget Authority”) begins in the middle of page 334: the President must send a special message on any proposed deferral, and “A deferral may not be proposed for any period of time extending beyond the end of the fiscal year.” Subsection (b), at the top of page 335, provides that the deferred amount “shall be made available for obligation if either House of Congress passes an impoundment resolution disapproving such proposed deferral.”', 'copy': 'Impoundment Control Act of 1974, Pub. L. No. 93-344, tit. X, § 1013, 88 Stat. 297, 334–35 (1974)'}


# Statutes at Large pages for the laws Congressional Budget's footnotes cite by section (found by a helper, each section
# heading and printed page number read on the scan). Pub. L. 101-508's pages are numbered "104 Stat. 1388-n".
_G104 = "STATUTE-104-Pg1388"
def _s104(sec, pdfs, subject, where):
    lab = [f"1388-{p - 1}" for p in pdfs]
    STAT[("104", "1388." + str(pdfs[0] - 1))] = dict(granule=_G104, pdf_pages=pdfs, pdf_page=pdfs[0], shown_pages=lab, shown_page=lab[0],
        label_page=lab[0], act="Omnibus Budget Reconciliation Act of 1990 (title XIII: the Budget Enforcement Act of 1990)", law="Pub. L. 101-508",
        first_page="1388", section=sec, subject=subject, where=where,
        copy=f"Budget Enforcement Act of 1990, Pub. L. No. 101-508, tit. XIII, § {sec}, 104 Stat. 1388-573, {lab[0]}" + (f" to {lab[-1]}" if len(lab) > 1 else "") + " (1990)")
_s104("13001", [574, 575], "Title XIII, the Budget Enforcement Act of 1990: its short title and table of contents",
      "Title XIII, “BUDGET ENFORCEMENT,” starts near the foot of page 1388-573 with section 13001, its short title (“Budget Enforcement Act of 1990”); its table of contents follows on page 1388-574.")
_s104("13111", [603, 604, 605, 606, 607, 608], "Section 13111: temporary amendments to the Congressional Budget Act (a new title VI, “Budget Agreement Enforcement Provisions”)",
      "Section 13111 starts on page 1388-602 and runs to page 1388-607: it adds to the Budget Act the new title VI, sections 601 to 607, among them section 602 (committee allocations and enforcement) and section 605 (application of section 311; point of order).")
_s104("13112(a)(10)", [609], "Section 13112(a)(10): the amendment of section 311(a) of the Budget Act",
      "Paragraph (10) of section 13112(a), headed “SECTION 311(a).,” is on this page: it amends section 311(a) of the Budget Act.")
_s104("13205(b)(1)", [617], "Section 13205(b): the exceptions in section 303(b) of the Budget Act",
      "Subsection (b) of section 13205, headed “EXCEPTIONS.,” is on this page: paragraph (1) amends section 303(b) of the Budget Act.")
_s104("13207(a)(1)(C)", [618], "Section 13207(a): standardization of language in section 303(a) of the Budget Act",
      "Section 13207, “STANDARDIZATION OF LANGUAGE REGARDING POINTS OF ORDER,” starts on this page; its subsection (a)(1) amends section 303(a) of the Budget Act.")
_s104("13207(b)(1)", [619], "Section 13207(b)(1): the new section 312 of the Budget Act (effect of points of order)",
      "Subsection (b), “POINTS OF ORDER IN THE SENATE.,” is on this page: paragraph (1) adds to the Budget Act section 312, whose subsection (a) makes a sustained point of order against House language the Senate's disagreement to it, and subsection (b) sends a bill against which a point of order is sustained back to committee.")
_s104("13209(2)", [621], "Sections 13209 and 13210: section 305(c)(2) (messages between the Houses) and section 310(f) of the Budget Act",
      "Section 13209, “CODIFICATION OF PRECEDENT WITH REGARD TO ...,” is on this page: its paragraph (2) amends section 305(c)(2) of the Budget Act by inserting “(or a message between Houses)”; section 13210, on the same page, amends section 310(f), its paragraph (2) striking the June 15 reconciliation deadline.")
STAT[("104", "1388.620")]["section"] = "13209(2), 13210(2)"
_s104("13214", [622, 623, 624], "Section 13214: the Byrd rule on extraneous matter in reconciliation legislation, made section 313 of the Budget Act",
      "Section 13214, “THE BYRD RULE ON EXTRANEOUS MATTER IN RECONCILIATION LEGISLATION,” starts on page 1388-621 and runs to page 1388-623: it amends section 20001 of the 1985 reconciliation Act and moves it into the Budget Act as section 313.")
_G88 = "STATUTE-88-Pg297"
STAT[("88", "309")] = dict(granule=_G88, pdf_pages=[13, 14], pdf_page=13, shown_pages=[309, 310], act="Congressional Budget and Impoundment Control Act of 1974",
    law="Pub. L. 93-344", first_page=297, section="303", subject="Section 303 as enacted: the first concurrent resolution on the budget must be adopted before legislation providing new budget authority is considered",
    where="Section 303, “FIRST CONCURRENT RESOLUTION ON THE BUDGET MUST BE ADOPTED BEFORE LEGISLATIONS PROVIDING NEW BUDGET AUTHORITY, NEW SPENDING AUTHORITY, OR CHANGES IN REVENUES OR PUBLIC DEBT LIMIT IS CONSIDERED,” starts on page 309 and ends on page 310: the Act as passed in 1974, which did not name conference reports.")
STAT[("88", "316")] = dict(granule=_G88, pdf_pages=[20], pdf_page=20, shown_pages=[316], act="Congressional Budget and Impoundment Control Act of 1974",
    law="Pub. L. 93-344", first_page=297, section="310(d), (f)", subject="Section 310(d) and (f) as enacted: completion of the reconciliation process; Congress may not adjourn until action is completed",
    where="Subsection (d), “COMPLETION OF RECONCILIATION PROCESS,” and subsection (f), “CONGRESS MAY NOT ADJOURN UNTIL ACTION IS COMPLETED,” of section 310 as passed in 1974 are on this page.")
STAT[("88", "335")] = dict(granule=_G88, pdf_pages=[39], pdf_page=39, shown_pages=[335], act="Congressional Budget and Impoundment Control Act of 1974",
    law="Pub. L. 93-344", first_page=297, section="1013(b)", subject="Section 1013(b) as enacted: deferred budget authority to be made available if either House disapproves the deferral",
    where="Subsection (b) of section 1013, “REQUIREMENT TO MAKE AVAILABLE FOR OBLIGATION,” is on this page: as passed in 1974, deferred budget authority had to be made available when either House passed an impoundment resolution disapproving the deferral.")
_G99 = "STATUTE-99-Pg1037"
STAT[("99", "1038")] = dict(granule=_G99, pdf_pages=[2], pdf_page=2, shown_pages=[1038], act="Balanced Budget and Emergency Deficit Control Act of 1985",
    law="Pub. L. 99-177", first_page=1037, section="", subject="Title II of Public Law 99-177, the Balanced Budget and Emergency Deficit Control Act of 1985 (Gramm-Rudman-Hollings): its first page",
    where="Public Law 99-177 (December 12, 1985) is a joint resolution raising the public debt limit (page 1037); its title II, “DEFICIT REDUCTION PROCEDURES,” the Balanced Budget and Emergency Deficit Control Act of 1985, starts on this page.",
    copy="Balanced Budget and Emergency Deficit Control Act of 1985, Pub. L. No. 99-177, tit. II, 99 Stat. 1037, 1038")
STAT[("99", "1040")] = dict(granule=_G99, pdf_pages=[4], pdf_page=4, shown_pages=[1040], act="Balanced Budget and Emergency Deficit Control Act of 1985",
    law="Pub. L. 99-177", first_page=1037, section="201(b)", subject="Section 201(b): the new title III of the Budget Act, with the new section 300 timetable",
    where="Subsection (b) of section 201, “CONGRESSIONAL BUDGET PROCESS.,” starts on this page: it replaces the whole of title III of the Budget Act, beginning with the new section 300, the timetable.")
STAT[("99", "1055")] = dict(granule=_G99, pdf_pages=[19], pdf_page=19, shown_pages=[1055], act="Balanced Budget and Emergency Deficit Control Act of 1985",
    law="Pub. L. 99-177", first_page=1037, section="201(b) (new section 310(f))", subject="Section 201(b): the new section 310(f) of the Budget Act (completion of the reconciliation process)",
    where="Within section 201(b)'s new title III, subsection (f) of the new section 310, “COMPLETION OF RECONCILIATION PROCESS,” is on this page.")
STAT[("99", "1079")] = dict(granule=_G99, pdf_pages=[43], pdf_page=43, shown_pages=[1079], act="Balanced Budget and Emergency Deficit Control Act of 1985",
    law="Pub. L. 99-177", first_page=1037, section="254(a)", subject="Section 254(a): special procedures for the joint resolution after a report of a recession",
    where="This page holds section 254(a)(2) to (4), “CONGRESSIONAL ACTION,” the procedure for considering the joint resolution suspending the Act's deficit procedures; paragraph (4) is the procedure in the Senate.")
STAT[("99", "1100")] = dict(granule=_G99, pdf_pages=[64], pdf_page=64, shown_pages=[1100], act="Balanced Budget and Emergency Deficit Control Act of 1985",
    law="Pub. L. 99-177", first_page=1037, section="274(f)", subject="Section 274(f): alternative procedures for the joint reports of the Directors",
    where="Subsection (f) of section 274, “ALTERNATIVE PROCEDURES FOR THE JOINT REPORTS OF THE DIRECTORS,” is on this page: its paragraph (4) applies the procedure of section 254(a)(4) to the joint resolution of the Temporary Joint Committee on Deficit Reduction, with debate limited to two hours.")
_G101 = "STATUTE-101-Pg754"
STAT[("101", "784")] = dict(granule=_G101, pdf_pages=[31], pdf_page=31, shown_pages=[784], act="Balanced Budget and Emergency Deficit Control Reaffirmation Act of 1987",
    law="Pub. L. 100-119", first_page=754, section="205", subject="Section 205: extraneous provisions in the Senate (the Byrd rule extended)",
    where="Section 205, “EXTRANEOUS PROVISIONS IN THE SENATE,” is on this page.")
STAT[("101", "785")] = dict(granule=_G101, pdf_pages=[32, 33], pdf_page=32, shown_pages=[785, 786], act="Balanced Budget and Emergency Deficit Control Reaffirmation Act of 1987",
    law="Pub. L. 100-119", first_page=754, section="206", subject="Section 206: codification of law regarding deferral authority (section 1013 of the Impoundment Control Act rewritten)",
    where="Section 206, “CODIFICATION OF LAW REGARDING DEFERRAL AUTHORITY,” starts on page 785 and runs on to page 786: it rewrites the whole of section 1013 of the Impoundment Control Act, whose new subsection (b) no longer provides for disapproval of a deferral by one House.")
STAT[("100", "390")] = dict(granule="STATUTE-100-Pg82", pdf_pages=[309, 310], pdf_page=309, shown_pages=[390, 391], act="Consolidated Omnibus Budget Reconciliation Act of 1985",
    law="Pub. L. 99-272", first_page=82, section="20001", subject="Section 20001: the Byrd rule, extraneous matter in reconciliation bills in the Senate",
    where="Title XX, “MISCELLANEOUS PROVISIONS,” starts on page 390 with section 20001, the original Byrd rule; its subsection (d)(1) lists what counts as extraneous. It runs on to page 391.")
STAT[("100", "1949")] = dict(granule="STATUTE-100-Pg1874", pdf_pages=[76, 77], pdf_page=76, shown_pages=[1949, 1950], act="Omnibus Budget Reconciliation Act of 1986",
    law="Pub. L. 99-509", first_page=1874, section="7006", subject="Section 7006: amendment of the Byrd rule (section 20001 of the 1985 reconciliation Act)",
    where="Section 7006, “MISCELLANEOUS.,” starts on page 1949 and runs to page 1950: it amends section 20001 of the Consolidated Omnibus Budget Reconciliation Act of 1985, the Byrd rule.")

# Named in the text of the quoted Budget Act (section 201(g), p. 510, and section 202(e)(2), p. 511).
STAT[("28", "546")] = dict(granule="STATUTE-25-Pg505", pdf_page=42, shown_pages=[546], label_vol="25", act="Sundry Civil Appropriation Act of 1888",
    law="ch. 1069, Oct. 2, 1888", first_page=505, section="",
    subject="The paragraph headed “UNDER LEGISLATIVE”: the contingent fund of the Senate",
    where="Page 546 of volume 25 holds the paragraph headed “UNDER LEGISLATIVE,” with the Senate's items, and on it the provision for the contingent fund of the Senate (“Hereafter no payment shall be made from the contingent fund of the Senate unless sanctioned by the Committee to Audit and Control ...”), the source of 2 U.S.C. 68.",
    misprint="Riddick's prints the Act's reference as “28 Stat. 546.” Page 546 of volume 28 is in the Tariff Act of 1894. The act of 1888 with the paragraph “UNDER LEGISLATIVE” on the Senate's contingent fund is in volume 25, page 546, as the U.S. Code's own note to 2 U.S.C. 68 gives it; that page is shown here.",
    copy="Act of Oct. 2, 1888, ch. 1069, 25 Stat. 505, 546")
STAT[("55", "726")] = dict(granule="STATUTE-55-Pg687", pdf_page=40, shown_pages=[726], act="Revenue Act of 1941", law="Pub. L. 77-250",
    first_page=687, section="601", subject="Section 601: the Joint Committee on Reduction of Nonessential Federal Expenditures",
    where="Section 601, “NONESSENTIAL FEDERAL EXPENDITURES,” is on this page: it set up the joint committee whose duties the Budget Act transferred to the Congressional Budget Office and whose section the Act repealed.",
    copy="Revenue Act of 1941, ch. 412, § 601, 55 Stat. 687, 726")
USC[("2", "68")] = dict(granule="USCODE-1994-title2-chap3-sec68", heading="Payments from Senate contingent fund", code_page=116,
    where="Section 68 is on this page, under the heading “§ 68. Payments from Senate contingent fund.”",
    note="This is the section as printed in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")

# ---- Congressional Budget (2026-12-16) ----
# The chapter quotes the Budget Act and the Balanced Budget and Emergency Deficit Control Act of 1985 (Gramm-Rudman-
# Hollings) at length and cites their sections throughout. Each section is shown as printed in the 1994 U.S. Code,
# title 2 (chapters 17, 17A, 17B and 20); keys "grhNNN" are sections of the 1985 Act. The Code's heading of each
# section was read on its page (pdftotext) and matched to the Act's section number by the source credit.
_BUD_CBA = {
    "201": ("601", "chap17-sec601", "Establishment (of the Congressional Budget Office)"),
    "202": ("602", "chap17-sec602", "Duties and functions"),
    "203": ("603", "chap17-sec603", "Public access to budget data"),
    "300": ("631", "chap17A-subchapI-sec631", "Timetable"),
    "302": ("633", "chap17A-subchapI-sec633", "Committee allocations"),
    "303": ("634", "chap17A-subchapI-sec634", "Concurrent resolution on the budget must be adopted before legislation providing new budget authority, new spending authority, new credit authority, or changes in revenues or the public debt limit is considered"),
    "304": ("635", "chap17A-subchapI-sec635", "Permissible revisions of concurrent resolutions on the budget"),
    "306": ("637", "chap17A-subchapI-sec637", "Legislation dealing with Congressional budget must be handled by Budget Committees"),
    "307": ("638", "chap17A-subchapI-sec638", "House committee action on all appropriation bills to be completed by June 10"),
    "308": ("639", "chap17A-subchapI-sec639", "Reports, summaries, and projections of Congressional budget actions"),
    "309": ("640", "chap17A-subchapI-sec640", "House approval of regular appropriation bills"),
    "311": ("642", "chap17A-subchapI-sec642", "New budget authority, new spending authority, and revenue legislation to be within appropriate levels"),
    "312": ("643", "chap17A-subchapI-sec643", "Effects of points of order"),
    "313": ("644", "chap17A-subchapI-sec644", "Extraneous matter in reconciliation legislation"),
    "402": ("652", "chap17A-subchapII-sec652", "Legislation providing new credit authority"),
    "403": ("653", "chap17A-subchapII-sec653", "Analysis by Congressional Budget Office"),
    "406": ("655", "chap17A-subchapII-sec655", "Off-budget agencies, programs, and activities"),
    "703": ("623", "chap17A-sec623", "Continuing study of additional budget reform proposals"),
    "501": ("661", "chap17A-subchapIII-sec661", "Purposes (credit reform)"),
    "502": ("661a", "chap17A-subchapIII-sec661a", "Definitions (credit reform)"),
    "503": ("661b", "chap17A-subchapIII-sec661b", "OMB and CBO analysis, coordination, and review"),
    "504": ("661c", "chap17A-subchapIII-sec661c", "Budgetary treatment"),
    "505": ("661d", "chap17A-subchapIII-sec661d", "Authorizations"),
    "506": ("661e", "chap17A-subchapIII-sec661e", "Treatment of deposit insurance and agencies and other insurance programs"),
    "507": ("661f", "chap17A-subchapIII-sec661f", "Effect on other laws"),
    "601": ("665", "chap17A-subchapIV-sec665", "Definitions and point of order"),
    "602": ("665a", "chap17A-subchapIV-sec665a", "Committee allocations and enforcement"),
    "603": ("665b", "chap17A-subchapIV-sec665b", "Consideration of legislation before adoption of budget resolution for that fiscal year"),
    "604": ("665c", "chap17A-subchapIV-sec665c", "Reconciliation directives regarding pay-as-you-go requirements"),
    "605": ("665d", "chap17A-subchapIV-sec665d", "Application of section 642 of this title; point of order"),
    "606": ("665e", "chap17A-subchapIV-sec665e", "5-year budget resolutions; budget resolutions must conform to Balanced Budget and Emergency Deficit Control Act of 1985"),
    "1001": ("681", "chap17B-sec681", "Disclaimer"),
    "1011": ("682", "chap17B-sec682", "Definitions (impoundment control)"),
    "1012": ("683", "chap17B-sec683", "Rescission of budget authority"),
    "1013": ("684", "chap17B-sec684", "Proposed deferrals of budget authority"),
    "1014": ("685", "chap17B-sec685", "Transmission of messages; publication"),
    "1015": ("686", "chap17B-sec686", "Reports by Comptroller General"),
    "1016": ("687", "chap17B-sec687", "Suits by Comptroller General"),
    "1017": ("688", "chap17B-sec688", "Procedure in House of Representatives and Senate"),
    "grh250": ("900", "chap20-subchapI-sec900", "Statement of budget enforcement through sequestration; definitions"),
    "grh251": ("901", "chap20-subchapI-sec901", "Enforcing discretionary spending limits"),
    "grh252": ("902", "chap20-subchapI-sec902", "Enforcing pay-as-you-go"),
    "grh253": ("903", "chap20-subchapI-sec903", "Enforcing deficit targets"),
    "grh254": ("904", "chap20-subchapI-sec904", "Reports and orders"),
    "grh255": ("905", "chap20-subchapI-sec905", "Exempt programs and activities"),
    "grh256": ("906", "chap20-subchapI-sec906", "Exceptions, limitations, and special rules"),
    "grh257": ("907", "chap20-subchapI-sec907", "The baseline"),
    "grh258": ("907a", "chap20-subchapI-sec907a", "Suspension in event of war or low growth"),
    "grh258A": ("907b", "chap20-subchapI-sec907b", "Modification of Presidential order"),
    "grh258B": ("907c", "chap20-subchapI-sec907c", "Flexibility among defense programs, projects, and activities"),
    "grh258C": ("907d", "chap20-subchapI-sec907d", "Special reconciliation process"),
    "grh274": ("922", "chap20-subchapII-sec922", "Judicial review"),
}
for _k, (_u, _g, _s) in _BUD_CBA.items():
    CBA[_k] = (_u, _g, _s, f"The section starts under the heading “§ {_u}. {_s.split(' (')[0]}” and runs on; the notes after it give its history and the amendments made to it.")



# ---- Congressional Record (2026-12-16) ----
# 44 U.S.C. 901, 903, 904, 905, quoted at the head of the chapter (pp. 643-644). Footnote 55's "Title 44, sec. 181,
# of U.S. Code" is the pre-1968 number of 901 (the section's own note: "Based on 44 U.S. Code, 1964 ed., § 181"): usc-44-901_m.
USC[("44", "901")] = dict(granules=[("USCODE-1994-title44-chap9-sec901", [1])], granule="USCODE-1994-title44-chap9-sec901",
    heading="Congressional Record: arrangement, style, contents, and indexes", code_page=25, copy="44 U.S.C. § 901 (1994)", save="44-USC-901-1994.pdf",
    where="Section 901 is near the foot of the right-hand column, under the heading “§ 901. Congressional Record: arrangement, style, contents, and indexes” (“The Joint Committee on Printing shall control the arrangement and style of the Congressional Record …”). Its note below says it is “Based on 44 U.S. Code, 1964 ed., § 181.”",
    note="Riddick's quotes this section as it stood in 1992. This is the section in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("44", "903")] = dict(granule="USCODE-1994-title44-chap9-sec903", heading="Congressional Record: daily and permanent forms", code_page=26,
    copy="44 U.S.C. § 903 (1994)", save="44-USC-903-1994.pdf",
    where="Section 903 is at the foot of the left-hand column, under the heading “§ 903. Congressional Record: daily and permanent forms” (“The public proceedings of each House of Congress as reported by the Official Reporters …”). The page also holds sections 902, 904 and 905.",
    note="Riddick's quotes this section as it stood in 1992. This is the section in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("44", "904")] = dict(granule="USCODE-1994-title44-chap9-sec904", heading="Congressional Record: maps; diagrams; illustrations", code_page=26,
    copy="44 U.S.C. § 904 (1994)", save="44-USC-904-1994.pdf",
    where="Section 904 is in the right-hand column, under the heading “§ 904. Congressional Record: maps; diagrams; illustrations” (“Maps, diagrams, or illustrations may not be inserted in the Record without the approval of the Joint Committee on Printing.”).",
    note="Riddick's quotes this section as it stood in 1992. This is the section in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("44", "905")] = dict(granule="USCODE-1994-title44-chap9-sec905", heading="Congressional Record: additional insertions", code_page=26,
    copy="44 U.S.C. § 905 (1994)", save="44-USC-905-1994.pdf",
    where="Section 905 is in the right-hand column, under the heading “§ 905. Congressional Record: additional insertions” (“The Joint Committee on Printing shall provide for printing in the daily Record the legislative program for the day …”).",
    note="Riddick's quotes this section as it stood in 1992. This is the section in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")


# Consideration, Question of, footnote 140: the Legislative Reorganization Acts of 1946 and 1970.
STAT[("60", "831")] = dict(granule="STATUTE-60-Pg812", pdf_pages=[20, 22], pdf_page=20, shown_pages=[831, 833], act="Legislative Reorganization Act of 1946",
    law="Chapter 753 (Aug. 2, 1946)", first_page=812, section="139(a)", subject="Section 139(a): no general appropriation bill considered until the committee's printed hearings and report have been available for three days",
    where="Page 831 starts Part 3, “Provisions Applicable to Both Houses,” with sections 131 to 134; section 139(a), on general appropriation bills, is on page 833, also shown.",
    misprint="Riddick's cites “60 Stat. 831, sec. 139(a).” Page 831 holds sections 131 to 134 of the Act; section 139(a), the provision Riddick's describes (no general appropriation bill to be considered until the printed committee hearings and report have been available for at least three calendar days), is on page 833. Both pages are shown.")
# Day (2026-12-17), "Day" as Defined for Consideration of Appropriations Bill: "the Legislative Reorganization Act of 1946
# (now Rule XVII, paragraph 5)" in the text: section 139(a) itself, on page 833, with no misprint note
STAT[("60", "833")] = dict(granule="STATUTE-60-Pg812", pdf_page=22, act="Legislative Reorganization Act of 1946",
    law="Chapter 753 (Aug. 2, 1946)", first_page=812, section="139(a)", subject="Section 139(a): no general appropriation bill considered until the committee's printed hearings and report have been available for three days",
    where="Section 139(a), on general appropriation bills (“No general appropriation bill shall be considered in either House unless, prior to the consideration of such bill, printed committee hearings and reports on such bill have been available for at least three calendar days for the Members of the House in which such bill is to be considered”), is on this page.")
# Legislative Reorganization Act (part 79, 2026-12-17): "Any rule of the Senate stipulated in the Legislative Reorganization
# Act of 1946 may be amended or changed by a Senate resolution": section 101, the Act's rule-making clause, on page 814.
STAT[("60", "814")] = dict(granule="STATUTE-60-Pg812", pdf_page=3, act="Legislative Reorganization Act of 1946",
    law="Chapter 753 (Aug. 2, 1946)", first_page=812, section="101", subject="Section 101: the Act's rules are enacted as an exercise of the rule-making power of each House, which may change them at any time",
    where="Section 101, under the heading “Rule-making Power of the Senate and House” at the top of Title I, is on this page: the sections of the title are enacted “(a) As an exercise of the rule-making power of the Senate and the House of Representatives, respectively, and as such they shall be considered as part of the rules of each House” and “(b) With full recognition of the constitutional right of either House to change such rules (so far as relating to the procedure in such House) at any time, in the same manner and to the same extent as in the case of any other rule of such House.”")
PL[("91", "510")] = ("84", "1148")   # Consideration, Question of, fn 140 (the 1970 Act's section 108(a))
STAT[("84", "1148")] = dict(granule="STATUTE-84-Pg1140", pdf_page=9, act="Legislative Reorganization Act of 1970",
    law="Pub. L. 91-510", first_page=1140, section="108(a)", subject="Section 108(a): reports available three calendar days before floor consideration of any measure",
    where="Section 108(a), which rewrote section 133(f) of the Legislative Reorganization Act of 1946 so that it covers any measure or matter reported by a standing committee, is on this page.")


# ---- Constitutional Amendments (part 37, 2026-12-16) ----
# The heading "Article V of the Constitution" over Riddick's quotation of Article V (p. 683).
DOCS["const-art5"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[14, 15], shown=[902, 903],
    h="Constitution of the United States, Article V", title="Article V: Procedure for amending the Constitution",
    sub="As printed in the Senate Manual, 1995 edition, pages 902–903",
    cap=["Senate Manual (1995), page 902", "Senate Manual (1995), page 903"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="Article V (Senate Manual section 765) starts near the foot of page 902, under “ARTICLE V,” after the end of Article IV, and ends at the top of page 903: “…and that no State, without its Consent, shall be deprived of its equal Suffrage in the Senate.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page numbers 902 and 903 and the article's heading confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. V", save="US-Constitution-art-V.pdf", sort="0005")


# Contempts (part 38): 2 U.S.C. 192 and 194, quoted at "Contempt Proceedings", both on code page 203, and the Statutes pages
# their source notes cite (52 Stat. 942, the joint resolution of June 22, 1938, ch. 594; 49 Stat. 2041, the Act of July 13, 1936, ch. 884)
USC[("2", "192")] = dict(granule="USCODE-1994-title2-chap6-sec192", heading="Refusal of witness to testify or produce papers", code_page=203,
    where="Section 192 starts in the first column, under the heading “§ 192. Refusal of witness to testify or produce papers”, and ends at the top of the second column with its source note “(R.S. § 102; June 22, 1938, ch. 594, 52 Stat. 942.)”.",
    note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("2", "194")] = dict(granule="USCODE-1994-title2-chap6-sec194", heading="Certification of failure to testify or produce; grand jury action", code_page=203,
    where="Section 194 starts in the second column, under the heading “§ 194. Certification of failure to testify or produce; grand jury action”, and ends with its source note “(R.S. § 104; July 13, 1936, ch. 884, 49 Stat. 2041; June 22, 1938, ch. 594, 52 Stat. 942.)”.",
    note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
STAT[("52", "942")] = dict(granule="STATUTE-52-Pg942-2", pdf_pages=[1, 2], shown_pages=[942, 943], pdf_page=1,
    act="Joint resolution of June 22, 1938, ch. 594 (H. J. Res. 699)", law="Pub. Res. 75-123", first_page=942, section="",
    subject="Revised Statutes §§ 101-104 and 859 rewritten: congressional investigations (now 2 U.S.C. 191-194)",
    where="Chapter 594 begins in the lower half of page 942: “To amend sections 101, 102, 103, 104, and 859 of the Revised Statutes of the United States relating to congressional investigations.” Section 102 (refusal of a witness to testify, now 2 U.S.C. 192) is on page 942; section 104 (certification to the United States attorney, now 2 U.S.C. 194) begins at the foot of page 942 and ends on page 943.",
    copy="Joint Resolution of June 22, 1938, ch. 594, 52 Stat. 942")
STAT[("49", "2041")] = dict(granule="STATUTE-49-Pg2041-2", pdf_page=1, act="Act of July 13, 1936, ch. 884 (H.R. 8875)", law="Pub. L. 74-849",
    first_page=2041, section="",
    subject="To clarify section 104 of the Revised Statutes (now 2 U.S.C. 194)",
    where="Chapter 884 is in the lower half of page 2041: “An Act To clarify section 104 of the Revised Statutes (U. S. C., title II, sec. 194),” which rewrites section 104 to end “…whose duty it shall be to bring the matter before the grand jury for its action.”",
    copy="Act of July 13, 1936, ch. 884, 49 Stat. 2041")

# ---- Contempts (part 38, 2026-12-16) ----
# Footnotes 4-6 cite "Cannon, VI, sec. 588": Cannon's Precedents of the House of Representatives, vol. 6 (1935), chapter 204
# "Privilege of the House", granule GPO-HPREC-CANNONS-V6-57; section 588 is on pages 828-829 = PDF pages 19-20.
_CAN6 = f"{GOV}/content/pkg/GPO-HPREC-CANNONS-V6/pdf/GPO-HPREC-CANNONS-V6-57.pdf"
_CAN6_D = dict(url=_CAN6, pdf_pages=[19, 20], shown=[828, 829],
    h="Cannon's Precedents of the House of Representatives, vol. 6, section 588", title="Members exempt from subpoena during sessions of Congress",
    sub="Cannon's Precedents, volume 6 (1935), chapter 204, “Privilege of the House,” section 588, pages 828–829",
    cap=["Cannon's Precedents, vol. 6, page 828", "Cannon's Precedents, vol. 6, page 829"],
    notes_before=[dict(w=False, t="Cannon's Precedents are the House's precedents, compiled by Clarence Cannon and published in 1935–1941; govinfo.gov has them as a later reprint, set in type again, so these pages are not a photograph of the 1935 printing.")],
    where="Section 588 starts on page 828, below the end of section 587: “588. The constitutional privilege of Members in the matter of arrest has been construed to exempt from subpoena, during sessions of Congress. A Senator being subpoenaed to appear before the grand jury of the District of Columbia, announced in the Senate that he would disregard it. A Senator declining to heed a summons to appear and testify before a Federal grand jury, the court held that if he failed to obey the subpoena voluntarily the court was without power to compel his attendance.” The case is Senator Coleman L. Blease's, December 5, 1929; on page 829 Justice Peyton Gordon concludes: “Unless the gentlemen see fit to obey the subpoenas, this court at the present time has no power to compel them to do so.”",
    checks=[dict(ok=True, t="Cut from Cannon's Precedents, volume 6, chapter 204 (“Privilege of the House”), on govinfo.gov."),
            dict(ok=True, t="Section number 588 and page numbers 828 and 829 confirmed on the pages.")],
    links=[dict(t="The whole chapter on govinfo.gov", href=f"{GOV}/app/details/GPO-HPREC-CANNONS-V6/GPO-HPREC-CANNONS-V6-57")],
    copy="6 Clarence Cannon, Cannon's Precedents of the House of Representatives § 588 (1935)", save="Cannons-Precedents-vol6-sec588.pdf", sort="1935")
DOCS["cannon-6-588"] = dict(_CAN6_D)
DOCS["cannon-6-588_m"] = dict(_CAN6_D, notes_before=_CAN6_D["notes_before"] + [dict(w=True, t="Riddick's quotes the section's heading as “…has been construed to exempt them from subpoena during sessions of Congress.” Cannon prints “…has been construed to exempt from subpoena, during sessions of Congress.”: without “them,” and with a comma before “during.” The meaning is the same.")])


# ---- Contributions for Senatorial Candidates (part 41, 2026-12-17) ----
# "See also Title I of Ethics in Government Act of 1978 (Pub. L. 95-521)." Title I ("Legislative Personnel Financial
# Disclosure Requirements", secs. 101-112) is 92 Stat. 1824-1836 = PDF pages 1-13 of granule STATUTE-92-Pg1824 (62 pages).
PL[("95", "521")] = ("92", "1824")
STAT[("92", "1824")] = dict(granule="STATUTE-92-Pg1824", pdf_pages=list(range(1, 14)), shown_pages=list(range(1824, 1837)), pdf_page=1,
    act="Ethics in Government Act of 1978", law="Pub. L. 95-521", first_page=1824, section="Title I",
    subject="Title I: Legislative Personnel Financial Disclosure Requirements (sections 101–112)",
    where="The Act (Public Law 95-521, October 26, 1978) begins at the top of page 1824 with its short title, and “TITLE I—LEGISLATIVE PERSONNEL FINANCIAL DISCLOSURE REQUIREMENTS” starts on the same page with section 101, “Coverage”: the yearly financial reports of Members, of senior legislative officers and employees, and of candidates for Congress. Title I runs to the top of page 1836, where Title II (executive personnel) begins. These are the 13 pages of Title I; the Act goes on to page 1885.",
    copy="Ethics in Government Act of 1978, Pub. L. No. 95-521, tit. I, 92 Stat. 1824, 1824–36")


# ---- Convening of a New Session (part 42, 2026-12-17) ----
# "The day prescribed by the Constitution for the beginning of a regular session": Article I, section 4, clause 2,
# as it stood in 1913 (the precedent of fn 1), from the 1995 Manual's Constitution granule, PDF page 5 = Manual p. 893.
DOCS["const-art1-s4c2"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[5], shown=[893],
    h="Constitution of the United States, Article I, Section 4, Clause 2", title="Article I, Section 4: Congress assembles once a year",
    sub="As printed in the Senate Manual, 1995 edition, page 893",
    cap=["Senate Manual (1995), page 893"],
    notes_before=[dict(w=False, t="Riddick's names no clause here. When the precedent in footnote 1 arose (December 1, 1913), the day was set by Article I, section 4, clause 2: “such Meeting shall be on the first Monday in December, unless they shall by Law appoint a different Day.” Since 1933 the Twentieth Amendment, section 2, sets noon on January 3 instead. Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual, which sets the replaced words in heavy brackets.")],
    where="In the middle of the page, Senate Manual section 761.15: “2 The Congress shall assemble at least once in every Year, and such Meeting shall [be on the first Monday in December,] unless they shall by Law appoint a different Day.” The Manual's footnote at the foot of the page says the bracketed words were changed by section 2 of the Twentieth Amendment.",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 893 and the text of section 4 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 4, cl. 2", save="US-Constitution-art-I-sec-4-cl-2.pdf", sort="0001-4")


# ---- Credentials and Oath of Office (part 43, 2026-12-17) ----
# "(2 U.S.C. 21.)" and "(2 U.S.C. 23.)" after the two laws quoted under "Oath of Office": both on page 4 of the 1994 Code's title 2
USC[("2", "21")] = dict(granule="USCODE-1994-title2-chap2-sec21", heading="Oath of Senators", code_page=4,
    where="Section 21 is at the top of the right-hand column, under the heading “§ 21. Oath of Senators”: “The oath of office shall be administered by the President of the Senate to each Senator who shall be elected, previous to his taking his seat.” (R.S. § 28.) The same words as Riddick's quotes.",
    note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("2", "23")] = dict(granule="USCODE-1994-title2-chap2-sec23", heading="Presiding officer of Senate may administer oaths", code_page=4,
    where="Section 23 is in the lower half of the right-hand column, under the heading “§ 23. Presiding officer of Senate may administer oaths”: “The presiding officer, for the time being, of the Senate of the United States, shall have power to administer all oaths and affirmations that are or may be required by the Constitution, or by law, to be taken by any Senator, officer of the Senate, witness, or other person, in respect to any matter within the jurisdiction of the Senate.” (Apr. 18, 1876, ch. 66, § 1, 19 Stat. 34.) The same words as Riddick's quotes.",
    note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
# "had not attained the age of 30 years as required by the Constitution" (p. 701): Article I, section 3, clause 3
DOCS["const-art1-s3c3"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[4], shown=[892],
    h="Constitution of the United States, Article I, Section 3, Clause 3", title="Article I, Section 3: a Senator must be thirty years old",
    sub="As printed in the Senate Manual, 1995 edition, page 892",
    cap=["Senate Manual (1995), page 892"],
    notes_before=[dict(w=False, t="Riddick's names no clause here; the age requirement for Senators is Article I, section 3, clause 3. Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="In the lower half of the page, Senate Manual section 761.9: “3 No Person shall be a Senator who shall not have attained to the Age of thirty Years, and been nine Years a Citizen of the United States, and who shall not, when elected, be an Inhabitant of that State for which he shall be chosen.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 892 and the text of section 3 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 3, cl. 3", save="US-Constitution-art-I-sec-3-cl-3.pdf", sort="0001-3")
# "the Governor was not empowered under the Constitution to appoint until his successor was elected" (p. 698):
# the Seventeenth Amendment, clause 2 (temporary appointments "until the people fill the vacancies by election")
DOCS["const-amdt17"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg907.pdf", pdf_pages=[10, 11], shown=[916, 917],
    h="Constitution of the United States, Amendment XVII", title="Seventeenth Amendment: Senators elected by the people; vacancies",
    sub="As printed in the Senate Manual, 1995 edition, pages 916–917",
    cap=["Senate Manual (1995), page 916", "Senate Manual (1995), page 917"],
    notes_before=[dict(w=False, t="Riddick's names no clause here. Since 1913 the Governor's power to appoint a Senator comes from the Seventeenth Amendment, clause 2: the legislature of a State may empower its executive “to make temporary appointments until the people fill the vacancies by election as the legislature may direct.” Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="The amendment begins in the lower half of page 916, under “AMENDMENT [XVII]” (Senate Manual section 787). Clause 2 (787.2), on vacancies, starts there and ends at the top of page 917: “… Provided, That the legislature of any State may empower the executive thereof to make temporary appointments until the people fill the vacancies by election as the legislature may direct.”",
    checks=[dict(ok=True, t="Cut from the amendments to the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 907–927)."),
            dict(ok=True, t="Page numbers 916 and 917 and the amendment's heading confirmed on the scan.")],
    links=[dict(t="The amendments to the Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg907")],
    copy="U.S. Const. amend. XVII", save="US-Constitution-amendment-XVII.pdf", sort="0017")
# "the “Lame-Duck” amendment—(Twentieth)" (p. 702): the whole Twentieth Amendment
DOCS["const-amdt20"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg907.pdf", pdf_pages=[13, 14], shown=[919, 920],
    h="Constitution of the United States, Amendment XX", title="Twentieth Amendment (the “Lame-Duck” amendment)",
    sub="As printed in the Senate Manual, 1995 edition, pages 919–920",
    cap=["Senate Manual (1995), page 919", "Senate Manual (1995), page 920"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. Section 1 ends the terms of Senators at noon on January 3; section 2 has Congress meet at noon on January 3, so a Senator elected in November no longer waits until the following December to be sworn.")],
    where="The amendment begins in the lower half of page 919, under “AMENDMENT [XX]” (Senate Manual section 790): section 1, on the terms ending at noon on January 3, and section 2, on Congress assembling at noon on January 3. Sections 3–6 run to the top of page 920, followed by the dates of ratification (completed January 23, 1933).",
    checks=[dict(ok=True, t="Cut from the amendments to the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 907–927)."),
            dict(ok=True, t="Page numbers 919 and 920 and the amendment's heading confirmed on the scan.")],
    links=[dict(t="The amendments to the Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg907")],
    copy="U.S. Const. amend. XX", save="US-Constitution-amendment-XX.pdf", sort="0020a")


# Debate (2026-12-17), footnotes 452-458: "91 Stat. 35 (Pub. L. 95-17, sec. 912(a))": the Reorganization Act of 1977's
# section 912 of title 5 (debate on a resolution disapproving a reorganization plan) runs from page 34 to page 35
PL[("95", "17")] = ("91", "35")
STAT[("91", "35")] = dict(granule="STATUTE-91-Pg29", pdf_pages=[6, 7], pdf_page=6, shown_pages=[34, 35], act="Reorganization Act of 1977",
    law="Pub. L. 95-17 (Apr. 6, 1977)", first_page=29, section="912", subject="Section 912 of title 5: procedure, debate and appeals on a resolution concerning a reorganization plan",
    where="Section 912 begins on page 34 with subsections (a) (the motion to proceed is not debatable), (b) (debate limited to ten hours; a motion further to limit debate is not debatable) and (c); subsection (d) (appeals decided without debate) is on page 35. Both pages are shown.",
    misprint="Riddick's cites “91 Stat. 35” for section 912 of the Reorganization Act of 1977. Page 35 holds only subsection (d), on appeals; subsections (a) to (c), including the limits on debate, are on page 34. Both pages are shown.")

# ---- Electoral Vote (part 53, 2026-12-17) ----
# "determined by the Constitution and law" (p. 812): the Twelfth Amendment, which has the votes opened and counted before both Houses
DOCS["const-amdt12"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg907.pdf", pdf_pages=[4, 5], shown=[910, 911],
    h="Constitution of the United States, Amendment XII", title="Twelfth Amendment: electors' votes for President and Vice President, and their count",
    sub="As printed in the Senate Manual, 1995 edition, pages 910–911",
    cap=["Senate Manual (1995), page 910", "Senate Manual (1995), page 911"],
    notes_before=[dict(w=False, t="Riddick's names no article or amendment here. The count of the electoral votes before the two Houses is set by the Twelfth Amendment (which replaced the third clause of Article II, section 1). Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="The amendment fills page 910 under “AMENDMENT [XII]” (Senate Manual section 782): the electors “shall sign and certify, and transmit sealed to the seat of the government of the United States, directed to the President of the Senate;—The President of the Senate shall, in the presence of the Senate and House of Representatives, open all the certificates and the votes shall then be counted;—”. It ends on page 911 with the choice of a Vice President.",
    checks=[dict(ok=True, t="Cut from the amendments to the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 907–927)."),
            dict(ok=True, t="Page numbers 910 and 911 and the amendment's heading confirmed on the scan.")],
    links=[dict(t="The amendments to the Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg907")],
    copy="U.S. Const. amend. XII", save="US-Constitution-amendment-XII.pdf", sort="0012")
# "title 3 of the Code, sections 15-18" (p. 812) and "title 3, section 15" (p. 813): the four sections stand on Code pages 4-5,
# which are govinfo's granule for section 15 (the granules for 16, 17 and 18 are page 5 alone)
USC[("3", "15_18")] = dict(granule="USCODE-1994-title3-chap1-sec15", heading="Counting electoral votes in Congress, and the joint session's seats, debate and procedure",
    code_page=4, sec_label="§§ 15–18", copy="3 U.S.C. §§ 15–18 (1994)", save="3-USC-15-18-1994.pdf",
    where="Section 15, “Counting electoral votes in Congress,” starts in the right-hand column of page 4 and runs on to page 5, where it says: “if the two Houses shall disagree in respect of the counting of such votes, then, and in that case, the votes of the electors whose appointment shall have been certified by the executive of the State, under the seal thereof, shall be counted.” Page 5 also holds section 16 (seats for the officers and Members of the two Houses), section 17 (“Same; limit of debate in each House”: two hours, five minutes for each Member, once) and section 18 (parliamentary procedure at the joint meeting).",
    note="Riddick's cites these sections as they stood in 1992. This is their text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
# "the Electoral Act of 1887" (p. 813): the Act of Feb. 3, 1887, ch. 90, 24 Stat. 373-375
STAT[("24", "373")] = dict(granule="STATUTE-24-Pg373", pdf_pages=[1, 2, 3], shown_pages=[373, 374, 375], pdf_page=1,
    act="Act of February 3, 1887, ch. 90 (the Electoral Count Act)", law="49th Cong., 2d sess., ch. 90", first_page=373, section="",
    subject="The meeting of the electors and the count of the electoral votes in Congress",
    where="Chapter 90 begins at the top of page 373. Section 4, in the lower half of page 373, has Congress meet in the Hall of the House on the second Wednesday in February, with the President of the Senate presiding, and two tellers “previously appointed on the part of the Senate and two on the part of the House of Representatives.” The Act ends on page 375 (“Approved, February 3, 1887”).",
    copy="Act of Feb. 3, 1887, ch. 90, 24 Stat. 373")

# Employment—Outside Employment (pp. 814-815): "section 501 of the Ethics in Government Act of 1978 (5 U.S.C. App. 7 501)"
# and "Section 503(c) of such Act defines 'honorarium'" (the definition Riddick's quotes is section 505(3)): the 1994 Code's
# Appendix to title 5, granules USCODE-1994-title5-app-ethicsing-sec501 (Code p. 52) and -sec505 (pp. 54-55; p. 54 kept)
_ETH5 = f"{GOV}/content/pkg/USCODE-1994-title5/pdf/USCODE-1994-title5-app-ethicsing-sec"
DOCS["usc5app-501"] = dict(url=_ETH5 + "501.pdf", pdf_pages=[1], shown=[52],
    h="Ethics in Government Act of 1978, § 501 (5 U.S.C. App.)", title="Outside earned income limitation",
    sub="Outside earned income limitation · U.S. Code, 1994 edition, title 5, Appendix, page 52",
    cap=["U.S. Code, title 5, Appendix, page 52"],
    notes_before=[dict(w=False, t="Riddick's quotes section 501 as Rule XXXVI made it a rule of the Senate in 1991. The Act as it stood then is not on govinfo.gov as one text, so this is the section as printed in the Appendix to title 5 of the 1994 edition of the U.S. Code, the closest edition there. (The rule's “5 U.S.C. App. 7 501” is printed so in Riddick's, in the 1995 Senate Manual and in S. Res. 192 in the Record.) In 1992, after Riddick's text was set, Pub. L. 102–378 changed subsection (a): where Riddick's reads “whose rate of basic pay is equal to or greater than the annual rate of basic pay in effect for grade GS–16 of the General Schedule,” the 1994 Code reads “who occupies a position classified above GS–15 of the General Schedule or, in the case of positions not under the General Schedule, for which the rate of basic pay is equal to or greater than 120 percent of the minimum rate of basic pay payable for GS–15,” and paragraph (2) reads “who during a calendar year becomes.” The Amendments note on the page says so. Riddick's “the number of of days” has “of” twice; the Code has it once.")],
    where="The page opens with the end of section 408. Section 501, “Outside earned income limitation,” stands under the heading of title V, “Government-wide limitations on outside earned income and employment,” in the left-hand column: subsection (a), the 15 percent limit; (b), “Honoraria prohibition”; and (c), “Treatment of charitable contributions,” with its $2,000 limit, at the top of the right-hand column. The notes in the right-hand column give the section's history.",
    checks=[dict(ok=True, t="Cut from the 1994 U.S. Code on govinfo.gov: title 5, Appendix, Ethics in Government Act of 1978, § 501."),
            dict(ok=True, t="Page number 52 and the section's heading confirmed on the page.")],
    links=[dict(t="This section on govinfo.gov", href=f"{GOV}/app/details/USCODE-1994-title5/USCODE-1994-title5-app-ethicsing-sec501")],
    copy="Ethics in Government Act of 1978 § 501, 5 U.S.C. App. § 501 (1994)", save="Ethics-Act-sec-501-5USC-App-1994.pdf", sort="5app501")
DOCS["usc5app-505"] = dict(url=_ETH5 + "505.pdf", pdf_pages=[1], shown=[54],
    h="Ethics in Government Act of 1978, § 505 (5 U.S.C. App.)", title="Definitions (“honorarium”)",
    sub="Definitions · U.S. Code, 1994 edition, title 5, Appendix, page 54",
    cap=["U.S. Code, title 5, Appendix, page 54"],
    notes_before=[dict(w=False, t="The Act as it stood in 1992 is not on govinfo.gov as one text, so this is the section as printed in the Appendix to title 5 of the 1994 edition of the U.S. Code, the closest edition there. Its paragraph (3) reads as Riddick's quotes it but for two words: “any thing of value” where Riddick's has “anything of value,” and “the amount of any such expenses” where Riddick's has “the amount of such expenses.”")],
    where="Section 505, “Definitions,” starts at the foot of the left-hand column, under section 504. Paragraph (3), “The term ‘honorarium’ means a payment of money or any thing of value for an appearance, speech or article …,” is at the top of the right-hand column.",
    checks=[dict(ok=True, t="Cut from the 1994 U.S. Code on govinfo.gov: title 5, Appendix, Ethics in Government Act of 1978, § 505 (the first of its two pages)."),
            dict(ok=True, t="Page number 54 and the section's heading confirmed on the page.")],
    links=[dict(t="This section on govinfo.gov", href=f"{GOV}/app/details/USCODE-1994-title5/USCODE-1994-title5-app-ethicsing-sec505")],
    copy="Ethics in Government Act of 1978 § 505(3), 5 U.S.C. App. § 505(3) (1994)", save="Ethics-Act-sec-505-5USC-App-1994.pdf", sort="5app505")

# Enacting Clause (p. 818): "(U.S. Code. Title 1, Sections 101-105)", quoted whole. The 1994 Code prints all five on page 3;
# govinfo's granules for §§ 101-105 are each that one page, so the granule for § 101 serves.
USC[("1", "101_105")] = dict(granule="USCODE-1994-title1-chap2-sec101", heading="Enacting clause, resolving clause, words after the first section, numbering of sections, and title of appropriation Acts",
    code_page=3, sec_label="§§ 101–105", copy="1 U.S.C. §§ 101–105 (1994)", save="1-USC-101-105-1994.pdf",
    where="The five sections stand in the left-hand column of page 3, under the chapter's table of sections: “§ 101. Enacting clause,” “§ 102. Resolving clause,” “§ 103. Enacting or resolving words after first section,” “§ 104. Numbering of sections; single proposition” and “§ 105. Title of appropriation Acts.” Their words are the same as Riddick's. Each ends with its source, the Act of July 30, 1947, ch. 388, 61 Stat. 634; section 105 also names Pub. L. 93–344, § 506(a) (1974), 88 Stat. 322, which changed the year in its form to one “ending September 30.” Section 106, on printing bills, starts at the top of the right-hand column.",
    note="Riddick's quotes these sections as they stood in 1992. This is their text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")

# Engrossed Bills and Resolutions (pp. 819-822): "(U.S. Code, Title 1, Section 106)" quoted whole under "[Law on Engrossments]".
# govinfo's granule for § 106 is four Code pages (3-6: the section, then its long notes); the section itself is all in the
# right-hand column of page 3, the granule's first page, so only that page is kept.
USC[("1", "106")] = dict(granules=[("USCODE-1994-title1-chap2-sec106", [1])], granule="USCODE-1994-title1-chap2-sec106",
    heading="Printing bills and joint resolutions", code_page=3, copy="1 U.S.C. § 106 (1994)", save="1-USC-106-1994.pdf",
    where="Section 106, “Printing bills and joint resolutions,” stands at the top of the right-hand column of page 3, beside sections 101–105: “Every bill or joint resolution in each House of Congress shall, when such bill or resolution passes either House, be printed, and such printed copy shall be called the engrossed bill or resolution as the case may be. …” It ends with its source, the Act of July 30, 1947, ch. 388, 61 Stat. 634. Its words are the same as Riddick's. (Below it begin the section's notes, which run on for three more pages, not shown.)",
    note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
# fn 2: "see also House Report 1247 on S.1285 of 78th Cong., 2d sess." (the conference report on the Soldier Voting Act, 1944)
DOCS["hrpt-78-1247"] = dict(pkg="SERIALSET-10845_00_00-070-1247-0000", pdf_pages=[1], shown=[1], serial="10845",
    h="House Report No. 1247, 78th Congress, 2d session", title="Voting in time of war by members of the armed forces, members of the merchant marine, and others (conference report on S. 1285)",
    date="March 10, 1944", sub="Conference report to accompany S. 1285 (March 10, 1944) · U.S. Serial Set No. 10845",
    where="The first page of the report: the committee of conference on S. 1285 recommends that the House recede from its amendments numbered 9, 11 and 12, and agree to the Senate's amendment to House amendment numbered 3 with an amendment: “Omit the matter inserted by the amendment of the Senate to the amendment of the House numbered 3; and Strike out all after the enacting clause of the Senate bill, as amended by the amendments of the House, and insert in lieu thereof the following: …” The report runs to 24 pages; the rest is the text the conferees agreed on and the House managers' statement.",
    copy="H.R. Rep. No. 78-1247 (1944) (Conf. Rep.)", save="House-Report-78-1247-p1.pdf", sort="1944")

# ---- Enrolled Bills and Joint Resolutions (part 57, 2026-12-17) ----
USC[("1", "107")] = dict(granules=[("USCODE-1994-title1-chap2-sec107", [1])], granule="USCODE-1994-title1-chap2-sec107",
    heading="Parchment or paper for printing enrolled bills or resolutions", code_page=7, copy="1 U.S.C. § 107 (1994)", save="1-USC-107-1994.pdf",
    where="Section 107, “Parchment or paper for printing enrolled bills or resolutions,” stands at the foot of the left-hand column of page 7: “Enrolled bills and resolutions of either House of Congress shall be printed on parchment or paper of suitable quality as shall be determined by the Joint Committee on Printing.” It ends with its source, the Act of July 30, 1947, ch. 388, 61 Stat. 635. (The page’s other sections, 106b and 109–112, are not about enrolled bills.)",
    note="Riddick’s refers to this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
# fn 25: "See 303 U.S. 651": the Supreme Court's denial of certiorari of March 14, 1938, in the orders printed in volume 303.
DOCS["usrep-303-651"] = dict(url=f"{_USR}/USREPORTS-303/pdf/USREPORTS-303.pdf", pdf_pages=[723], shown=[651],
    h="International Manufacturers’ Sales Co. v. United States, 303 U.S. 651 (1938) (certiorari denied)",
    title="The Supreme Court denies certiorari in International Manufacturers’ Sales Co. v. United States (March 14, 1938)",
    sub="United States Reports, vol. 303, page 651 (decisions denying certiorari) · March 14, 1938",
    cap=["United States Reports, vol. 303, page 651"],
    notes_before=[dict(w=False, t="Riddick’s gives only “303 U.S. 651.” That page is among the Supreme Court’s “Decisions Denying Certiorari” of the October Term 1937, so there is no opinion: the case is the one entry on the page that comes from the Court of Claims. govinfo.gov files these orders only inside the whole volume, so this page was cut from the volume’s PDF (page 723 of 776). Riddick’s says “an appeal of the case to the United States Supreme Court was denied”; what the Court denied was a petition for a writ of certiorari.")],
    where="Under “Decisions Denying Certiorari,” page 651: “No. 740. International Manufacturers’ Sales Co. v. United States. March 14, 1938. Petition for writ of certiorari to the Court of Claims denied. … Reported below: 85 Ct. Cls. 683.” The Court of Claims’ decision (85 Ct. Cls. 683, of November 1, 1937) is the one Riddick’s describes; govinfo.gov does not have the Court of Claims Reports, so it cannot be shown.",
    checks=[dict(ok=True, t="Cut from the United States Reports on govinfo.gov: vol. 303 (October Term 1937, January 18 to April 11, 1938), PDF page 723 of the whole volume."),
            dict(ok=True, t="Page number 651, the date March 14, 1938 and the case’s entry read on the scan’s text.")],
    links=[dict(t="Volume 303 of the United States Reports on govinfo.gov", href=f"{GOV}/app/details/USREPORTS-303")],
    copy="Int’l Mfrs.’ Sales Co. v. United States, 303 U.S. 651 (1938) (mem.), denying cert. to 85 Ct. Cl. 683 (1937)",
    save="303-US-651-cert-denied-1938-03-14.pdf", sort="1938a")

# ---- Expulsion of Senators (part 59, 2026-12-17) ----
# fn 1 "Constitution of the United States, Article I, Section 5, Clause 2": PDF page 5 of the 1995 Manual's Constitution
# granule = Manual p. 893 (section 761.17). CONST[("I", "5")] is the whole section with a note about clause 4 (Adjournment's).
DOCS["const-art1-s5c2"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[5], shown=[893],
    h="Constitution of the United States, Article I, Section 5, Clause 2", title="Article I, Section 5: each House may punish and expel its Members",
    sub="As printed in the Senate Manual, 1995 edition, page 893",
    cap=["Senate Manual (1995), page 893"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. Riddick's quotation leaves out the clause's first words (“determine the Rules of its Proceedings,”) with stars, and prints the rest in modern style; the Manual follows the original's capitals and spelling: “disorderly Behavior,” “the Concurrence of two thirds.” The words are the same.")],
    where="In the lower half of the page, Senate Manual section 761.17: “2 Each House may determine the Rules of its Proceedings, punish its Members for disorderly Behavior, and, with the Concurrence of two thirds, expel a Member.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 893 and the text of section 5, clause 2 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 5, cl. 2", save="US-Constitution-art-I-sec-5-cl-2.pdf", sort="0001-5")



# ---- Flowers in Senate Chamber (part 62, 2026-12-17) ----
# Fn 1's "Senate Manual, p. 103": Riddick's means the Manual of its day (not on govinfo.gov); the 1995 Manual prints the
# same standing order on its p. 103 too, section 64 "Flowers in the Senate Chamber" (granule SMAN-104-pg103, one page),
# with both resolutions (1905 and S. Res. 221 of 1983). Checked on the scan.
DOCS["sman-64-flowers"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg103.pdf", pdf_pages=[1], shown=[103],
    h="Senate Manual, section 64: Flowers in the Senate Chamber", title="Standing order: Flowers in the Senate Chamber",
    sub="Senate Manual, 1995 edition, page 103",
    cap=["Senate Manual (1995), page 103"],
    notes_before=[dict(w=False, t="Riddick's cites page 103 of the Senate Manual of its day, which is not on govinfo.gov. The 1995 Senate Manual prints the same standing order on its page 103 too, as section 64, so that page is shown.")],
    where="In the upper half of the page, under the heading “Flowers in the Senate Chamber” (section 64): the resolution of February 24, 1905, “That until further orders the Sergeant at Arms is instructed not to permit flowers to be brought into the Senate Chamber” [S. Jour. 261, 58–3, Feb. 24, 1905], and below it S. Res. 221 of September 15, 1983, allowing a display of flowers on the desk of a deceased Senator on the day set aside for eulogies. Both read word for word as Riddick's quotes them, except that the Manual prints “Resolved.” with a period in the second.",
    checks=[dict(ok=True, t="Cut from the Senate Manual (1995) on govinfo.gov: the part “Flowers in the Senate Chamber,” one page."),
            dict(ok=True, t="Page number 103 and the text of both resolutions confirmed on the scan.")],
    links=[dict(t="This part of the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg103")],
    copy="Senate Manual, S. Doc. No. 104-1, § 64, at 103 (1995)", save="Senate-Manual-1995-sec-64-p103.pdf", sort="0103")


# ---- Impeachment (part 69, 2026-12-17) ----
# The 26 Rules of Procedure and Practice in the Senate When Sitting on Impeachment Trials, quoted whole on pp. 866-872:
# the 1995 Senate Manual's granule SMAN-104-pg177, nine pages, Manual pp. 177-185 (sections 100-126)
DOCS["sman-impeach-rules"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg177.pdf", pdf_pages=list(range(1, 10)), shown=list(range(177, 186)),
    h="Rules of Procedure and Practice in the Senate When Sitting on Impeachment Trials", title="The Senate's rules for impeachment trials (Senate Manual, sections 100–126)",
    sub="Senate Manual, 1995 edition, pages 177–185",
    cap=[f"Senate Manual (1995), page {p}" for p in range(177, 186)],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the rules are shown as printed in the 1995 Senate Manual, revised as Riddick's footnote 1 says “pursuant to S. Res. 479, 99–2, Aug. 16, 1986” and not changed between 1992 and 1995. Read side by side with this text, Riddick's quotation has the same rules in the same order, with these differences. Rule XII: Riddick's drops a line — after “the legislative and executive business of the Senate” the rule reads “shall be suspended, and the Secretary shall give notice to the House of Representatives that the Senate is ready to proceed upon the impeachment of ———, in the Senate Chamber,” but Riddick's runs on “prepared with accommodations for the reception of the House of Representatives that the Senate is ready to proceed …,” words that are not in the 1986 rule (they echo the older rule, under which the Chamber was “prepared with accommodations for the reception of the House”). The heading of the form after Rule XXIII is “Form of putting the question on each article of impeachment”; Riddick's prints “updating.” Rule VI ends “essential or conducive to the ends of justice” (Riddick's: “conductive”). Rule VIII has “fail of service” (Riddick's: “fail to service”). Rule XXIII reads “the Senate shall proceed to the consideration of such other matters” here; the resolution as agreed to in 1986 (footnote 1) has “may proceed,” as Riddick's does. Smaller differences of spelling: the Manual writes “subpena,” “can not,” “judgement,” “one fifth,” and “Form of a subpena be issued” and “Form of direction for the service of said subpena.”")],
    where="All nine pages: the rules begin on page 177 under the heading “Rules of Procedure and Practice in the Senate When Sitting on Impeachment Trials” with the note “[Revised pursuant to S. Res. 479, 99–2, Aug. 16, 1986]”, and run from Rule I to Rule XXVI on page 185, with the forms (of putting the question, of a subpena, of direction for its service, of the oath, of summons and of precept) after Rules XXIII and XXV.",
    checks=[dict(ok=True, t="Cut from the Senate Manual (1995) on govinfo.gov: the part “Rules of Procedure and Practice in the Senate When Sitting on Impeachment Trials,” nine pages."),
            dict(ok=True, t="Page numbers 177–185 and the text of all twenty-six rules read against Riddick's quotation.")],
    links=[dict(t="This part of the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg177")],
    copy="Senate Manual, S. Doc. No. 104-1, §§ 100–126, at 177–185 (1995)", save="Senate-Manual-1995-impeachment-rules.pdf", sort="0177")
# "Constitution, Article I, Sections 2 and 3" (p. 865): Article I, section 2, clause 5 (Manual p. 892, section 761.6) and
# section 3, clauses 6 and 7 (Manual p. 893, sections 761.12-761.13); PDF pages 4-5 of the Constitution granule
DOCS["const-art1-impeach"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[4, 5], shown=[892, 893],
    h="Constitution of the United States, Article I, Section 2, Clause 5, and Section 3, Clauses 6 and 7", title="Article I: the House impeaches, the Senate tries impeachments",
    sub="As printed in the Senate Manual, 1995 edition, pages 892–893",
    cap=["Senate Manual (1995), page 892", "Senate Manual (1995), page 893"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. Riddick's quotes the three clauses on impeachment: Article I, section 2, clause 5 (the House's sole power of impeachment) and section 3, clauses 6 and 7 (the Senate's sole power to try impeachments, and the judgment). The words are the same; the Manual keeps the original spelling “chuse.”")],
    where="Page 892, Senate Manual section 761.6: “5 The House of Representatives shall chuse their Speaker and other Officers; and shall have the sole Power of Impeachment.” Page 893, sections 761.12 and 761.13: “6 The Senate shall have the sole Power to try all Impeachments. When sitting for that Purpose, they shall be on Oath or Affirmation. When the President of the United States is tried, the Chief Justice shall preside: And no Person shall be convicted without the Concurrence of two-thirds of the Members present.” and “7 Judgment in Cases of Impeachment shall not extend further than to removal from Office, and disqualification to hold and enjoy any Office of honor, Trust, or Profit under the United States: but the Party convicted shall nevertheless be liable and subject to Indictment, Trial, Judgment, and Punishment, according to Law.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page numbers 892–893 and the text of the three clauses confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 2, cl. 5; § 3, cls. 6–7", save="US-Constitution-art-I-impeachment.pdf", sort="0001-2")
# fn 1 "See S. Rpt. 99-401 from the Committee on Rules and Administration, which accompanied S. Res. 479": the whole
# report (24 pages) from govinfo's Serial Set, No. 13677
DOCS["srpt-99-401"] = dict(pkg="SERIALSET-13677_00_00-036-0401-0000", pdf_pages=list(range(1, 25)), shown=list(range(1, 25)), serial="13677",
    h="Senate Report No. 99-401, 99th Congress, 2d session", title="Amending the Rules of Procedure and Practice in the Senate When Sitting on Impeachment Trials",
    date="August 13, 1986", sub="Committee on Rules and Administration, to accompany S. Res. 479 (August 13, 1986) · U.S. Serial Set No. 13677",
    cap=[f"Report page {p}" for p in range(1, 25)],
    notes_before=[dict(w=False, t="Riddick's cites the report as a whole, with no page, so all of it is shown. Mr. Mathias, from the Committee on Rules and Administration, reports the original resolution S. Res. 479 and recommends that it be agreed to; the report gives the background (the Claiborne impeachment), explains the changes rule by rule, and prints the rules as revised.")],
    where="The whole report: its title page (“Amending the Rules of Procedure and Practice in the Senate When Sitting on Impeachment Trials,” August 13 (legislative day, August 11), 1986, “[To accompany S. Res. 479]”), the background, the section-by-section explanation and the text of the revised rules.",
    checks=[dict(ok=True, t="Cut from the U.S. Congressional Serial Set on govinfo.gov: Serial No. 13677, Senate Report 99-401, all 24 pages."),
            dict(ok=True, t="Report number, date and subject confirmed on the scan.")],
    links=[dict(t="This report on govinfo.gov", href=f"{GOV}/app/details/SERIALSET-13677_00_00-036-0401-0000")],
    copy="S. Rep. No. 99-401 (1986)", save="Senate-Report-99-401.pdf", sort="1986")



# ---- Investigations and Inquiries (2026-12-17) ----
# The chapter quotes 2 U.S.C. 68-68d ("Payments From Contingent Fund of Senate") and 2 U.S.C. 69 ("Payments for Expenses
# of Committees"). Both from the 1994 Code, title 2, chapter 3, pages 116-120 (each page read with pdftotext).
_T2C3 = "USCODE-1994-title2-chap3-sec"
USC[("2", "68_68d")] = dict(granules=[(_T2C3 + "68", [1]), (_T2C3 + "68-1", [2]), (_T2C3 + "68-5", [2]), (_T2C3 + "68a", [1]), (_T2C3 + "68b", [2])],
    granule=_T2C3 + "68", heading="Payments from Senate contingent fund, and the sections after it through § 68d",
    code_page=116, sec_label="§§ 68–68d", copy="2 U.S.C. §§ 68–68d (1994)", save="2-USC-68-68d-1994.pdf",
    where="Pages 116 to 120 of title 2. Section 68 (“Payments from Senate contingent fund”) is on page 116, with § 68–1 starting at the foot of its right-hand column; §§ 68–2 to 68–5 are on page 117; § 68–6 on page 118; §§ 68a and 68b on page 119; §§ 68c and 68d on page 120. The 1994 edition also prints three sections enacted after Riddick's was written (§§ 68–6a, 68–7 and 68–8, on pages 118–119), which Riddick's does not quote, and the Code's notes on each section's history.",
    note="Riddick's quotes these sections as they stood in 1992. This is their text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("2", "69")] = dict(granule=_T2C3 + "69", heading="Expenses of committees payable from Senate contingent fund", code_page=120,
    copy="2 U.S.C. § 69 (1994)", save="2-USC-69-1994.pdf",
    where="Section 69 is on this page, at the foot of the left-hand column and the top of the right-hand column, under the heading “§ 69. Expenses of committees payable from Senate contingent fund.”",
    note="Riddick's quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")


# ---- Joint Committees (part 73, 2026-12-17) ----
# Fn 4: "Pub. L. 591, 84th Cong., 2d Sess." = Act of June 18, 1956, ch. 399, 70 Stat. 289-290 (granule STATUTE-70-Pg289-3,
# 2 pages; the Act starts low on p. 289 under Public Laws 588-590 and ends at the top of p. 290). Linked by a day_cites law dict.
PL[("84", "591")] = ("70", "289")
STAT[("70", "289")] = dict(granule="STATUTE-70-Pg289-3", pdf_pages=[1, 2], shown_pages=[289, 290], pdf_page=1,
    act="An Act to amend the Employment Act of 1946, as amended", law="Pub. L. 84-591", first_page=289, section="1–2",
    subject="Economic Report of the President due by January 20; the Joint Committee on the Economic Report renamed the Joint Economic Committee",
    where="Public Law 591 (chapter 399, June 18, 1956, S. 3332) starts at the foot of page 289, below Public Laws 588 to 590. Section 1 makes the President's economic report due “not later than January 20 of each year” instead of at the beginning of each regular session; section 2, at the top of page 290, renames the “Joint Committee on the Economic Report” the “Joint Economic Committee” in section 5(a) of the Employment Act of 1946 and in every other statute.",
    copy="Act of June 18, 1956, Pub. L. No. 84-591, 70 Stat. 289")

# ---- Memorial Services (2026-12-17) ----
# "Section 723 of Title 44 of the United States Code provides for the publication of memorials of deceased Senators" (text, p. 915, and footnote 8)
USC[("44", "723")] = dict(granule="USCODE-1994-title44-chap7-sec723", heading="Memorial addresses: preparation; distribution", code_page=21,
    copy="44 U.S.C. § 723 (1994)", save="44-USC-723-1994.pdf",
    where="Section 723 starts at the foot of the left-hand column, under the heading “§ 723. Memorial addresses: preparation; distribution”: “After the final adjournment of each session of Congress, there shall be compiled, prepared, printed with illustrations, and bound in cloth in one volume, in the style, form, and manner directed by the Joint Committee on Printing, … the legislative proceedings of Congress and the exercises at the general memorial services held in the House of Representatives during each session relative to the death of a Member of Congress or a former Member of Congress who served as Speaker,” and runs on at the top of the right-hand column with the numbers of copies; it ends “The ‘usual number’ of memorial addresses may not be printed.”",
    note="Riddick's footnote 8 quotes this section as saying that “there should be compiled, prepared, printed with illustration and bound with cloth in one volume, in the style, form, and manner,” etc. The Code reads “shall be compiled, prepared, printed with illustrations, and bound in cloth.” This is the section in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov; the words “or a former Member of Congress who served as Speaker” were added in 1981 (Pub. L. 97–51), after the Senate's action of 1969 that footnote 8 describes.")
# The text names a Record day with no footnote: "as the following one (S. Res. 298) adopted on March 22, 1974"
DOCS["rec-1974-03-22-p7944"] = dict(pkg="GPO-CRECB-1974-pt6", url=f"{GOV}/content/pkg/GPO-CRECB-1974-pt6/pdf/GPO-CRECB-1974-pt6-4-1.pdf",
    pdf_pages=[112], shown=[7944],
    h="Congressional Record, March 22, 1974", title="S. Res. 298, 93d Congress: the death of former Senator B. Everett Jordan",
    sub="Vol. 120, part 6, page 7944 · Senate, March 22, 1974 · S. Res. 298 agreed to",
    cap=["Congressional Record (bound), vol. 120, page 7944"],
    notes_before=[dict(w=False, t="Riddick's names this resolution in the text, with its date but no footnote. It was found by searching that day's Senate proceedings (pp. 7833–7949): earlier in the day the resolution is listed under the heading “Senate Resolution 298—Submission of a Resolution Expressing the Sorrow of the Senate in Respect to the Death of Former Senator B. Everett Jordan” (pp. 7858–7859), with the words “The resolution is printed in full later in the Record, when it was adopted”; this is that later page. The words of the resolution are the same as Riddick's.")],
    where="In the left-hand column, under the heading “Death of Former Senator B. Everett Jordan, of North Carolina—Senate Resolution 298”: Mr. Ervin, at the request of Mr. Cannon, chairman of the Committee on Rules and Administration, submits the resolution and asks for its immediate consideration; the clerk reads it (“Resolved, That the Senate has heard with profound sorrow and deep regret the announcement of the death of the Honorable B. Everett Jordan …”), and “Without objection, the resolution is agreed to.” Senators’ tributes follow. In the middle column Mr. Mansfield obtains the order that when the Senate adjourns that day it stand adjourned until 11 a.m. on Tuesday, March 26.",
    checks=[dict(ok=True, t="Cut from the permanent Congressional Record on govinfo.gov: vol. 120, part 6, Senate proceedings of March 22, 1974 (pp. 7833–7949), page 7944."),
            dict(ok=True, t="Page number and date confirmed on the scan.")],
    links=[dict(t="The Senate's proceedings of March 22, 1974 on govinfo.gov", href=f"{GOV}/app/details/GPO-CRECB-1974-pt6/GPO-CRECB-1974-pt6-4-1")],
    copy="120 Cong. Rec. 7944 (1974)", save="Congressional-Record-1974-03-22-p7944.pdf", sort="1974a")

# Mileage Pay for Travel of Senators (part 84, 2026-12-17), footnote 1: "Sec. 48 of 2 U.S.C." (the mileage rate is § 43, shown after it)
# and "Pub. L. 92-607, approved Oct. 31, 1972; as amended by Pub. L. 95-94" (the Senators' office expense account, now 2 U.S.C. 58)
USC[("2", "48")] = dict(granules=[("USCODE-1994-title2-chap3-sec48", None), ("USCODE-1994-title2-chap3-sec43", None)],
    granule="USCODE-1994-title2-chap3-sec48", heading="Certification of salary and mileage accounts", code_page=35,
    cap=["U.S. Code, title 2, page 35 (§ 48, as cited)", "U.S. Code, title 2, page 27 (§ 43, Mileage of Senators)"],
    copy="2 U.S.C. § 48 (1994)", save="2-USC-48-and-43-1994.pdf",
    misprint="Riddick’s cites “Sec. 48 of 2 U.S.C.” for the mileage rate of 20 cents per mile. Section 48 of title 2 is “Certification of salary and mileage accounts”: the President of the Senate certifies Senators’ salary and mileage accounts. The rule the text states, word for word, is section 43, “Mileage of Senators”: “Each Senator shall receive mileage at the rate of 20 cents per mile, to be estimated by the nearest route usually traveled in going to and returning from each regular session.” Both come from section 17 of the act of July 28, 1866 (the Code’s note under § 43 says so). Section 48, as cited, is shown first, then section 43 on page 27 of the Code.",
    where="First page (page 35 of the Code): § 48, “Certification of salary and mileage accounts,” is in the right-hand column. Second page (page 27): § 43, “Mileage of Senators,” is near the top of the right-hand column; its notes say that a 1993 law (Pub. L. 103–69) struck out the references to Representatives and Delegates, after Riddick’s 1992 edition.",
    note="Riddick’s cites the Code as it stood in 1992. These are its pages in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
PL[("92", "607")] = ("86", "1505")
STAT[("86", "1505")] = dict(granule="STATUTE-86-Pg1498", pdf_pages=[8, 9, 10, 11], shown_pages=[1505, 1506, 1507, 1508], pdf_page=8,
    act="Supplemental Appropriations Act, 1973", law="Pub. L. 92-607", first_page=1498, section="506",
    subject="Section 506: Senators’ official office expenses paid from the contingent fund of the Senate, now 2 U.S.C. 58",
    where="Section 506 begins in the lower half of page 1505: “Effective January 1, 1973, and thereafter, the contingent fund of the Senate is made available for payment to or on behalf of each Senator, upon certification of the Senator, for the following expenses incurred by the Senator and his staff”; on page 1506 its paragraph (8) covers “actual transportation expenses incurred by the Senator in traveling on official business by the nearest usual route between Washington, District of Columbia, and the State he represents.” The section runs to page 1508, where section 507 begins. The Act does not use the name “Consolidated Office Expense Allowance”; the U.S. Code classifies section 506 as 2 U.S.C. 58.",
    copy="Supplemental Appropriations Act, 1973, Pub. L. No. 92-607, § 506, 86 Stat. 1498, 1505–08 (1972)")
PL[("95", "94")] = ("91", "663")
STAT[("91", "663")] = dict(granule="STATUTE-91-Pg653", pdf_pages=[11, 12, 13], shown_pages=[663, 664, 665], pdf_page=11,
    act="Legislative Branch Appropriation Act, 1978", law="Pub. L. 95-94", first_page=653, section="112",
    subject="Section 112: amendments to section 506 of the Supplemental Appropriations Act, 1973 (2 U.S.C. 58)",
    where="Section 112 begins in the lower half of page 663: “(a) Section 506(a) of the Supplemental Appropriations Act, 1973 (2 U.S.C. 58(a)) is amended,” among other things by putting in a new paragraph (8), “subject to the provisions of subsection (e), reimbursement of travel expenses incurred by the Senator and employees in his office.” Subsection (c), on page 664, rewrites the rules for reimbursing transportation expenses. The section ends near the top of page 665, where section 113 begins.",
    copy="Legislative Branch Appropriation Act, 1978, Pub. L. No. 95-94, § 112, 91 Stat. 653, 663–65 (1977)")


# Pay Increases (pp. 981-983): "[2 U.S.C. 358 and 359]" quoted with their Statutes notes; "Public Law 91-656 (84 Stat. 1946;
# 5 U.S.C. 5305)", "5 U.S.C. 5305 (84 Stat. 1946)"; "Sec. 225(h)/(i) ... 81 Stat. 644"; "Sec. 701(f)/(g) of the Ethics Reform Act of 1989"
USC[("2", "358")] = dict(granules=[("USCODE-1994-title2-chap11-sec358", [1])], granule="USCODE-1994-title2-chap11-sec358",
    heading="Recommendations of President with respect to pay", code_page=232,
    where="Section 358 begins near the foot of the left-hand column of page 232 and ends at the top of the right-hand column with its source note (“Pub. L. 101–194, title VII, § 701(f), Nov. 30, 1989, 103 Stat. 1765”). The Code’s notes after it, on the President’s salary messages, fill pages 233–236 and are left out. Where Riddick’s quotes the Act’s own words (“subsection (g),” “subsection (f)”), the Code writes “section 357 of this title,” “section 356 of this title”: the same provisions, numbered the Code’s way.",
    note="Riddick’s quotes this section as it stood in 1992. This is its page in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("2", "359")] = dict(granules=[("USCODE-1994-title2-chap11-sec359", [1])], granule="USCODE-1994-title2-chap11-sec359",
    heading="Effective date of recommendations of President", code_page=237,
    where="Section 359 is in the right-hand column of page 237, ending with its source note (“§ 701(g), Nov. 30, 1989, 103 Stat. 1765”). Where Riddick’s quotes the Act’s own words (“subsection (h)”), the Code writes “section 358 of this title.”",
    note="Riddick’s quotes this section as it stood in 1992. This is its page in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
USC[("5", "5305")] = dict(granule="USCODE-1994-title5-partIII-subpartD-chap53-subchapI-sec5305", heading="Special pay authority", code_page=293,
    copy="5 U.S.C. § 5305 (1994)", save="5-USC-5305-1994.pdf",
    misprint="Riddick’s cites 5 U.S.C. 5305 for the alternative pay plan and the resolution disapproving it. That was section 5305 as the Federal Pay Comparability Act of 1970 (Public Law 91-656, 84 Stat. 1946) wrote it, “Annual pay reports and adjustments.” The Federal Employees Pay Comparability Act of 1990 (Public Law 101-509, before Riddick’s 1992 edition) replaced it, so in the 1994 Code shown here § 5305 is “Special pay authority,” a different provision. The procedure Riddick’s describes is in the 1971 law itself, 84 Stat. 1946–1949, also linked in the text.",
    where="Section 5305, “Special pay authority,” begins in the right-hand column of page 293 of the Code. The left-hand column ends the section before it, § 5304a.",
    note="This is the section as printed in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
STAT[("84", "1946")] = dict(granule="STATUTE-84-Pg1946", pdf_pages=[1, 2, 3, 4], shown_pages=[1946, 1947, 1948, 1949], pdf_page=1,
    act="Federal Pay Comparability Act of 1970", law="Pub. L. 91-656", first_page=1946, section="3",
    subject="Section 3: new 5 U.S.C. 5305, annual pay reports and adjustments; the alternative plan and the resolution disapproving it",
    where="Public Law 91-656 (January 8, 1971) begins on page 1946: “This Act may be cited as the ‘Federal Pay Comparability Act of 1970’.” Section 3 adds a new section 5305 to title 5, “Annual pay reports and adjustments,” starting on the same page. On page 1948 the President may transmit to Congress “before September 1 of that year such alternative plan with respect to a pay adjustment as he considers appropriate,” which takes effect unless, within 30 days of continuous session, “either House adopts a resolution disapproving the alternative plan.” The rules for such a resolution follow on pages 1948–1949: discharge of the committee after 10 calendar days, debate on the motion limited to 1 hour, debate on the resolution “limited to not more than 2 hours,” and no amendment, motion to recommit or motion to reconsider.",
    copy="Federal Pay Comparability Act of 1970, Pub. L. No. 91-656, § 3, 84 Stat. 1946, 1946–49 (1971)",
    misprint="Riddick’s heads this part “Federal Pay Comparability Act of 1974.” The Act’s own short title, on page 1946, is the “Federal Pay Comparability Act of 1970” (Public Law 91-656, approved January 8, 1971, as Riddick’s text says).")
STAT[("81", "644")] = dict(granule="STATUTE-81-Pg613", pdf_pages=[32], shown_pages=[644], pdf_page=32,
    act="Postal Revenue and Federal Salary Act of 1967 (title II: Federal Salary Act of 1967)", law="Pub. L. 90-206", first_page=613, section="225(g)–(j)",
    subject="Section 225(h) and (i): the President’s pay recommendations and their effective date, as first enacted",
    where="Page 644 holds subsections (g) to (j) of section 225, as enacted in 1967: (g) the Commission’s report to the President, (h) “Recommendations of the President with respect to pay” and (i) “Effective date of recommendations of the President.” This is the original text; the words Riddick’s quotes are those of the 1989 Ethics Reform Act, which rewrote (h) and (i) (103 Stat. 1765, also linked).",
    copy="Federal Salary Act of 1967, Pub. L. No. 90-206, tit. II, § 225, 81 Stat. 613, 644 (1967)")
STAT[("103", "1765")] = dict(granule="STATUTE-103-Pg1716", pdf_pages=[50, 51], shown_pages=[1765, 1766], pdf_page=50,
    act="Ethics Reform Act of 1989", law="Pub. L. 101-194", first_page=1716, section="701(f), (g)",
    subject="Section 701(f) and (g): new text of section 225(h) and (i) of the Federal Salary Act of 1967 (2 U.S.C. 358, 359)",
    where="Section 701(f), near the top of page 1765, rewrites section 225(h), “Recommendations of the President with respect to pay”; section 701(g) follows, rewriting section 225(i), “Effective date of recommendations of the President,” and runs onto the top of page 1766. These are the words Riddick’s quotes.",
    copy="Ethics Reform Act of 1989, Pub. L. No. 101-194, § 701(f)–(g), 103 Stat. 1716, 1765–66")

# ---- Reorganization Plans (part 118, 2026-12-17) ----
# The chapter quotes 5 U.S.C. 903(b)-(c), 905, 906, 908-912 "as Amended through Public Law 98-614": the 1994 Code's chapter 9,
# pages 89-95 (PDF pages 7-13 of the chapter's granule; section 903 starts at the top of page 89, section 912 ends on page 95)
USC[("5", "903_912")] = dict(granules=[("USCODE-1994-title5-partI-chap9", [7, 8, 9, 10, 11, 12, 13])], granule="USCODE-1994-title5-partI-chap9",
    heading="Reorganization plans (chapter 9 of title 5, sections 903–912)", code_page=89, sec_label="§§ 903–912",
    copy="5 U.S.C. §§ 903–912 (1994)", save="5-USC-903-912-1994.pdf",
    where="Section 903, “Reorganization plans,” starts near the top of the right-hand column of page 89 (subsections (b) and (c), which Riddick’s quotes, follow); section 905, “Limitation on powers,” is on page 91; section 906 on page 92; sections 908 to 911 on pages 93 and 94; section 912, “Procedure after report or discharge of committee; debate; vote on final passage,” starts on page 94 and ends on page 95. The notes printed after each section give its history.",
    note="Riddick’s quotes these sections “as Amended through Public Law 98-614” (1984). This is their text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")


# ---- Senators (part 128, 2026-12-17) ----
# "regulated by Section 36 of Title 2, U.S. Code" (quoted in full) and the four Acts in its source note
USC[("2", "36")] = dict(granules=[("USCODE-1994-title2-chap3-sec36", [1])], granule="USCODE-1994-title2-chap3-sec36",
    heading="Salaries of Senators", code_page=23,
    where="Section 36, “Salaries of Senators,” is in the right-hand column of page 23, ending with its source note (“Feb. 10, 1923, ch. 68, 42 Stat. 1225; Feb. 6, 1931, ch. 111, 46 Stat. 1065; June 19, 1934, ch. 648, title I, § 1, 48 Stat. 1022; Feb. 13, 1935, ch. 6, § 1, 49 Stat. 22, 23.”). Its three paragraphs match Riddick’s quotation word for word. The notes after it (on the next page, left out) give its history.",
    note="Riddick’s quotes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
STAT[("42", "1225")] = dict(granule="STATUTE-42-Pg1225-2", pdf_page=1,
    act="Joint Resolution of February 10, 1923, ch. 68", law="Pub. Res. No. 87", first_page=1225, section="",
    subject="To provide for the payment of salaries of Senators appointed to fill vacancies",
    where="Chapter 68 (S. J. Res. 248) is in the middle of page 1225: salaries of Senators appointed to fill vacancies “shall commence on the day of their appointment and continue until their successors are elected and qualified”; those of Senators elected to fill vacancies, “on the day they qualify”; and where no appointments have been made, “on the day following their election.”",
    copy="Joint Resolution of Feb. 10, 1923, ch. 68, 42 Stat. 1225")
STAT[("46", "1065")] = dict(granule="STATUTE-46-Pg1064-3", pdf_pages=[2], shown_pages=[1065], pdf_page=2,
    act="First Deficiency Act, 1931 (Act of February 6, 1931, ch. 111)", law="Pub. L. 71-612", first_page=1064, section="",
    subject="Under “Legislative—Senate”: amends Public Resolution 87 of 1923 on the salaries of Senators filling vacancies",
    where="In the upper half of page 1065, under “Legislative—Senate”: “That Public Resolution Numbered 87, approved February 10, 1923 (42 Stat. 1225), is amended to read as follows,” adding that when Senators are elected during a sine die adjournment, “at a time other than a general election,” to succeed appointees, their salaries commence on the day following their election “and the salaries of such appointees shall cease on that date.”",
    copy="Act of Feb. 6, 1931, ch. 111, 46 Stat. 1064, 1065")
STAT[("48", "1022")] = dict(granule="STATUTE-48-Pg1021", pdf_pages=[2], shown_pages=[1022], pdf_page=2,
    act="Deficiency Appropriation Act of June 19, 1934, ch. 648", law="Pub. L. 73-412", first_page=1021, section="1 (title I)",
    subject="Title I, section 1: compensation of Senators; salaries of Senators appointed or elected to fill vacancies",
    where="Near the top of page 1022, under “Compensation of Senators”: “Salaries of Senators appointed to fill vacancies in the Senate shall commence on the day of their appointment and continue until their successors are elected and qualified,” followed by the rules for Senators elected to fill vacancies and for those elected during a sine die adjournment.",
    copy="Act of June 19, 1934, ch. 648, tit. I, § 1, 48 Stat. 1021, 1022")
STAT[("49", "22")] = dict(granule="STATUTE-49-Pg22", pdf_pages=[1, 2], shown_pages=[22, 23], pdf_page=1,
    act="Joint Resolution of February 13, 1935, ch. 6", law="Pub. Res. No. 3 (74th Cong.)", first_page=22, section="1",
    subject="Additional appropriations for fiscal year 1935; under “Senate,” the salaries of Senators appointed or elected to fill vacancies",
    where="Chapter 6 (H. J. Res. 88) begins in the upper half of page 22. Under “Senate,” at the foot of page 22: “Salaries of Senators appointed to fill vacancies in the Senate shall commence on the day of their appointment and continue until their successors are elected and qualified: Provided, That when Senators have been elected during a sine die adjournment …”; the paragraph runs onto the top of page 23 (“Salaries of Senators elected during a session to succeed appointees shall commence on the day they qualify …”). These are the words of 2 U.S.C. 36 as Riddick’s quotes it.",
    copy="Joint Resolution of Feb. 13, 1935, ch. 6, § 1, 49 Stat. 22, 22–23")


# ---- President Pro Tempore (part 107, 2026-12-17) ----
# heading "Article I, Section 3 of Constitution" (clause 5 quoted): PDF page 4 of the 1995 Manual's Constitution granule =
# Manual p. 892 (section 761.11). Linked by config text_links.
DOCS["const-art1-s3c5"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[4], shown=[892],
    h="Constitution of the United States, Article I, Section 3, Clause 5", title="Article I, Section 3: the Senate chooses its other officers and a President pro tempore",
    sub="As printed in the Senate Manual, 1995 edition, page 892",
    cap=["Senate Manual (1995), page 892"],
    notes_before=[dict(w=False, t="Riddick’s 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. The clause Riddick’s quotes is Article I, section 3, clause 5. The Manual follows the original spelling (“chuse”) and reads “a President pro tempore”; Riddick’s prints “choose” and leaves out the “a.”")],
    where="In the middle of the page, Senate Manual section 761.11: “5 The Senate shall chuse their other Officers, and also a President pro tempore, in the absence of the Vice President, or when he shall exercise the Office of President of the United States.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 892 and the text of section 3, clause 5 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 3, cl. 5", save="US-Constitution-art-I-sec-3-cl-5.pdf", sort="0001-3-5")
# fn 26 "see also 286 U. S. 482": Edwards v. United States, decided May 31, 1932, pp. 482-494 of vol. 286 (granule
# USREPORTS-286-482, 13 PDF pages); its first page (heading, syllabus) and last page (the answer). Linked by a day_cites law dict.
DOCS["usrep-286-482"] = dict(url=f"{_USR}/USREPORTS-286/pdf/USREPORTS-286-482.pdf", pdf_pages=[1, 13], shown=[482, 494],
    h="Edwards v. United States, 286 U.S. 482 (1932)", title="Edwards v. United States: a bill signed by the President after Congress has adjourned (May 31, 1932)",
    sub="United States Reports, vol. 286, pages 482 and 494 · decided May 31, 1932",
    cap=["United States Reports, vol. 286, page 482", "United States Reports, vol. 286, page 494"],
    notes_before=[dict(w=False, t="Riddick’s cites the first page of the decision, Edwards v. United States, which runs from page 482 to page 494 of volume 286. Shown here are its first page (the case’s heading and the syllabus, which sums up the holding) and its last page, with the answer. The top of page 482 is the end of the case before it; the bottom of page 494 is the start of the next (Wyoming v. Colorado). The case concerns the President’s signing of bills after Congress has adjourned, the matter related to the text’s point on the signing of enrolled bills during an adjournment.")],
    where="Halfway down page 482: “Edwards v. United States. Certificate from the Court of Claims. No. 790. Argued April 11, 1932.—Decided May 31, 1932.” The syllabus: “Under § 7 of Art. I of the Constitution, a bill signed by the President within ten days (Sundays excepted) after it was presented to him, but after the final adjournment of the Congress that passed it, becomes a law.” At the top of page 494: “In the instant case, the President, to whom the bill was presented, approved it within the time prescribed by the Constitution, and upon that approval it became a law. The question certified is answered in the affirmative. Question answered ‘Yes.’”",
    checks=[dict(ok=True, t="Cut from the United States Reports on govinfo.gov: the decision Edwards v. United States, 286 U.S. 482 (13 pages), its first and last pages."),
            dict(ok=True, t="Page numbers 482 and 494 and the decision date confirmed on the scan.")],
    links=[dict(t="The whole decision on govinfo.gov", href=f"{GOV}/app/details/USREPORTS-286/USREPORTS-286-482")],
    copy="Edwards v. United States, 286 U.S. 482 (1932)", save="Edwards-v-United-States-286-US-482.pdf", sort="1932b")


# ---- Revenue (part 121, 2026-12-17) ----
# heading "Constitution, Article I, Section 7" ([Proposals To Raise Revenue], clause 1 quoted): PDF page 6 of the 1995
# Manual's Constitution granule = Manual p. 894 (section 761.22). Linked by config text_links.
DOCS["const-art1-s7c1"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[6], shown=[894],
    h="Constitution of the United States, Article I, Section 7, Clause 1", title="Article I, Section 7: bills for raising revenue originate in the House",
    sub="As printed in the Senate Manual, 1995 edition, page 894",
    cap=["Senate Manual (1995), page 894"],
    notes_before=[dict(w=False, t="Riddick’s 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. The clause Riddick’s quotes is Article I, section 7, clause 1, in the same words.")],
    where="In the middle of the page, Senate Manual section 761.22: “SECTION 7. 1 All Bills for raising Revenue shall originate in the House of Representatives; but the Senate may propose or concur with Amendments as on other Bills.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 894 and the text of section 7, clause 1 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 7, cl. 1", save="US-Constitution-art-I-sec-7-cl-1.pdf", sort="0001-7-1")


# ---- President of the United States (part 106, 2026-12-17) ----
# heading "Article I, Section 7 of Constitution" ([Veto], clauses 2 and 3 quoted): PDF pages 6-7 of the 1995 Manual's
# Constitution granule = Manual pp. 894-895 (sections 761.23-761.24). Linked by config text_links.
DOCS["const-art1-s7c2"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[6, 7], shown=[894, 895],
    h="Constitution of the United States, Article I, Section 7, Clauses 2 and 3", title="Article I, Section 7: bills, orders and resolutions presented to the President; the veto",
    sub="As printed in the Senate Manual, 1995 edition, pages 894–895",
    cap=["Senate Manual (1995), page 894", "Senate Manual (1995), page 895"],
    notes_before=[dict(w=False, t="Riddick’s 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. The two paragraphs Riddick’s quotes are Article I, section 7, clauses 2 and 3. Riddick’s copy differs from the Manual’s only in small points of form (“becomes” and “approves” for the Constitution’s “become” and “approve,” “two-thirds” for “two thirds,” “Yeas” for “yeas”).")],
    where="Clause 2 starts in the lower part of page 894, Senate Manual section 761.23: “2 Every Bill which shall have passed the House of Representatives and the Senate, shall, before it become a Law, be presented to the President of the United States …”; it ends at the top of page 895 (“… in which Case it shall not be a Law.”). Clause 3 follows there, section 761.24: “3 Every Order, Resolution, or Vote to which the Concurrence of the Senate and House of Representatives may be necessary (except on a question of Adjournment) shall be presented to the President of the United States …”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page numbers 894 and 895 and the text of section 7, clauses 2 and 3 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 7, cls. 2–3", save="US-Constitution-art-I-sec-7-cl-2-3.pdf", sort="0001-7-2")
# heading "Article II, Section 3 of Constitution" ([Messages to Congress and Adjournment of Congress by President]): PDF page
# 12 of the same granule = Manual p. 900 (section 762.12). Linked by config text_links.
DOCS["const-art2-s3"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[12], shown=[900],
    h="Constitution of the United States, Article II, Section 3", title="Article II, Section 3: the State of the Union; convening and adjourning the Houses",
    sub="As printed in the Senate Manual, 1995 edition, page 900",
    cap=["Senate Manual (1995), page 900"],
    notes_before=[dict(w=False, t="Riddick’s 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. Riddick’s quotes the section in the same words, up to “proper” (its “. . . .” leaves out the rest of the section).")],
    where="In the upper part of the page, Senate Manual section 762.12: “SECTION 3. He shall from time to time give to the Congress Information of the State of the Union, and recommend to their Consideration such Measures as he shall judge necessary and expedient; he may, on extraordinary Occasions, convene both Houses, or either of them, and in Case of Disagreement between them, with Respect to the Time of Adjournment, he may adjourn them to such Time as he shall think proper; he shall receive Ambassadors and other public Ministers; …”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 900 and the text of Article II, section 3 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. II, § 3", save="US-Constitution-art-II-sec-3.pdf", sort="0002-3")
# footnote 17 "15 U.S.C. 1022" (the Economic Report): the 1994 Code, granule pages 1-2 = Code pp. 801-802 (p. 803 is § 1022a)
USC[("15", "1022")] = dict(granules=[("USCODE-1994-title15-chap21-sec1022", [1, 2])], granule="USCODE-1994-title15-chap21-sec1022",
    heading="Economic Report of President", code_page=801,
    where="Section 1022 starts near the foot of the right-hand column of page 801, under the heading “§ 1022. Economic Report of President; coverage; supplementary reports …”. Subsection (a) begins: “The President shall annually transmit to the Congress not later than 10 days after the submission of the budget under section 1105(a) of title 31 … an economic report.” The section and its notes run on to page 802, where the note “Amendments” explains the 1990 change.",
    note="Riddick's cites this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.",
    misprint="Riddick’s says the President transmits the economic report “during the first 20 days of each regular session.” That was the law’s wording until November 5, 1990, when Pub. L. 101-508 changed it to “annually … not later than 10 days after the submission of the budget under section 1105(a) of title 31” (the “Amendments” note on page 802). So Riddick’s 1992 wording was already out of date.")

# text "under the First Amendment to the Constitution, a petition of grievance" (p. 1010): Amendment I, PDF page 1 of the
# 1995 Manual's amendments granule = Manual p. 907 (section 771). Linked by config text_links.
DOCS["const-amdt1"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg907.pdf", pdf_pages=[1], shown=[907],
    h="Constitution of the United States, Amendment I", title="First Amendment: freedom of speech, of the press, of assembly, and to petition",
    sub="As printed in the Senate Manual, 1995 edition, page 907",
    cap=["Senate Manual (1995), page 907"],
    notes_before=[dict(w=False, t="Riddick’s 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="In the upper half of the page, under “AMENDMENT [I]” (Senate Manual section 771): “Congress shall make no law respecting an establishment of religion, or prohibiting the free exercise thereof; or abridging the freedom of speech, or of the press; or the right of the people peaceably to assemble, and to petition the Government for a redress of grievances.”",
    checks=[dict(ok=True, t="Cut from the amendments to the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 907–927)."),
            dict(ok=True, t="Page number 907 and the amendment's heading confirmed on the scan.")],
    links=[dict(t="The amendments to the Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg907")],
    copy="U.S. Const. amend. I", save="US-Constitution-amendment-I.pdf", sort="0090-01")

# ---- Senate Legal Counsel (part 127, 2026-12-17) ----
# The chapter cites Title VII of the Ethics in Government Act of 1978 (Pub. L. 95-521, "Senate Legal Counsel", 92 Stat.
# 1875-1885 = PDF pages 52-62 of granule STATUTE-92-Pg1824) section by section ("Ethics Act, § 701(a) and (b)"), each
# with its place in the U.S. Code (2 U.S.C. 288-288l, 1994 edition, title 2 chapter 9D, Code pages 218-223). Every page
# read with pdftotext. Ids "stat-92-1875.701" etc.: one entry per section (several start on one page); linked by
# day_cites law dicts in fixes/slc.json.
_E78 = dict(granule="STATUTE-92-Pg1824", act="Ethics in Government Act of 1978", law="Pub. L. 95-521", first_page=1824)


def _e78(sec, pdfs, subject, where):
    shown = [p + 1823 for p in pdfs]
    lp = str(shown[0]) + (f"–{str(shown[-1])[-2:]}" if len(shown) > 1 else "")
    STAT[("92", f"{shown[0]}.{sec}")] = dict(_E78, pdf_pages=list(pdfs), shown_pages=shown, pdf_page=pdfs[0], label_page=lp,
        shown_page=shown[0], section=str(sec), subject=subject, where=where, save=f"Ethics-Act-1978-sec-{sec}-92-Stat-{shown[0]}.pdf",
        copy=f"Ethics in Government Act of 1978, Pub. L. No. 95-521, § {sec}, 92 Stat. 1824, {lp}")


_e78(701, [52, 53], "Section 701: the Office of Senate Legal Counsel; the Counsel, Deputy Counsel and Assistant Counsels",
     "Title VII, “Senate Legal Counsel,” begins in the lower part of page 1875 with section 701, “Establishment of Office of Senate Legal Counsel.” Subsection (a) is on pages 1875–1876: (1) establishes the Office “as an office of the Senate,” headed by the Senate Legal Counsel, with a Deputy Senate Legal Counsel; (2) has both appointed by the President pro tempore “from among recommendations submitted by the majority and minority leaders of the Senate … without regard to political affiliation and solely on the basis of fitness to perform the duties of the position”; (3) makes an appointment effective “upon approval by resolution of the Senate,” for a term that expires at the end of the Congress following the one in which the appointment is made, and lets the Senate remove either by resolution. Subsection (b), on page 1876, has the Counsel select the Assistant Senate Legal Counsels and other staff.")
_e78(702, [54], "Section 702: the Office is accountable to the Joint Leadership Group",
     "At the top of page 1877, section 702, “Accountability of Office”: “(a) The Office shall be directly accountable to the Joint Leadership Group in the performance of the duties of the Office.” Subsection (b) names its members: the President pro tempore (or the Deputy President pro tempore), the majority and minority leaders, and the chairman and ranking minority member of the Committee on the Judiciary and of the committee with jurisdiction over the contingent fund of the Senate; (c) has the Secretary of the Senate assist it.")
_e78(703, [54], "Section 703: what directs the Counsel to defend, to sue, to intervene or appear, or to seek immunity",
     "In the middle of page 1877, section 703, “Requirements for authorizing representation activity”: (a) the Counsel defends the Senate or a committee, subcommittee, Member, officer, or employee under section 704 “only when directed to do so by two-thirds of the Members of the Joint Leadership Group or by the adoption of a resolution by the Senate”; (b) brings a civil action to enforce a subpena under section 705 only when directed by a Senate resolution; (c) intervenes or appears as amicus curiae under section 706 only when directed by a Senate resolution; (d) serves as representative in seeking an immunity order under section 707 of the Senate by a majority vote, or of a committee or subcommittee “when directed to do so by an affirmative vote of two-thirds of the members of the full committee” (paragraph (2)); (e) the Office makes no recommendation on such a resolution.")
_e78(704, [54, 55], "Section 704: defending the Senate, its committees, Members, officers, and employees",
     "Section 704 begins at the foot of page 1877: when directed under section 703(a), the Counsel shall “(1) defend the Senate, a committee, subcommittee, Member, officer, or employee of the Senate in any civil action pending in any court of the United States or of a State or political subdivision thereof, in which … there is placed in issue the validity of any proceeding of, or action, including issuance of any subpena or order, taken by” them in their official capacity; at the top of page 1878, “(2) defend … in any proceeding with respect to any subpena or order directed to” them in their official capacity. Subsection (b): representation of a Member, officer, or employee “shall be undertaken by the Counsel only upon the consent of such Member, officer, or employee.”")
_e78(705, [55, 56, 57], "Section 705: civil actions to enforce Senate subpenas; the new 28 U.S.C. 1364",
     "Section 705, “Instituting a civil action to enforce a subpena,” begins in the upper half of page 1878: (a) the Counsel brings the civil action when directed under section 703(b); (c) “It shall not be in order in the Senate to consider a resolution to direct the Counsel to bring a civil action … in the name of a committee or subcommittee unless — (1) such resolution is reported by a majority of the members voting, a majority being present, of such committee,” and (2) the committee's report states the procedure followed, the extent of compliance, any objections or privileges raised, and the comparative effectiveness of a civil action, a criminal contempt certification, and a contempt proceeding before the Senate. On page 1879, subsection (f)(1) adds to title 28 of the U.S. Code a new section 1364, “Senate actions,” giving the District Court for the District of Columbia jurisdiction over such actions; it ends at the top of page 1880, where subsection (g) keeps the President pro tempore's discretion to certify contempts under 2 U.S.C. 194.")
_e78(706, [57], "Section 706: intervention or appearance as amicus curiae",
     "In the middle of page 1880, section 706, “Intervention or appearance”: (a) when directed under section 703(c), the Counsel “shall intervene or appear as amicus curiae in the name of the Senate, or in the name of an officer, committee, subcommittee, or chairman of a committee or subcommittee of the Senate in any legal action or proceeding … in which the powers and responsibilities of Congress under the Constitution of the United States are placed in issue. The Counsel shall be authorized to intervene only if standing to intervene exists under section 2 of article III of the Constitution of the United States.” (b) The Counsel notifies the Joint Leadership Group of cases where intervention would be in the Senate's interest, and the notice is published in the Record; (c) limits any intervention or appearance to issues relating to the powers and responsibilities of Congress.")
_e78(707, [57], "Section 707: immunity proceedings",
     "Near the foot of page 1880, section 707, “Immunity proceedings”: “When directed to do so pursuant to section 703(d), the Counsel shall serve as the duly authorized representative of the Senate or a committee or subcommittee of the Senate in requesting a United States district court to issue an order granting immunity pursuant to section 201(a) of the Organized Crime Control Act of 1970 (18 U.S.C. 6005).”")
_e78(708, [57, 58], "Section 708: advisory and other functions",
     "Section 708, “Advisory and other functions,” begins at the foot of page 1880: “(a) The Counsel shall advise, consult, and cooperate with —” and on page 1881 the list goes on to “(5) the President pro tempore of the Senate, the Secretary of Senate, the Sergeant-at-Arms of the Senate, and the Parliamentarian of the Senate, regarding any subpena, order, or request for withdrawal of papers presented to the Senate which raises a question of the privileges of the Senate; and (6) any committee or subcommittee of the Senate in promulgating and revising their rules and procedures for the use of congressional investigative powers and with respect to questions which may arise in the course of any investigation.” Subsection (b) has the Counsel keep legal research files; (c): “The Counsel shall perform such other duties consistent with the purposes and limitations of this title as the Senate may direct.”")
_e78(710, [59], "Section 710: conflict or inconsistency",
     "In the upper half of page 1882, section 710, “Conflict or inconsistency”: (a) the Counsel “shall notify the Joint Leadership Group, and any party represented or person affected, of the existence and nature of any conflict or inconsistency”; (b) the Group recommends the action to be taken; if the recommendation is made by a two-thirds vote the Counsel follows it; if not, the notification and recommendation are published in the Congressional Record, and if the Senate does not direct otherwise within fifteen days the Counsel follows the recommendation; (c) how the fifteen days are counted; (d) the Senate “may by resolution authorize the reimbursement of any Member, officer, or employee of the Senate who is not represented by the Counsel for fees and costs, including attorneys' fees, reasonably incurred in obtaining representation.”")
_e78(711, [59, 60], "Section 711: procedure for considering resolutions to direct the Counsel",
     "Section 711, “Procedure for consideration of resolutions to direct the Counsel,” begins at the foot of page 1882: such a resolution is not referred to a committee (except under section 705(c)), and the motion to proceed to it is highly privileged and not debatable. “(2) With respect to a resolution pursuant to section 703(a), the following rules apply: (A) … debate thereon shall be limited to not more than ten hours,” equally divided; it continues at the top of page 1883 (no amendment, no motion to recommit; motions to postpone and appeals decided without debate).")
_e78(712, [60], "Section 712: the Attorney General relieved of responsibility; notice of decisions not to appeal",
     "In the middle of page 1883, section 712, “Attorney General relieved of responsibility”: (a) once the Counsel undertakes a representation under section 704(a), the Attorney General is relieved of it. “(b) The Attorney General shall notify the Counsel with respect to any proceeding in which the United States is a party of any determination by the Attorney General or Solicitor General not to appeal any court decision affecting the constitutionality of an Act or joint resolution of Congress within such time as will enable the Senate to direct the Counsel to intervene as a party in such proceeding pursuant to section 706.”")
_e78(713, [60, 61], "Section 713: procedural provisions (intervention of right)",
     "At the foot of page 1883, section 713, “Procedural provisions”: “(a) Permission to intervene as a party or to appear as amicus curiae under section 706 of this title shall be of right and may be denied by a court only upon an express finding that such intervention or appearance is untimely and would significantly delay the pending action or that standing to intervene has not been established” (continued at the top of page 1884) “under section 2 of article III of the Constitution of the United States.”")

# Title VII as a whole (intro: "created by Title VII of the Ethics in Government Act of 1978"; text_links)
DOCS["ethics78-title7"] = dict(url=f"{GOV}/content/pkg/STATUTE-92/pdf/STATUTE-92-Pg1824.pdf", pdf_pages=list(range(52, 63)), shown=list(range(1875, 1886)),
    h="Ethics in Government Act of 1978, Title VII (92 Stat. 1875–85)", title="Title VII of the Ethics in Government Act of 1978: Senate Legal Counsel",
    sub="Pub. L. 95-521, October 26, 1978 · Statutes at Large, vol. 92, pages 1875–1885",
    cap=[f"Statutes at Large, vol. 92, page {p}" for p in range(1875, 1886)],
    notes_before=[dict(w=False, t="Riddick's text names Title VII of the Act, which created the Office of Senate Legal Counsel; the whole title is shown here, as enacted. The footnotes link each section Riddick's cites, and its place in the U.S. Code (2 U.S.C. 288 and following), separately.")],
    where="“TITLE VII—SENATE LEGAL COUNSEL” begins in the lower part of page 1875 with section 701, which establishes the Office of Senate Legal Counsel “as an office of the Senate.” The title runs through section 717 (effective date) on page 1885; the top of page 1875 is the end of Title VI.",
    checks=[dict(ok=True, t="Cut from the Statutes at Large on govinfo.gov: pages 1875–1885 of volume 92 (PDF pages 52–62 of Public Law 95-521, which starts on page 1824)."),
            dict(ok=True, t="Page numbers 1875–1885 confirmed on the scan.")],
    links=[dict(t="The whole Act on govinfo.gov", href=f"{GOV}/app/details/STATUTE-92/STATUTE-92-Pg1824")],
    copy="Ethics in Government Act of 1978, Pub. L. No. 95-521, tit. VII, 92 Stat. 1824, 1875–85", save="Ethics-Act-1978-Title-VII-92-Stat-1875.pdf", sort="1978a")

# 2 U.S.C. 288-288l (1994 Code, title 2 chapter 9D "Office of Senate Legal Counsel"); granules overlap pages, so each
# entry keeps only the pages its section is on.
_T2C9D = "USCODE-1994-title2-chap9D-sec"
_N288 = "Riddick's cites this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov; it is the same as the Ethics Act section Riddick's cites with it."


def _u288(sec, keep, heading, page, where, cap=None):
    USC[("2", sec)] = dict(granules=[(_T2C9D + sec, keep)], granule=_T2C9D + sec, heading=heading, code_page=page,
        copy=f"2 U.S.C. § {sec} (1994)", save=f"2-USC-{sec}-1994.pdf", where=where, note=_N288, **({"cap": cap} if cap else {}))


_u288("288", [1, 2], "Office of Senate Legal Counsel", 218,
      "Section 288, “Office of Senate Legal Counsel,” begins in the left-hand column of page 218, below the end of the chapter's table of sections (the heading of chapter 9D, “Office of Senate Legal Counsel,” is at the foot of page 217): (a) establishes the Office and the Counsel and Deputy Counsel, appointed by the President pro tempore on the recommendations of the majority and minority leaders and approved by resolution of the Senate; (b) the Assistant Senate Legal Counsels and other staff. The section's notes (its source, Pub. L. 95-521, title VII, § 701, and the Act's short title) run on to page 219.")
USC[("2", "288_seq")] = dict(granules=[("USCODE-1994-title2-chap9D", None)],
    granule="USCODE-1994-title2-chap9D", heading="Office of Senate Legal Counsel (chapter 9D)", code_page=217, sec_label="§ 288 et seq.",
    copy="2 U.S.C. § 288 et seq. (1994)", save="2-USC-288-et-seq-1994.pdf",
    note="Riddick's cites the law on the Office by its place in the U.S. Code, “2 U.S.C. § 288, et seq.” (“and following”). This is the whole of chapter 9D of title 2, “Office of Senate Legal Counsel” (sections 288 to 288n, pages 217–223), in the 1994 edition of the Code, the closest edition on govinfo.gov.",
    where="Chapter 9D, “Office of Senate Legal Counsel,” begins in the right-hand column of page 217 with its table of sections; section 288, “Office of Senate Legal Counsel,” begins on page 218. Sections 288a–288l follow (the Joint Leadership Group, the requirements for authorizing representation, defense, subpena enforcement, intervention, immunity, advisory functions, conflicts, procedure, the Attorney General, procedural provisions), and sections 288m–288n (added after 1978) end on page 223. The other sections on pages 217 and 223 belong to other chapters.")
_u288("288a", [1], "Senate Joint Leadership Group", 219,
      "In the left-hand column of page 219, section 288a, “Senate Joint Leadership Group”: “(a) The Office shall be directly accountable to the Joint Leadership Group in the performance of the duties of the Office,” and (b) its members.")
_u288("288b", [1], "Requirements for authorizing representation activity", 219,
      "In the lower half of the left-hand column of page 219, section 288b, “Requirements for authorizing representation activity”: (a) defense under section 288c only when directed by two-thirds of the Joint Leadership Group or by Senate resolution; (b) civil actions to enforce subpenas under section 288d only when directed by Senate resolution; (c) intervention or amicus appearance under section 288e only when directed by Senate resolution; (d)(2) representation of a committee or subcommittee in immunity proceedings when directed by two-thirds of the members of the full committee. Its subsection (e) is at the top of the right-hand column.")
_u288("288c", [1, 2], "Defending the Senate, committee, subcommittee, Member, officer, or employee of the Senate", 219,
      "Section 288c begins in the right-hand column of page 219: (a) when directed under section 288b(a), the Counsel shall “(1) defend the Senate, a committee, subcommittee, Member, officer, or employee of the Senate in any civil action pending in any court of the United States or of a State or political subdivision thereof” in which the validity of their official proceedings or actions is placed in issue, and “(2) defend … in any proceeding with respect to any subpena or order directed to” them in their official capacity; (b) representation of a Member, officer, or employee only upon that person's consent. Its source note is at the top of page 220.")
_u288("288d", [1], "Enforcement of Senate subpena or order", 220,
      "Section 288d, “Enforcement of Senate subpena or order,” fills the left-hand column of page 220: (a) the civil action under section 1365 of title 28; (b) the directive as the committee's authorization; (c) the requirements for a resolution to direct an action in the name of a committee or subcommittee (reported by a majority of those voting, a majority being present, with a report on the procedure followed, the extent of compliance, the objections or privileges raised, and the comparative effectiveness of the remedies); (d) the rulemaking clause; (e) the report not receivable in court.")
_u288("288e", [1, 2], "Intervention or appearance", 220,
      "Section 288e, “Intervention or appearance,” begins in the right-hand column of page 220: (a) when directed under section 288b(c), the Counsel “shall intervene or appear as amicus curiae in the name of the Senate, or in the name of an officer, committee, subcommittee, or chairman of a committee or subcommittee of the Senate in any legal action or proceeding pending in any court of the United States or of a State or political subdivision thereof in which the powers and responsibilities of Congress under the Constitution of the United States are placed in issue,” and only if standing to intervene exists under section 2 of article III; (b) notice to the Joint Leadership Group; (c) the limit to issues relating to the powers and responsibilities of Congress. Its source note is at the top of page 221.")
_u288("288f", [1], "Immunity proceedings", 221,
      "At the top of the left-hand column of page 221, section 288f, “Immunity proceedings”: when directed under section 288b(d), the Counsel represents the Senate or a committee or subcommittee “in requesting a United States district court to issue an order granting immunity pursuant to section 6005 of title 18.”")
_u288("288g", [1], "Advisory and other functions", 221,
      "Section 288g, “Advisory and other functions,” in the left-hand column of page 221 and the top of the right-hand column: (a) the Counsel advises, consults, and cooperates with, among others, “(5) the President pro tempore of the Senate, the Secretary of Senate, the Sergeant at Arms of the Senate, and the Parliamentarian of the Senate, regarding any subpena, order, or request for withdrawal of papers presented to the Senate which raises a question of the privileges of the Senate,” and “(6) any committee or subcommittee of the Senate in promulgating and revising their rules and procedures for the use of congressional investigative powers”; (b) legal research files; (c) “Miscellaneous duties”: “The Counsel shall perform such other duties consistent with the purposes and limitations of this chapter as the Senate may direct.”")
_u288("288i", [1, 2], "Conflict or inconsistency", 221,
      "Section 288i, “Conflict or inconsistency,” begins in the lower part of the right-hand column of page 221: (a) notice to the Joint Leadership Group and the parties of any conflict or inconsistency; (b) the Group's recommendation, followed if made by a two-thirds vote, otherwise published in the Congressional Record and followed unless the Senate directs otherwise within fifteen days; (c) counting the fifteen days; (d) reimbursement by Senate resolution of the fees and costs of a Member, officer, or employee not represented by the Counsel. It ends on page 222.")
_u288("288j", [1], "Consideration of resolutions to direct Counsel", 222,
      "Section 288j, “Consideration of resolutions to direct Counsel,” in the left-hand column of page 222: (a)(1) such a resolution is not referred to committee and the motion to proceed is highly privileged and not debatable; “(2) With respect to a resolution pursuant to section 288b(a) of this title,” debate is limited to not more than ten hours, equally divided, with no amendment or motion to recommit.")
_u288("288k", [1], "Attorney General relieved of responsibility", 222,
      "Section 288k, in the right-hand column of page 222: (a) the Attorney General relieved of a representation the Counsel undertakes; “(b) Notification of Counsel of determination by Attorney General or Solicitor General not to appeal court decision affecting constitutionality of Federal statute”: the Attorney General shall notify the Counsel of any such determination in a case in which the United States is a party, in time for the Senate to direct the Counsel to intervene under section 288e.")
_u288("288l", [1, 2], "Procedural provisions", 222,
      "Section 288l, “Procedural provisions,” begins at the foot of the right-hand column of page 222: “(a) Intervention or appearance as amicus curiae as of right; standing … Permission to intervene as a party or to appear as amicus curiae under section 288e of this title shall be of right and may be denied by a court only upon an express finding that such intervention or appearance is untimely and would significantly delay the pending action or that standing to intervene has not been established under section 2 of article III of the Constitution of the United States.” It continues on page 223 with (b) and (c).")
# 18 U.S.C. 6005 (text: "18 U.S.C. § 6005 provides that a committee ... may request an immunity order")
USC[("18", "6005")] = dict(granule="USCODE-1994-title18-partV-chap601-sec6005", heading="Congressional proceedings (immunity of witnesses)", code_page=664,
    copy="18 U.S.C. § 6005 (1994)", save="18-USC-6005-1994.pdf",
    note="Riddick's describes this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.",
    where="Section 6005, “Congressional proceedings,” begins at the foot of the right-hand column of page 664 and continues at the top of page 665: (a) on the request of an authorized representative of either House or of a committee or subcommittee, a United States district court shall issue an order requiring an individual called to testify to give testimony, under the immunity of section 6002; (b) for a committee or subcommittee the request must have been “approved by an affirmative vote of two-thirds of the members of the full committee,” and the Attorney General must have been served with notice “ten days or more prior to the day on which the request for such an order was made”; (c) on the Attorney General's application the court defers the order for up to twenty days.")
# text "certification to the United States attorney and a prosecution for criminal contempt of Congress under 2 U.S.C.
# §§ 192, 194" (both sections are on Code page 203; § 194's notes end on p. 204)
USC[("2", "192_194")] = dict(granules=[("USCODE-1994-title2-chap6-sec194", [1, 2])], granule="USCODE-1994-title2-chap6-sec192",
    heading="Refusal of witness to testify; certification of failure to testify", code_page=203, sec_label="§§ 192, 194",
    copy="2 U.S.C. §§ 192, 194 (1994)", save="2-USC-192-194-1994.pdf",
    note="Riddick's refers to these sections as they stood in 1992. This is their text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.",
    where="Section 192, “Refusal of witness to testify or produce papers,” starts in the first column of page 203: a witness summoned by either House or a committee who “willfully makes default, or who, having appeared, refuses to answer any question pertinent to the question under inquiry, shall be deemed guilty of a misdemeanor.” Section 194, “Certification of failure to testify or produce; grand jury action,” starts in the second column: the President of the Senate or the Speaker certifies the statement of facts “to the appropriate United States attorney, whose duty it shall be to bring the matter before the grand jury for its action.” Its notes run on to the top of page 204.")
# 28 U.S.C. 1365 (fns 29, 33): title 28 is not in govinfo.gov's 1994 Code (titles 7, 28, 34, 39 are missing there); the
# 1995 edition's granule (one page, Code p. 318). Added as § 1364 by the Ethics Act, renumbered § 1365 in 1986.
USC[("28", "1365")] = dict(granule="USCODE-1995-title28-partIV-chap85-sec1365", heading="Senate actions", code_page=318, edition="1995",
    copy="28 U.S.C. § 1365 (1994 & Supp. I 1995)", save="28-USC-1365-1995.pdf",
    note="Riddick's cites this section as it stood in 1992. govinfo.gov's 1994 edition of the U.S. Code does not have title 28, so this is its text in the 1995 edition, the closest edition there. The Ethics Act added it as section 1364 (section 705(f)(1), 92 Stat. 1879); it was renumbered section 1365 in 1986 (Pub. L. 99-336), as the source note says, so Riddick's 1992 number is the right one.",
    where="Section 1365, “Senate actions,” fills the left-hand column of page 318 and the top of the right-hand column: “(a) The United States District Court for the District of Columbia shall have original jurisdiction, without regard to the amount in controversy, over any civil action brought by the Senate or any authorized committee or subcommittee of the Senate to enforce, to secure a declaratory judgment concerning the validity of, or to prevent a threatened refusal or failure to comply with, any subpena or order issued by the Senate … to any entity acting or purporting to act under color or authority of State law or to any natural person …. This section shall not apply to an action to enforce … any subpena or order issued to an officer or employee of the Federal Government acting within his official capacity.” Then (b) the court's order and contempt, (d) to (f), and the source note.")

# fn 36: Pub. L. 96-132, § 21(a)(2), 93 Stat. 1040, 1049-50 and Pub. L. 101-515, § 202(a), 104 Stat. 2101, 2116-17
STAT[("93", "1040")] = dict(granule="STATUTE-93-Pg1040", pdf_pages=[10, 11], shown_pages=[1049, 1050], pdf_page=10, shown_page=1049,
    act="Department of Justice Appropriation Authorization Act, Fiscal Year 1980", law="Pub. L. 96-132", first_page=1040, section="21(a)(2)",
    subject="Section 21(a)(2): the Attorney General reports to Congress when the Department will not defend a law as constitutional",
    where="Section 21 begins near the foot of page 1049: “(a) The Attorney General shall, during the fiscal year for which appropriations are authorized by this Act, transmit a report to each House of the Congress in any case in which the Attorney General— (1) establishes a policy to refrain from the enforcement of any provision of law enacted by the Congress … because of the position of the Department of Justice that such provision of law is not constitutional; or” and at the top of page 1050 “(2) determines that the Department of Justice will contest, or will refrain from defending, any provision of law enacted by the Congress in any proceeding before any court of the United States, or in any administrative or other proceeding, because of the position of the Department of Justice that such provision of law is not constitutional”. Public Law 96-132 (November 30, 1979) begins on page 1040.",
    copy="Department of Justice Appropriation Authorization Act, Fiscal Year 1980, Pub. L. No. 96-132, § 21(a)(2), 93 Stat. 1040, 1049–50")
STAT[("104", "2101")] = dict(granule="STATUTE-104-Pg2101", pdf_pages=[16, 17], shown_pages=[2116, 2117], pdf_page=16, shown_page=2116,
    act="Departments of Commerce, Justice, and State, the Judiciary, and Related Agencies Appropriations Act, 1991", law="Pub. L. 101-515", first_page=2101, section="202(a)",
    subject="Section 202(a): the authorities of the 1980 Department of Justice authorization act remain in effect",
    where="At the foot of page 2116: “Sec. 202. (a) Subject to subsection (b) of this section, authorities contained in Public Law 96-132, ‘The Department of Justice Appropriation Authorization Act, Fiscal Year 1980’, shall remain in effect until the termination date of this Act or until the effective date of a” (top of page 2117) “Department of Justice Appropriation Authorization Act, whichever is earlier.” So the 1980 Act's reporting requirement in section 21(a)(2) stayed in effect. Public Law 101-515 (November 5, 1990) begins on page 2101.",
    copy="Departments of Commerce, Justice, and State, the Judiciary, and Related Agencies Appropriations Act, 1991, Pub. L. No. 101-515, § 202(a), 104 Stat. 2101, 2116–17")

# The Constitution (text mentions), from the 1995 Senate Manual (SMAN-104-pg889 = pp. 889-905; SMAN-104-pg907 = amendments)
DOCS["const-art1-s6c1"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[6], shown=[894],
    h="Constitution of the United States, Article I, Section 6, Clause 1", title="Article I, Section 6: compensation of Senators and Representatives; the Speech or Debate Clause",
    sub="As printed in the Senate Manual, 1995 edition, page 894", cap=["Senate Manual (1995), page 894"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="In the middle of the page, Senate Manual section 761.20: “SECTION 6. 1 The Senators and Representatives shall receive a Compensation for their Services, to be ascertained by Law, and paid out of the Treasury of the United States. They shall in all Cases, except Treason, Felony and Breach of the Peace, be privileged from Arrest during their Attendance at the Session of their respective Houses, and in going to and returning from the same; and for any Speech or Debate in either House, they shall not be questioned in any other Place.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 894 and the text of section 6, clause 1 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 6, cl. 1", save="US-Constitution-art-I-sec-6-cl-1.pdf", sort="0001-6-1")
# Article I, section 7, clause 1 is named, not quoted, here: Revenue's entry with a note that says no more than that
DOCS["const-art1-s7c1-named"] = dict(DOCS["const-art1-s7c1"], notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")])
DOCS["const-art3-s2"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[12, 13], shown=[900, 901],
    h="Constitution of the United States, Article III, Section 2", title="Article III, Section 2: the judicial power extends to “Cases” and “Controversies”",
    sub="As printed in the Senate Manual, 1995 edition, pages 900–901", cap=["Senate Manual (1995), page 900", "Senate Manual (1995), page 901"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. Riddick's quotes the Ethics Act's words “standing to intervene exists under section 2 of article III”: standing comes from the section's limit of the judicial power to “Cases” and “Controversies.”")],
    where="At the foot of page 900, Senate Manual section 763.2: “SECTION 2. 1 The judicial Power shall extend to all Cases, in Law and Equity, arising under this Constitution, the Laws of the United States, and Treaties made, or which shall be made, under their Authority;—to all Cases affecting Ambassadors …” continuing at the top of page 901 with the Controversies, then clauses 2 and 3 (sections 763.3–763.4).",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page numbers 900 and 901 and the text of section 2 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. III, § 2", save="US-Constitution-art-III-sec-2.pdf", sort="0003-2")
DOCS["const-amdt1"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg907.pdf", pdf_pages=[1], shown=[907],
    h="Constitution of the United States, Amendment I", title="The First Amendment: religion, speech, press, assembly, petition",
    sub="As printed in the Senate Manual, 1995 edition, page 907", cap=["Senate Manual (1995), page 907"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="In the upper half of the page, Senate Manual section 771, “AMENDMENT [I]”: “Congress shall make no law respecting an establishment of religion, or prohibiting the free exercise thereof; or abridging the freedom of speech, or of the press; or the right of the people peaceably to assemble, and to petition the Government for a redress of grievances.” The opening words are the establishment clause Riddick's mentions.",
    checks=[dict(ok=True, t="Cut from the amendments to the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 907 and after)."),
            dict(ok=True, t="Page number 907 and the text of the First Amendment confirmed on the scan.")],
    links=[dict(t="The amendments in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg907")],
    copy="U.S. Const. amend. I", save="US-Constitution-amendment-I.pdf", sort="0100-01")

# Supreme Court decisions (per-case granules USREPORTS-<vol>-<page>); Riddick's cites four of them by the Supreme Court
# Reporter (S.Ct., a private West series that govinfo.gov does not have): the same decisions in the official U.S. Reports.


def _usr(key, vol, page, pdfs, shown, h, title, sub, where, copy, sort, notes=None, checks_extra=""):
    DOCS[key] = dict(url=f"{_USR}/USREPORTS-{vol}/pdf/USREPORTS-{vol}-{page}.pdf", pdf_pages=pdfs, shown=shown, h=h, title=title, sub=sub,
        cap=[f"United States Reports, vol. {vol}, page {p}" for p in shown], notes_before=notes or [], where=where,
        checks=[dict(ok=True, t=f"Cut from the United States Reports on govinfo.gov: the decision at {vol} U.S. {page}, page{'s' if len(shown) > 1 else ''} {' and '.join(map(str, shown))}." + checks_extra),
                dict(ok=True, t=f"Page number{'s' if len(shown) > 1 else ''} and the decision date confirmed on the scan.")],
        links=[dict(t="The whole decision on govinfo.gov", href=f"{GOV}/app/details/USREPORTS-{vol}/USREPORTS-{vol}-{page}")],
        copy=copy, save=f"{h.split(',')[0].replace(' ', '-').replace('.', '')}-{vol}-US-{page}.pdf", sort=sort)


_SCT = "Riddick's cites this decision by the Supreme Court Reporter (“{c}”), a private series that govinfo.gov does not have. The same decision is printed in the official United States Reports at {u}, shown here."
_usr("usrep-443-111", 443, 111, [1], [111], "Hutchinson v. Proxmire, 443 U.S. 111 (1979)", "Hutchinson v. Proxmire: the Speech or Debate Clause and a Senator's press release and newsletters (June 26, 1979)",
     "United States Reports, vol. 443, page 111 · decided June 26, 1979",
     "The decision's first page: “Hutchinson v. Proxmire et al. Certiorari to the United States Court of Appeals for the Seventh Circuit. No. 78-680. Argued April 17, 1979—Decided June 26, 1979,” and the start of the syllabus: the respondent United States Senator's “Golden Fleece of the Month Award” and the scientist's suit for defamation.",
     "Hutchinson v. Proxmire, 443 U.S. 111 (1979)", "1979b",
     notes=[dict(w=False, t="Riddick's cites the decision by its first page; it runs to page 136. Shown is that first page, with the case's heading and the start of the syllabus.")])
_usr("usrep-487-654", 487, 654, [1, 6], [654, 659], "Morrison v. Olson, 487 U.S. 654 (1988)", "Morrison v. Olson: the independent counsel law upheld (June 29, 1988)",
     "United States Reports, vol. 487, pages 654 and 659 · decided June 29, 1988",
     "Page 654: “Morrison, Independent Counsel v. Olson et al. Appeal from the United States Court of Appeals for the District of Columbia Circuit. No. 87-1279. Argued April 26, 1988—Decided June 29, 1988. This case presents the question of the constitutionality of the independent counsel provisions of the Ethics in Government Act of 1978.” Page 659, in the list of counsel: “Michael Davidson argued the cause for the United States Senate as amicus curiae in support of appellant. With him on the brief were Ken U. Benjamin, Jr., and Morgan J. Frankel.”",
     "Morrison v. Olson, 487 U.S. 654 (1988)", "1988c",
     notes=[dict(w=False, t="Riddick's cites the decision by its first page. Shown are that page and page 659, where the counsel are listed, with the Senate Legal Counsel arguing for the Senate as amicus curiae.")])
_usr("usrep-497-547", 497, 547, [1, 5], [547, 551], "Metro Broadcasting, Inc. v. FCC, 497 U.S. 547 (1990)", "Metro Broadcasting, Inc. v. Federal Communications Commission: minority preference policies upheld (June 27, 1990)",
     "United States Reports, vol. 497, pages 547 and 551 · decided June 27, 1990",
     "Page 547: “Metro Broadcasting, Inc. v. Federal Communications Commission et al. Certiorari to the United States Court of Appeals for the District of Columbia Circuit. No. 89-453. Argued March 28, 1990—Decided June 27, 1990.” Page 551, in the list of amicus briefs: a brief for the “United States Senate by Michael Davidson, Ken U. Benjamin, Jr., and Morgan J. Frankel.”",
     "Metro Broadcasting, Inc. v. FCC, 497 U.S. 547 (1990)", "1990b",
     notes=[dict(w=False, t=_SCT.format(c="110 S.Ct. 2997 (1990)", u="497 U.S. 547") + " Shown are its first page and page 551, which lists the Senate's amicus brief.")])
_usr("usrep-490-153", 490, 153, [1, 3], [153, 155], "American Foreign Service Assn. v. Garfinkel, 490 U.S. 153 (1989)", "American Foreign Service Association v. Garfinkel: the case sent back without a decision on the constitutional question (April 18, 1989)",
     "United States Reports, vol. 490, pages 153 and 155 · decided April 18, 1989",
     "Page 153: “American Foreign Service Association et al. v. Garfinkel, Director, Information Security Oversight Office, et al. Appeal from the United States District Court for the District of Columbia. No. 87-2127. Argued March 20, 1989—Decided April 18, 1989.” Page 155: “Briefs of amici curiae were filed for the United States Senate by Michael Davidson, Ken U. Benjamin, Jr., and Morgan J. Frankel,” and the per curiam opinion begins.",
     "American Foreign Serv. Ass'n v. Garfinkel, 490 U.S. 153 (1989) (per curiam)", "1989b",
     notes=[dict(w=False, t=_SCT.format(c="109 S.Ct. 1693 (1989)", u="490 U.S. 153") + " Shown are its first page and page 155, with the Senate's amicus brief.")])
_usr("usrep-478-714", 478, 714, [1, 3], [714, 716], "Bowsher v. Synar, 478 U.S. 714 (1986)", "Bowsher v. Synar: the Comptroller General's role under the Gramm-Rudman-Hollings Act (July 7, 1986)",
     "United States Reports, vol. 478, pages 714 and 716 · decided July 7, 1986",
     "Page 714: “Bowsher, Comptroller General of the United States v. Synar, Member of Congress, et al. Appeal from the United States District Court for the District of Columbia. No. 85-1377. Argued April 23, 1986—Decided July 7, 1986,” together with No. 85-1378, United States Senate v. Synar; the syllabus begins with the Balanced Budget and Emergency Deficit Control Act of 1985. Page 716, in the list of counsel: “Michael Davidson argued the cause for appellant in No. 85-1378. With him on the briefs were Ken U. Benjamin, Jr., and Morgan J. Frankel.”",
     "Bowsher v. Synar, 478 U.S. 714 (1986)", "1986b",
     notes=[dict(w=False, t="Riddick's cites the decision by its first page. Shown are that page and page 716, where the Senate Legal Counsel is listed arguing for the Senate (No. 85-1378, decided with this case).")])
_usr("usrep-488-361", 488, 361, [1, 2], [361, 362], "Mistretta v. United States, 488 U.S. 361 (1989)", "Mistretta v. United States: the Sentencing Commission upheld (January 18, 1989)",
     "United States Reports, vol. 488, pages 361 and 362 · decided January 18, 1989",
     "Page 361: “Mistretta v. United States. Certiorari before judgment to the United States Court of Appeals for the Eighth Circuit. No. 87-7028. Argued October 5, 1988—Decided January 18, 1989,” and the syllabus on the Sentencing Reform Act of 1984 and the United States Sentencing Commission. Page 362: “Briefs of amici curiae were filed for the United States Senate by Michael Davidson, Ken U. Benjamin, Jr., and Morgan J. Frankel.”",
     "Mistretta v. United States, 488 U.S. 361 (1989)", "1989a",
     notes=[dict(w=False, t=_SCT.format(c="109 S.Ct. 647 (1989)", u="488 U.S. 361") + " Shown are its first page and page 362, with the Senate's amicus brief.")])
_usr("usrep-496-310", 496, 310, [1, 2], [310, 311], "United States v. Eichman, 496 U.S. 310 (1990)", "United States v. Eichman: the Flag Protection Act of 1989 (June 11, 1990)",
     "United States Reports, vol. 496, pages 310 and 311 · decided June 11, 1990",
     "Page 310: “United States v. Eichman et al. Appeal from the District Court for the District of Columbia. No. 89-1433. Argued May 14, 1990—Decided June 11, 1990,” and the syllabus: after Texas v. Johnson, “Congress passed the Flag Protection Act of 1989.” At the foot of page 311, a brief of amicus curiae for the United States “Senate by Michael Davidson, Ken U. Benjamin, Jr., and Morgan J. Frankel.”",
     "United States v. Eichman, 496 U.S. 310 (1990)", "1990a",
     notes=[dict(w=False, t=_SCT.format(c="110 S.Ct. 2404 (1990)", u="496 U.S. 310") + " Shown are its first page and page 311, which lists the Senate's amicus brief.")])
_usr("usrep-479-361", 479, 361, [1, 2], [361, 362], "Burke v. Barnes, 479 U.S. 361 (1987)", "Burke v. Barnes: the pocket veto case vacated as moot (January 14, 1987)",
     "United States Reports, vol. 479, pages 361 and 362 · decided January 14, 1987",
     "Page 361: “Burke, Acting Archivist of the United States, et al. v. Barnes et al. Certiorari to the United States Court of Appeals for the District of Columbia Circuit. No. 85-781. Argued November 4, 1986—Decided January 14, 1987.” Page 362: “Morgan J. Frankel argued the cause for respondents. With him on the brief for respondents Barnes et al. were Michael Davidson …,” and the opinion notes that the Senate and the House leadership “intervened in support of the plaintiffs and are also respondents here.”",
     "Burke v. Barnes, 479 U.S. 361 (1987)", "1987a",
     notes=[dict(w=False, t="Riddick's cites the court of appeals' decision, Barnes v. Kline, “vacated as moot sub nom. Burke v. Barnes.” Shown are the Supreme Court's first page and page 362, where the Senate Legal Counsel is listed arguing for the respondents.")])


# orders of the Supreme Court (certiorari denied etc.): printed only inside the whole volumes, so cut from them
def _uso(key, vol, pdf, page, date, h, title, entry, copy, sort, notes):
    DOCS[key] = dict(url=f"{_USR}/USREPORTS-{vol}/pdf/USREPORTS-{vol}.pdf", pdf_pages=[pdf], shown=[page], h=h, title=title,
        sub=f"United States Reports, vol. {vol}, page {page} (orders) · {date}", cap=[f"United States Reports, vol. {vol}, page {page}"],
        notes_before=[dict(w=False, t=notes + f" govinfo.gov files these orders only inside the whole volume, so this page was cut from the volume's PDF (page {pdf} of it).")],
        where=entry,
        checks=[dict(ok=True, t=f"Cut from the United States Reports on govinfo.gov: vol. {vol}, PDF page {pdf} of the whole volume."),
                dict(ok=True, t=f"Page number {page}, the date {date} and the case's entry read on the scan.")],
        links=[dict(t=f"Volume {vol} of the United States Reports on govinfo.gov", href=f"{GOV}/app/details/USREPORTS-{vol}")],
        copy=copy, save=f"{vol}-US-{page}-order.pdf", sort=sort)


_uso("usrep-474-1005", 474, 879, 1005, "December 2, 1985", "McSurely v. McClellan, cert. denied, 474 U.S. 1005 (1985)", "The Supreme Court denies certiorari in McSurely v. McClellan (December 2, 1985)",
     "Among the certiorari denials of December 2, 1985: “No. 85-241. McSurely et al. v. McClellan et al.; and No. 85-420. Brick v. McSurely et al. C. A. D. C. Cir. Certiorari denied. Reported below: 243 U. S. App. D. C. 270, 753 F. 2d 88.”",
     "McSurely v. McClellan, 753 F.2d 88 (D.C. Cir.), cert. denied, 474 U.S. 1005 (1985)", "1985c",
     "Riddick's cites the court of appeals' decision (753 F.2d 88, not on govinfo.gov) and the Supreme Court's denial of certiorari, an order with no opinion.")
_uso("usrep-469-1106", 469, 1048, 1106, "January 7, 1985", "Moore v. U.S. House of Representatives, cert. denied, 469 U.S. 1106 (1985)", "The Supreme Court denies certiorari in Moore v. United States House of Representatives (January 7, 1985)",
     "Among the certiorari denials of January 7, 1985: “No. 84-389. Moore, U. S. Representative, Sixth District, Louisiana, et al. v. United States House of Representatives et al. C. A. D. C. Cir. Certiorari denied. Reported below: 236 U. S. App. D. C. 115, 733 F. 2d 946.”",
     "Moore v. U.S. House of Representatives, 733 F.2d 946 (D.C. Cir. 1984), cert. denied, 469 U.S. 1106 (1985)", "1985a",
     "Riddick's cites the court of appeals' decision (733 F.2d 946, not on govinfo.gov) and the Supreme Court's denial of certiorari, an order with no opinion. The page number 1106 is read from the page's heading on the scan.")
_uso("usrep-486-1059", 486, 1027, 1059, "June 13, 1988", "Kurtz v. Baker, cert. denied, 486 U.S. 1059 (1988)", "The Supreme Court denies certiorari in Kurtz v. Baker (June 13, 1988)",
     "Among the certiorari denials of June 13, 1988: “No. 87-1581. Kurtz v. Baker, Secretary of the Treasury, et al. C. A. D. C. Cir. Certiorari denied. Justice White would grant certiorari. Reported below: 265 U. S. App. D. C. 1, 829 F. 2d 1133.”",
     "Kurtz v. Baker, 829 F.2d 1133 (D.C. Cir. 1987), cert. denied, 486 U.S. 1059 (1988)", "1988b",
     "Riddick's cites the court of appeals' decision (829 F.2d 1133, not on govinfo.gov) and the Supreme Court's denial of certiorari, an order with no opinion.")
_uso("usrep-454-1084", 454, 980, 1084, "November 30, 1981", "Cammisano v. Senate Permanent Subcommittee on Investigations, cert. denied, 454 U.S. 1084 (1981)", "The Supreme Court denies certiorari in Cammisano v. United States Senate Permanent Subcommittee on Investigations (November 30, 1981)",
     "Among the certiorari denials of November 30, 1981: “No. 81-647. Cammisano v. United States Senate Permanent Subcommittee on Investigations. C. A. D. C. Cir. Certiorari denied. Reported below: 211 U. S. App. D. C. 2, 655 F. 2d 1232.”",
     "In re Application of the U.S. Senate Permanent Subcomm. on Investigations, 655 F.2d 1232 (D.C. Cir.), cert. denied sub nom. Cammisano v. U.S. Senate Permanent Subcomm. on Investigations, 454 U.S. 1084 (1981)", "1981b",
     "Riddick's names the case as the court of appeals did, “In the Matter of the Application of the United States Senate Permanent Subcommittee on Investigations” (655 F.2d 1232, not on govinfo.gov). In the Supreme Court the petition was filed by the witness, so the order names the case “Cammisano v. United States Senate Permanent Subcommittee on Investigations”; the citation “Reported below: … 655 F. 2d 1232” shows it is the same case.")
_uso("usrep-461-911", 461, 873, 911, "May 2, 1983", "Common Cause v. Bolger, aff'd, 461 U.S. 911 (1983)", "The Supreme Court affirms Common Cause v. Bolger on appeal (May 2, 1983)",
     "Under “Affirmed on Appeal,” May 2, 1983: “No. 82-1141. Common Cause et al. v. Bolger, Postmaster General, et al. Affirmed on appeal from D. C. D. C. Justice Brennan, Justice Marshall, and Justice Stevens would note probable jurisdiction and set case for oral argument. Reported below: 574 F. Supp. 672.”",
     "Common Cause v. Bolger, 574 F. Supp. 672 (D.D.C. 1982), aff'd, 461 U.S. 911 (1983)", "1983b",
     "Riddick's cites the district court's decision (574 F. Supp. 672, not on govinfo.gov) and the Supreme Court's summary affirmance, an order with no opinion.")
_uso("usrep-488-918", 488, 848, 918, "October 19, 1988", "U.S. Army Corps of Engineers v. Ameron, Inc., cert. dismissed, 488 U.S. 918 (1988)", "The Supreme Court dismisses the writ of certiorari in United States Army Corps of Engineers v. Ameron, Inc. (October 19, 1988)",
     "Under “Dismissal Under Rule 53,” October 19, 1988: “No. 87-163. United States Army Corps of Engineers et al. v. Ameron, Inc., et al. C. A. 3d Cir. [Certiorari granted, 485 U. S. 958.] Writ of certiorari dismissed under this Court's Rule 53.”",
     "Ameron, Inc. v. U.S. Army Corps of Engineers, 809 F.2d 979 (3d Cir. 1986), cert. dismissed, 488 U.S. 918 (1988)", "1988d",
     _SCT.format(c="cert. dismissed, 109 S.Ct. 297 (1988)", u="488 U.S. 918") + " It is the order dismissing the writ of certiorari, with no opinion; the court of appeals' decision (809 F.2d 979) is not on govinfo.gov.")
_uso("usrep-488-966", 488, 896, 966, "November 28, 1988", "Humphrey v. Brady, cert. denied, 488 U.S. 966 (1988)", "The Supreme Court denies certiorari in Humphrey v. Brady (November 28, 1988)",
     "At the top of the page, among the certiorari denials of November 28, 1988: “No. 88-352. Humphrey, United States Senator, et al. v. Brady, Secretary, Department of the Treasury, et al. C. A. D. C. Cir. Certiorari denied. Reported below: 270 U. S. App. D. C. 154, 848 F. 2d 211.”",
     "Humphrey v. Baker, 848 F.2d 211 (D.C. Cir.), cert. denied sub nom. Humphrey v. Brady, 488 U.S. 966 (1988)", "1988e",
     _SCT.format(c="cert. denied, 109 S.Ct. 491 (1988)", u="488 U.S. 966") + " The court of appeals' decision (848 F.2d 211, not on govinfo.gov) was Humphrey v. Baker, Secretary of the Treasury; by the time of the Supreme Court's order Nicholas F. Brady had succeeded James A. Baker III as Secretary, so the order names the case “Humphrey … v. Brady”; “Reported below: … 848 F. 2d 211” shows it is the same case.")


# lower-court decisions and dockets: not on govinfo.gov
def _nocase(key, h, title, sub, rep, copy, sort):
    rp = {"F2": "This decision of a federal court of appeals is printed in the Federal Reporter, Second Series",
          "FS": "This decision of a federal district court is printed in the Federal Supplement",
          "FS+F2": "These decisions of a federal district court and of the court of appeals are printed in the Federal Supplement and the Federal Reporter, Second Series",
          "FRD": "This decision of a federal district court is printed in Federal Rules Decisions",
          "DKT": None}[rep]
    chk = (f"{rp}, {'private publications' if '+' in rep else 'a private publication'} that govinfo.gov does not have, and govinfo.gov's own collection of federal court opinions goes back only to about 2004, so it cannot be shown here."
           if rp else "This is an unpublished ruling of a federal district court, known only by its docket number; govinfo.gov's collection of federal court opinions goes back only to about 2004, so it cannot be shown here.")
    DOCS[key] = dict(nofile=True, h=h, title=title, sub=sub, check=chk, copy=copy, sort=sort)


_nocase("brownsville-839-f2d-155", "Brownsville Golden Age Nursing Home, Inc. v. Wells, 839 F.2d 155 (3d Cir. 1988)", "A nursing home's tort claim against a committee chairman", "U.S. Court of Appeals for the Third Circuit, 1988", "F2", "Brownsville Golden Age Nursing Home, Inc. v. Wells, 839 F.2d 155 (3d Cir. 1988)", "1988a")
_nocase("mcsurely-753-f2d-88", "McSurely v. McClellan, 753 F.2d 88 (D.C. Cir. 1985)", "Damages claim against a committee chairman, counsel, and investigator", "U.S. Court of Appeals for the District of Columbia Circuit, 1985", "F2", "McSurely v. McClellan, 753 F.2d 88 (D.C. Cir. 1985)", "1985b")
_nocase("hanson-628-f2d-42", "Hanson v. Hoffmann, 628 F.2d 42 (D.C. Cir. 1980)", "A dismissed Capitol telephone operator's discrimination claim against the Sergeant at Arms", "U.S. Court of Appeals for the District of Columbia Circuit, 1980", "F2", "Hanson v. Hoffmann, 628 F.2d 42 (D.C. Cir. 1980)", "1980a")
_nocase("hastings-716-fsupp-38", "Hastings v. United States Senate, 716 F. Supp. 38 (D.D.C.), aff'd, 887 F.2d 332 (D.C. Cir. 1989)", "An impeached judge's challenge to the Senate's impeachment trial procedure", "U.S. District Court for the District of Columbia and Court of Appeals for the D.C. Circuit, 1989", "FS+F2", "Hastings v. United States Senate, 716 F. Supp. 38 (D.D.C.), aff'd on other grounds, 887 F.2d 332 (D.C. Cir. 1989)", "1989c")
_nocase("williams-81-2839", "Williams v. Bush, No. 81-2839 (D.D.C. Feb. 3, 1982)", "A Senator's claim to examine witnesses on the floor during an expulsion resolution", "U.S. District Court for the District of Columbia, February 3, 1982 (unpublished)", "DKT", "Williams v. Bush, No. 81-2839 (D.D.C. Feb. 3, 1982)", "1982a")
_nocase("humphrey-848-f2d-211", "Humphrey v. Baker, 848 F.2d 211 (D.C. Cir. 1988)", "A challenge to the Federal Salary Act under Article I, section 6, clause 1", "U.S. Court of Appeals for the District of Columbia Circuit, 1988", "F2", "Humphrey v. Baker, 848 F.2d 211 (D.C. Cir. 1988)", "1988f")
_nocase("moore-733-f2d-946", "Moore v. United States House of Representatives, 733 F.2d 946 (D.C. Cir. 1984)", "A challenge to the origination of the Tax Equity and Fiscal Responsibility Act of 1982", "U.S. Court of Appeals for the District of Columbia Circuit, 1984", "F2", "Moore v. U.S. House of Representatives, 733 F.2d 946 (D.C. Cir. 1984)", "1984a")
_nocase("gregg-771-f2d-539", "Gregg v. Barrett, 771 F.2d 539 (D.C. Cir. 1985)", "A first amendment challenge to the editing of the Congressional Record", "U.S. Court of Appeals for the District of Columbia Circuit, 1985", "F2", "Gregg v. Barrett, 771 F.2d 539 (D.C. Cir. 1985)", "1985d")
_nocase("murray-720-f2d-689", "Murray v. Buchanan, 720 F.2d 689 (D.C. Cir. 1983) (en banc)", "A challenge to paying the Senate chaplain under the establishment clause", "U.S. Court of Appeals for the District of Columbia Circuit (en banc), 1983", "F2", "Murray v. Buchanan, 720 F.2d 689 (D.C. Cir. 1983) (en banc)", "1983a")
_nocase("kurtz-829-f2d-1133", "Kurtz v. Baker, 829 F.2d 1133 (D.C. Cir. 1987)", "A nontheist's suit against the chaplains over guest chaplains", "U.S. Court of Appeals for the District of Columbia Circuit, 1987", "F2", "Kurtz v. Baker, 829 F.2d 1133 (D.C. Cir. 1987)", "1987b")
_nocase("elpaso-887-f2d-1103", "In the Matter of the Applications of the City of El Paso, Texas, 887 F.2d 1103 (D.C. Cir. 1989)", "Defense of the Senate in a proceeding on a subpena", "U.S. Court of Appeals for the District of Columbia Circuit, 1989", "F2", "In re Application of the City of El Paso, 887 F.2d 1103 (D.C. Cir. 1989)", "1989d")
_nocase("utu-132-frd-4", "United Transportation Union v. Springfield Terminal Railway Co., 132 F.R.D. 4 (D. Me. 1990)", "Defense of the Senate in a proceeding on a subpena", "U.S. District Court for the District of Maine, 1990", "FRD", "United Transp. Union v. Springfield Terminal Ry. Co., 132 F.R.D. 4 (D. Me. 1990)", "1990c")
_nocase("psi-655-f2d-1232", "In the Matter of the Application of the United States Senate Permanent Subcommittee on Investigations, 655 F.2d 1232 (D.C. Cir. 1981)", "An immunity order for a witness before the Permanent Subcommittee on Investigations", "U.S. Court of Appeals for the District of Columbia Circuit, 1981", "F2", "In re Application of the U.S. Senate Permanent Subcomm. on Investigations, 655 F.2d 1232 (D.C. Cir. 1981)", "1981a")
_nocase("ameron-809-f2d-979", "Ameron, Inc. v. U.S. Army Corps of Engineers, 809 F.2d 979 (3d Cir. 1986)", "The Comptroller General's role under the Competition in Contracting Act", "U.S. Court of Appeals for the Third Circuit, 1986", "F2", "Ameron, Inc. v. U.S. Army Corps of Engineers, 809 F.2d 979 (3d Cir. 1986)", "1986c")
_nocase("learsiegler-842-f2d-1102", "Lear Siegler, Inc., Energy Products Division v. Lehman, 842 F.2d 1102 (9th Cir. 1988)", "The Comptroller General's role under the Competition in Contracting Act", "U.S. Court of Appeals for the Ninth Circuit, 1988", "F2", "Lear Siegler, Inc., Energy Prods. Div. v. Lehman, 842 F.2d 1102 (9th Cir. 1988)", "1988g")
_nocase("benny-812-f2d-1133", "In re Benny, 812 F.2d 1133 (9th Cir. 1987)", "The Bankruptcy Amendments and Federal Judgeship Act of 1984", "U.S. Court of Appeals for the Ninth Circuit, 1987", "F2", "In re Benny, 812 F.2d 1133 (9th Cir. 1987)", "1987c")
_nocase("koerner-800-f2d-1358", "In re Koerner, 800 F.2d 1358 (5th Cir. 1986)", "The Bankruptcy Amendments and Federal Judgeship Act of 1984", "U.S. Court of Appeals for the Fifth Circuit, 1986", "F2", "In re Koerner, 800 F.2d 1358 (5th Cir. 1986)", "1986d")
_nocase("stillwell-714-fsupp-1084", "United States ex rel. Stillwell v. Hughes Helicopters, Inc., 714 F. Supp. 1084 (C.D. Cal. 1989)", "The qui tam provisions of the False Claims Act", "U.S. District Court for the Central District of California, 1989", "FS", "United States ex rel. Stillwell v. Hughes Helicopters, Inc., 714 F. Supp. 1084 (C.D. Cal. 1989)", "1989e")
_nocase("barnes-759-f2d-21", "Barnes v. Kline, 759 F.2d 21 (D.C. Cir. 1985)", "The pocket veto during an intersession adjournment", "U.S. Court of Appeals for the District of Columbia Circuit, 1985", "F2", "Barnes v. Kline, 759 F.2d 21 (D.C. Cir. 1985)", "1985e")
_nocase("grandjury-510-fsupp-112", "In re Grand Jury Impanelled October 2, 1978 (79-2), 510 F. Supp. 112 (D.D.C. 1981)", "The Committee on the Judiciary seeks Department of Justice documents on Robert Vesco", "U.S. District Court for the District of Columbia, 1981", "FS", "In re Grand Jury Impanelled Oct. 2, 1978 (79-2), 510 F. Supp. 112 (D.D.C. 1981)", "1981c")
_nocase("dorfman-81cr269", "United States v. Dorfman, No. 81 CR 269 (N.D. Ill. 1981)", "The Select Committee on Ethics seeks wiretap evidence", "U.S. District Court for the Northern District of Illinois, 1981 (unpublished)", "DKT", "United States v. Dorfman, No. 81 CR 269 (N.D. Ill. 1981)", "1981d")
_nocase("commoncause-574-fsupp-672", "Common Cause v. Bolger, 574 F. Supp. 672 (D.D.C. 1982)", "The congressional franking privilege", "U.S. District Court for the District of Columbia, 1982", "FS", "Common Cause v. Bolger, 574 F. Supp. 672 (D.D.C. 1982)", "1982b")
_nocase("kiewit-714-f2d-163", "Peter Kiewit Sons' Co. v. U.S. Army Corps of Engineers, 714 F.2d 163 (D.C. Cir. 1983)", "The Committee on Governmental Affairs as amicus curiae", "U.S. Court of Appeals for the District of Columbia Circuit, 1983", "F2", "Peter Kiewit Sons' Co. v. U.S. Army Corps of Eng'rs, 714 F.2d 163 (D.C. Cir. 1983)", "1983c")
_nocase("paisley-724-f2d-201", "Paisley v. CIA, 724 F.2d 201 (D.C. Cir. 1984)", "The Select Committee on Intelligence's documents under the Freedom of Information Act", "U.S. Court of Appeals for the District of Columbia Circuit, 1984", "F2", "Paisley v. CIA, 724 F.2d 201 (D.C. Cir. 1984)", "1984b")

# reports, hearings and committee prints
_SS = "The U.S. Serial Set on govinfo.gov"
_CCAN = " Its reprint in U.S. Code Congressional and Administrative News (a West Publishing series) is not on govinfo.gov either."
DOCS["srpt-95-170"] = dict(nofile=True, h="Senate Report No. 95-170, 95th Congress, 1st session", title="Committee on Governmental Affairs, report on the Public Officials Integrity Act of 1977",
    sub="Committee on Governmental Affairs (1977), reprinted in 1978 U.S. Code Congressional and Administrative News 4216",
    check=_SS + " has only one volume of Senate Reports for the 95th Congress (1977–78), and this report is not in it, so its pages cannot be shown." + _CCAN,
    copy="S. Rep. No. 95-170 (1977), reprinted in 1978 U.S.C.C.A.N. 4216", sort="1977a")
DOCS["hrpt-95-1756"] = dict(nofile=True, h="House Report No. 95-1756, 95th Congress, 2d session", title="Conference report on the Ethics in Government Act of 1978",
    sub="Committee of conference (1978), page 80; reprinted in 1978 U.S. Code Congressional and Administrative News 4381, 4396",
    check=_SS + " has only one volume of House Reports for the 95th Congress (1977–78), and this report is not in it, so its page cannot be shown." + _CCAN,
    copy="H.R. Rep. No. 95-1756, at 80 (1978) (Conf. Rep.), reprinted in 1978 U.S.C.C.A.N. 4381, 4396", sort="1978b")
DOCS["srpt-94-1041"] = dict(nofile=True, h="Senate Report No. 94-1041, 94th Congress, 2d session", title="Committee on Rules and Administration, report on S. Res. 463 (fees of defense counsel in Hutchinson v. Proxmire)",
    sub="Committee on Rules and Administration (1976), page 2",
    check=_SS + " has no Senate Reports of the 94th Congress (1975–76), so this page cannot be shown.",
    copy="S. Rep. No. 94-1041, at 2 (1976)", sort="1976a")
DOCS["srpt-101-98"] = dict(nofile=True, h="Senate Report No. 101-98, 101st Congress, 1st session", title="Senate report of 1989 on enforcing a subpena in the impeachment proceedings against Judge Alcee L. Hastings",
    sub="1989 (Riddick's cites it with “See,” with no page)",
    check=_SS + " lacks the volume of Senate Reports of the 101st Congress that holds reports 81 to 104, so this report cannot be shown.",
    copy="S. Rep. No. 101-98 (1989)", sort="1989f")
DOCS["srpt-96-1015"] = dict(nofile=True, h="Senate Report No. 96-1015, 96th Congress, 2d session", title="Report of the subcommittee's investigation relating to Billy Carter and Libya",
    sub="1980 (Riddick's cites it with “See,” with no page)",
    check=_SS + " has no Senate Reports of the 96th Congress (1979–80), so this report cannot be shown.",
    copy="S. Rep. No. 96-1015 (1980)", sort="1980b")
DOCS["shrg-99-812"] = dict(nofile=True, h="Senate Hearing No. 99-812, 99th Congress, 2d session", title="Hearings of the Senate Impeachment Trial Committee on the articles against Judge Harry E. Claiborne",
    sub="1986 (Riddick's cites it with “See,” with no page)",
    check="govinfo.gov's collection of congressional hearings does not have this Senate hearing of 1986, so it cannot be shown.",
    copy="S. Hrg. No. 99-812 (1986)", sort="1986e")
DOCS["hprt-97-22"] = dict(nofile=True, h="House Committee Print No. 97-22, 97th Congress, 2d session", title="Report of the Committee on the Judiciary Identifying Court Proceedings and Actions of Vital Interest to the Congress (1982)",
    sub="House Committee on the Judiciary, Committee Print (1982), pages 105 and 667",
    check="govinfo.gov's collection of committee prints has only four prints of the House Committee on the Judiciary of the 97th Congress (Nos. 1, 2, 3 and 5), not this one, so its pages cannot be shown.",
    copy="H.R. Comm. on the Judiciary, 97th Cong., Report Identifying Court Proceedings and Actions of Vital Interest to the Congress, at 105, 667 (Comm. Print No. 22, 1982)", sort="1982d")
DOCS["hprt-97-14"] = dict(nofile=True, h="House Committee Print No. 97-14, 97th Congress", title="Report of the Committee on the Judiciary Identifying Court Proceedings and Actions of Vital Interest to the Congress (1981)",
    sub="House Committee on the Judiciary, Committee Print (1981), pages 294 and 407",
    check="govinfo.gov's collection of committee prints has only four prints of the House Committee on the Judiciary of the 97th Congress (Nos. 1, 2, 3 and 5), not this one, so its pages cannot be shown.",
    copy="H.R. Comm. on the Judiciary, 97th Cong., Report Identifying Court Proceedings and Actions of Vital Interest to the Congress, at 294, 407 (Comm. Print No. 14, 1981)", sort="1981e")
DOCS["srpt-97-682"] = dict(pkg="SERIALSET-13456_00_00-012-0682-0000", pdf_pages=[1, 3, 472, 481], shown=["title page", "iii", 462, 471], serial="13456",
    h="Senate Report No. 97-682, 97th Congress, 2d session", title="Final Report of the Select Committee to Study Undercover Activities of Components of the Department of Justice (Abscam)",
    sub="Select Committee to Study Undercover Activities of Components of the Department of Justice (December 15, 1982) · U.S. Serial Set No. 13456",
    cap=["Report, title page", "Report, page iii", "Report, page 462", "Report, page 471"],
    notes_before=[dict(w=False, t="Riddick's cites the report as a whole (“See”), with no page, for the Office of Senate Legal Counsel's detailing an Assistant Senate Legal Counsel to the committee staff. The report runs to some 800 pages, so shown are its title page and the pages that bear on that: the committee's acknowledgments, which list the Office of Senate Legal Counsel's staff, and the resolution and committee rules printed in its appendix that bring the Senate Legal Counsel's office into the committee's work.")],
    where="Title page: “Final Report of the Select Committee to Study Undercover Activities of Components of the Department of Justice … December 15, 1982.” Page iii: “Office of Senate Legal Counsel — Michael Davidson, Senate Legal Counsel; M. Elizabeth Culbreth, Deputy Senate Legal Counsel; Charles Tiefer, Assistant Senate Legal Counsel ….” Page 462, in the resolution creating the committee printed in the report: “(d) To assist the select committee in its investigation and study, the Senate Legal Counsel and Deputy Counsel are authorized and directed to work with and under the jurisdiction and authority of the select committee chairman and vice chairman.” Page 471, in the committee's rules printed in the report, rule 8.2: “Applicability of Rules. For purposes of Rules 6 and 7 of these rules, the officers and employees of the Office of Senate Legal Counsel shall be deemed committee staff.”",
    checks=[dict(ok=True, t="Cut from U.S. Serial Set No. 13456 on govinfo.gov: Senate Report 97-682, PDF pages 1, 3, 472 and 481 of the report's 800."),
            dict(ok=True, t="Report number, date and the page numbers iii, 462 and 471 confirmed on the scan.")],
    links=[dict(t="The whole report on govinfo.gov", href=f"{GOV}/app/details/SERIALSET-13456_00_00-012-0682-0000")],
    copy="S. Rep. No. 97-682 (1982)", save="Senate-Report-97-682-selected-pages.pdf", sort="1982e")
DOCS["srpt-101-164"] = dict(pkg="SERIALSET-13927_00_00-030-0164-0000", pdf_pages=[1, 2], shown=["title page", "ii"], serial="13927",
    h="Senate Report No. 101-164, 101st Congress, 1st session", title="Report of the Impeachment Trial Committee on the Articles against Judge Walter L. Nixon, Jr.",
    sub="Impeachment Trial Committee (October 16, 1989) · U.S. Serial Set No. 13927",
    cap=["Report, title page", "Report, page ii"],
    notes_before=[dict(w=False, t="Riddick's cites the report as a whole (“See”), with no page, for an Assistant Senate Legal Counsel's serving as counsel to the committee. Shown are its title page and the committee's roster on page ii; the report runs to some 100 pages.")],
    where="Title page: “Report of the Impeachment Trial Committee on the Articles against Judge Walter L. Nixon, Jr. October 16 (legislative day, September 18), 1989.” Page ii, the committee and its staff: “Michael Davidson, Senate Legal Counsel … Morgan J. Frankel, Counsel …” and “Senate Legal Counsel Staff.”",
    checks=[dict(ok=True, t="Cut from U.S. Serial Set No. 13927 on govinfo.gov: Senate Report 101-164, its first two PDF pages."),
            dict(ok=True, t="Report number and date confirmed on the scan.")],
    links=[dict(t="The whole report on govinfo.gov", href=f"{GOV}/app/details/SERIALSET-13927_00_00-030-0164-0000")],
    copy="S. Rep. No. 101-164 (1989)", save="Senate-Report-101-164-first-pages.pdf", sort="1989g")
DOCS["srpt-101-156"] = dict(pkg="SERIALSET-13927_00_00-022-0156-0000", pdf_pages=[1, 2, 3], shown=["title page", "ii", "iii"], serial="13927",
    h="Senate Report No. 101-156, 101st Congress, 1st session", title="Report of the Impeachment Trial Committee on the Articles against Judge Alcee L. Hastings",
    sub="Impeachment Trial Committee (October 2, 1989) · U.S. Serial Set No. 13927",
    cap=["Report, title page", "Report, page ii", "Report, page iii"],
    notes_before=[dict(w=False, t="Riddick's cites the report as a whole (“See”), with no page, for the extensive assistance the Office of Senate Legal Counsel gave the committee. Shown are its title page, the committee's roster, and its acknowledgments, which thank the Office of Senate Legal Counsel; the report runs to some 190 pages.")],
    where="Title page: “Report of the Impeachment Trial Committee on the Articles against Judge Alcee L. Hastings. October 2 (legislative day, September 18), 1989.” Page ii: the committee, Jeff Bingaman, Chairman, and its counsel. Page iii, “Acknowledgments”: the committee expresses its appreciation to the “Office of Senate Legal Counsel — Michael Davidson, Senate Legal Counsel; Ken U. Benjamin, Jr., Deputy Senate Legal Counsel; Morgan J. Frankel, Assistant Senate Legal Counsel ….”",
    checks=[dict(ok=True, t="Cut from U.S. Serial Set No. 13927 on govinfo.gov: Senate Report 101-156, its first three PDF pages."),
            dict(ok=True, t="Report number and date confirmed on the scan.")],
    links=[dict(t="The whole report on govinfo.gov", href=f"{GOV}/app/details/SERIALSET-13927_00_00-022-0156-0000")],
    copy="S. Rep. No. 101-156 (1989)", save="Senate-Report-101-156-first-pages.pdf", sort="1989h")
DOCS["srpt-97-649"] = dict(pkg="SERIALSET-13455_00_00-032-0649-0000", pdf_pages=[1, 2], shown=[1, 2], serial="13455",
    h="Senate Report No. 97-649, 97th Congress, 2d session", title="Authorizing the Sergeant at Arms to settle certain claims involving Members, officers, and employees of the Senate",
    sub="Committee on Rules and Administration, to accompany S. Res. 492 (October 1, 1982) · U.S. Serial Set No. 13455",
    cap=["Report page 1", "Report page 2"],
    notes_before=[dict(w=False, t="Riddick's cites the report as a whole; it is two pages long, so all of it is shown.")],
    where="Page 1: “Authorizing the Sergeant at Arms of the Senate, with the approval of the Committee on Rules and Administration, to settle certain claims involving Members, officers, and employees of the United States Senate. October 1 (legislative day, September 8), 1982.—Mr. Mathias, from the Committee on Rules and Administration, submitted the following report [To accompany S. Res. 492].” It explains the Federal Tort Claims Act: “It is the opinion of the Senate Legal Counsel, the Senate Legislative Counsel, the Department of Justice, and the General Accounting Office that the Federal Tort Claims Act does include the Legislative Branch.” Page 2 describes how claims are settled and paid.",
    copy="S. Rep. No. 97-649 (1982)", save="Senate-Report-97-649.pdf", sort="1982f")


# ---- Rules (part 122, 2026-12-17) ----
DOCS["const-art1-s5-rules"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[5], shown=[893],
    h="Constitution of the United States, Article I, Section 5, Clause 2", title="Article I, Section 5: each House may determine the rules of its proceedings",
    sub="As printed in the Senate Manual, 1995 edition, page 893",
    cap=["Senate Manual (1995), page 893"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="In the lower half of the page, Senate Manual section 761.17: “2 Each House may determine the Rules of its Proceedings, punish its Members for disorderly Behavior, and, with the Concurrence of two thirds, expel a Member.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 893 and the text of section 5, clause 2 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 5, cl. 2", save="US-Constitution-art-I-sec-5-cl-2.pdf", sort="0001-5")



# ---- Vice President (part 142, 2026-12-17) ----
# fn 6 "U.S.C. Title 2, sec. 1a": first page of the granule (Code p. 1; the second page holds sec. 1b onward)
USC[("2", "1a")] = dict(granules=[("USCODE-1994-title2-chap1-sec1a", [1])], granule="USCODE-1994-title2-chap1-sec1a",
    heading="Election to be certified by governor", code_page=1, copy="2 U.S.C. § 1a (1994)", save="2-USC-1a-1994.pdf",
    where="Section 1a is near the foot of the right-hand column, under the heading “§ 1a. Election to be certified by governor”: “It shall be the duty of the executive of the State from which any Senator has been chosen to certify his election, under the seal of the State, to the President of the Senate of the United States.” (R.S. § 18.)",
    note="Riddick's cites this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
# fn 7 "U.S.C. Title 3, secs. 11 and 12": govinfo's granule for sec. 11 holds Code pp. 3-4, and p. 4 also holds sec. 12
USC[("3", "11_12")] = dict(granules=[("USCODE-1994-title3-chap1-sec11", [1, 2])], granule="USCODE-1994-title3-chap1-sec11",
    heading="Disposition of certificates; failure of certificates of electors to reach the President of the Senate", code_page=3, sec_label="§§ 11–12",
    copy="3 U.S.C. §§ 11–12 (1994)", save="3-USC-11-12-1994.pdf",
    where="Section 11, “Disposition of certificates,” is in the right-hand column of page 3: “First. They shall forthwith forward by registered mail one of the same to the President of the Senate at the seat of government.” Section 12, “Failure of certificates of electors to reach President of the Senate or Archivist of the United States; demand on State for certificate,” is in the left-hand column of page 4.",
    note="Riddick's cites these sections as they stood in 1992. This is their text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
# fn 12 "U.S.C., Title 2, sec. 22" (Code p. 4, the page that also holds secs. 21, 23, 24)
USC[("2", "22")] = dict(granule="USCODE-1994-title2-chap2-sec22", heading="Oath of President of Senate", code_page=4,
    where="Section 22 is in the right-hand column, under the heading “§ 22. Oath of President of Senate”: “When a President of the Senate has not taken the oath of office, it shall be administered to him by any Member of the Senate.” (R.S. § 29.)",
    note="Riddick's cites this section as it stood in 1992. This is its text in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
# fn 11 "U.S.C., Title 5, sec. 16": the oath of office's section before title 5 was enacted as positive law in 1966
# (Pub. L. 89-554); now 5 U.S.C. 3331, whose revision notes on the same page give "5 U.S.C. 16" as its source
USC[("5", "3331")] = dict(granule="USCODE-1994-title5-partIII-subpartB-chap33-subchapII-sec3331", heading="Oath of office", code_page=197,
    copy="5 U.S.C. § 3331 (1994)", save="5-USC-3331-1994.pdf",
    where="Section 3331 is in the right-hand column, under “SUBCHAPTER II—OATH OF OFFICE”: “An individual, except the President, elected or appointed to an office of honor or profit in the civil service or uniformed services, shall take the following oath: ‘I, AB, do solemnly swear (or affirm) that I will support and defend the Constitution of the United States against all enemies, foreign and domestic; that I will bear true faith and allegiance to the same; that I take this obligation freely, without any mental reservation or purpose of evasion; and that I will well and faithfully discharge the duties of the office on which I am about to enter. So help me God.’” Below it, the “Historical and Revision Notes” give its derivation as “5 U.S.C. 16” (R.S. § 1757).",
    note="This is the section in the 1994 edition of the U.S. Code, the closest edition on govinfo.gov.")
# fn 5 "22 Stat. 126-27": Act of July 1, 1882, ch. 258, to regulate the use of the Capitol Grounds (granule Pg126-2, 2 pages)
STAT[("22", "126")] = dict(granule="STATUTE-22-Pg126-2", pdf_pages=[1, 2], shown_pages=[126, 127], pdf_page=1,
    act="Act of July 1, 1882, ch. 258, to regulate the use of the Capitol Grounds", law="47th Cong., 1st sess., ch. 258", first_page=126, section="",
    subject="Use of the Capitol Grounds; the President of the Senate and the Speaker may suspend its prohibitions for proper occasions",
    where="Chapter 258 begins in the lower half of page 126 (“An act to regulate the use of the Capitol Grounds”). Section 10, in the lower half of page 127: “the President of the Senate and the Speaker of the House of Representatives, acting concurrently, are hereby authorized to suspend for such proper occasions so much of the above prohibitions as would prevent the use of the roads and walks of the said grounds by processions or assemblages, and the use upon them of suitable decorations, music, addresses, and ceremonies.”",
    copy="Act of July 1, 1882, ch. 258, 22 Stat. 126")
# text p. 1392 "See S.J. Res. 164 of 93d Congress": Pub. L. 93-138, Oct. 26, 1973, 87 Stat. 503 (one page)
STAT[("87", "503")] = dict(granule="STATUTE-87-Pg503", pdf_page=1,
    act="Joint resolution of October 26, 1973 (S.J. Res. 164)", law="Pub. L. 93-138", first_page=503, section="",
    subject="The Secretary of the Senate may use his franked mail privilege for a limited period on behalf of former Vice President Spiro T. Agnew",
    where="In the middle of the page, under “Public Law 93-138” and “[S.J. Res. 164]”: “That, through November 10, 1973, the Secretary of the Senate may, on behalf of former Vice President Spiro T. Agnew, send as franked mail, matter to a Government official … and correspondence to any person …, and send and receive as franked mail, public documents printed by order of Congress, with respect to official business occurring as the result of his having held the office of Vice President.” Approved October 26, 1973. (The top of the page is the end of Public Law 93-137, the bottom the start of 93-139.)",
    copy="Pub. L. No. 93-138, 87 Stat. 503 (1973)")
# heading p. 1390 "Constitution, Article I, Section 3" and fn 23 "Constitution, Art. I, sec. 3": clause 4, at the top of Manual p. 893
DOCS["const-art1-s3c4"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg889.pdf", pdf_pages=[5], shown=[893],
    h="Constitution of the United States, Article I, Section 3, Clause 4", title="Article I, Section 3: the Vice President is President of the Senate and votes only to break a tie",
    sub="As printed in the Senate Manual, 1995 edition, page 893",
    cap=["Senate Manual (1995), page 893"],
    notes_before=[dict(w=False, t="Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual. The words Riddick's quotes are Article I, section 3, clause 4.")],
    where="At the top of the page, Senate Manual section 761.10: “4 The Vice President of the United States shall be President of the Senate, but shall have no Vote, unless they be equally divided.”",
    checks=[dict(ok=True, t="Cut from the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 889–905)."),
            dict(ok=True, t="Page number 893 and the text of section 3, clause 4 confirmed on the scan.")],
    links=[dict(t="The Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg889")],
    copy="U.S. Const. art. I, § 3, cl. 4", save="US-Constitution-art-I-sec-3-cl-4.pdf", sort="0001-3-4")
# text p. 1394 "Under Article 25, Sec. 2 of the Constitution": the Twenty-fifth Amendment, Manual p. 925 (PDF page 19 of SMAN-104-pg907)
DOCS["const-amdt25-s2"] = dict(url=f"{GOV}/content/pkg/SMAN-104/pdf/SMAN-104-pg907.pdf", pdf_pages=[19], shown=[925],
    h="Constitution of the United States, Amendment XXV, Section 2", title="Twenty-fifth Amendment, Section 2: the President nominates a Vice President when the office is vacant",
    sub="As printed in the Senate Manual, 1995 edition, page 925",
    cap=["Senate Manual (1995), page 925"],
    notes_before=[dict(w=False, t="Riddick's says “Article 25”; this is the Twenty-fifth Amendment. Riddick's 1992 sources are not on govinfo.gov, so the Constitution is shown as printed in the 1995 Senate Manual.")],
    where="Near the top of the page, under “AMENDMENT [XXV]” (Senate Manual section 795.2): “SECTION 2. Whenever there is a vacancy in the office of the Vice President, the President shall nominate a Vice President who shall take office upon confirmation by a majority vote of both Houses of Congress.”",
    checks=[dict(ok=True, t="Cut from the amendments to the Constitution printed in the Senate Manual (1995) on govinfo.gov (pages 907–927)."),
            dict(ok=True, t="Page number 925 and the amendment's heading confirmed on the scan.")],
    links=[dict(t="The amendments to the Constitution in the Senate Manual on govinfo.gov", href=f"{GOV}/app/details/SMAN-104/SMAN-104-pg907")],
    copy="U.S. Const. amend. XXV, § 2", save="US-Constitution-amendment-XXV-sec-2.pdf", sort="0025")

if __name__ == "__main__":
    for cid in sys.argv[2:]:
        print(cid, make(sys.argv[1], cid) // 1024, "KB")
