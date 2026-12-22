# Riddick's Senate Procedure

Source code and data for the *Riddick's Senate Procedure* web pages, copied from the original claude.ai artifacts (December 18, 2026; updated to match the live pages on December 22, 2026).

## Layout

- `home/`: the main page, with its search data (`search.json`) and picture
- `chapters/<name>/`: one folder per chapter, holding `index.html`, `data.json`, and the PDF viewer libraries in `lib/`
- `pages/<name>/`: the book's front matter, Appendix and Index, built like chapters
- `toolkit/`: the build scripts (`tool/`), per-chapter working data (`riddick/`) and notes (`README.md`, `HELPERS.md`, …)

## Not included

The source scans (the Congressional Record, Senate Journal and law PDFs under each chapter's `rec/`, `jrn/` and `law/` folders) are **not** in this repo, because together they run to several GB. They are public documents and can be fetched again from govinfo.gov. The live artifacts still serve them, so a chapter's scan viewer only works on the live page, not from a local copy.

## Pages

| Folder | Title | Artifact slug |
|---|---|---|
| [`home/`](home/) | Riddick's Senate Procedure | `399f866b-fccf-44b1-a490-99534fc292b4` |
| [`toolkit/`](toolkit/) | Riddick's toolkit | `f534fa09-b0c8-4e91-82ca-ebff5b52d2c9` |
| [`pages/title-pages/`](pages/title-pages/) | Riddick's: Title Pages | `f8e3a192-89c8-4698-b26e-4eea2df233fd` |
| [`pages/foreword/`](pages/foreword/) | Riddick's: Foreword | `50633289-a3dc-44b1-a192-88b30a34fd1f` |
| [`pages/preface/`](pages/preface/) | Riddick's: Preface | `fee4ff26-f588-4b55-aee9-b83ef05e76da` |
| [`pages/acknowledgments/`](pages/acknowledgments/) | Riddick's: Acknowledgments | `df2aa62f-5919-4b60-8237-24e3bbfb3bdf` |
| [`pages/contents/`](pages/contents/) | Riddick's: Contents | `b21b512a-0c9d-41ad-8625-27c6e8778455` |
| [`pages/appendix/`](pages/appendix/) | Riddick's: Appendix | `0cc728c9-08e8-4750-b6a2-af6a8dbe3cfc` |
| [`pages/index-of-the-book/`](pages/index-of-the-book/) | Riddick's: Index of the Book | `52349835-95dc-4152-bf76-c0c5eeaa6c1c` |
| [`chapters/adjournment/`](chapters/adjournment/) | Riddick's: Adjournment | `2dcd3dbb-ec84-4d51-ac5e-7f65dad4f308` |
| [`chapters/amendments/`](chapters/amendments/) | Riddick's: Amendments | `1a08dc41-510a-423b-923c-f1e93f8c2b96` |
| [`chapters/amendments-between-houses/`](chapters/amendments-between-houses/) | Riddick's: Amendments Between Houses | `af4893b9-f07e-49ea-995a-59a628fa1723` |
| [`chapters/appeals/`](chapters/appeals/) | Riddick's: Appeals | `4c546bf4-200f-4a85-b7b1-73e2b8fe2042` |
| [`chapters/appropriations-part-1-of-2/`](chapters/appropriations-part-1-of-2/) | Riddick's: Appropriations (part 1 of 2) | `6d7b1f64-40a6-4bdd-86a4-1da2bc68a026` |
| [`chapters/appropriations-part-2-of-2/`](chapters/appropriations-part-2-of-2/) | Riddick's: Appropriations (part 2 of 2) | `a04d20a4-8058-4cee-baf8-67713abe647a` |
| [`chapters/attendance-of-senators/`](chapters/attendance-of-senators/) | Riddick's: Attendance of Senators | `eadf04a3-d6da-47dc-83d1-f4baaf74d548` |
| [`chapters/bills/`](chapters/bills/) | Riddick's: Bills | `346ffe77-2af6-4ff0-8f17-1369386aa811` |
| [`chapters/brief-sessions-of-the-senate/`](chapters/brief-sessions-of-the-senate/) | Riddick's: Brief Sessions of the Senate | `8cf4b1f4-f85f-4444-aa05-d36292727d84` |
| [`chapters/business/`](chapters/business/) | Riddick's: Business | `b173fc3c-31e3-4dfd-83b2-a94169ceb2ce` |
| [`chapters/calendar/`](chapters/calendar/) | Riddick's: Calendar | `ccccaa77-3383-49eb-9c1f-3441acc01d20` |
| [`chapters/campaign-expenditures/`](chapters/campaign-expenditures/) | Riddick's: Campaign Expenditures | `37a73269-d58d-4531-a328-2c14fee07d38` |
| [`chapters/censure/`](chapters/censure/) | Riddick's: Censure | `54e13903-8421-4480-afe0-db44c9bdc53e` |
| [`chapters/charts-allowed-on-senate-floor/`](chapters/charts-allowed-on-senate-floor/) | Riddick's: Charts Allowed on Senate Floor | `cc416d85-4c0e-46ed-9b9a-ba46630cec2a` |
| [`chapters/closed-doors/`](chapters/closed-doors/) | Riddick's: Closed Doors | `fb39b06c-9457-4345-bf93-756eaef4c2f5` |
| [`chapters/cloture-procedure/`](chapters/cloture-procedure/) | Riddick's: Cloture Procedure | `09473d87-304f-45e5-a1f6-07356038e2f4` |
| [`chapters/commissions-and-committees/`](chapters/commissions-and-committees/) | Riddick's: Commissions and Committees | `6b54c6dc-b9fa-4593-85f6-4a8fcfed48ef` |
| [`chapters/committee-of-the-whole/`](chapters/committee-of-the-whole/) | Riddick's: Committee of the Whole | `a2cbc444-be9a-4498-875b-5d0eae6ce5dd` |
| [`chapters/committee-on-aging/`](chapters/committee-on-aging/) | Riddick's: Committee on Aging | `989b665f-5107-49e0-a567-6c3b253a8383` |
| [`chapters/committee-on-ethics/`](chapters/committee-on-ethics/) | Riddick's: Committee on Ethics | `7c2dc787-e0ee-4178-b625-4e455dbb12b2` |
| [`chapters/committee-on-indian-affairs/`](chapters/committee-on-indian-affairs/) | Riddick's: Committee on Indian Affairs | `73c439ba-28d1-490a-87d8-d29745484475` |
| [`chapters/committee-on-intelligence/`](chapters/committee-on-intelligence/) | Riddick's: Committee on Intelligence | `ca2779e4-f380-411c-be1e-d2897abf2320` |
| [`chapters/committee-on-small-business/`](chapters/committee-on-small-business/) | Riddick's: Committee on Small Business | `950780bc-0895-4909-9a56-f4b35701730a` |
| [`chapters/committees/`](chapters/committees/) | Riddick's: Committees | `16db60cf-3191-4a4b-8566-ad15521eb87f` |
| [`chapters/communications-and-messages-to-the-senate/`](chapters/communications-and-messages-to-the-senate/) | Riddick's: Communications and Messages to the Senate | `3ee64fe5-393b-4136-b233-cf757c128d71` |
| [`chapters/concurrent-resolutions/`](chapters/concurrent-resolutions/) | Riddick's: Concurrent Resolutions | `d3900301-2c20-47a5-95bb-27799a082a89` |
| [`chapters/conferences-and-conference-reports/`](chapters/conferences-and-conference-reports/) | Riddick's: Conferences and Conference Reports | `d1fdaccd-dc1f-4553-aab6-a5eacadafbba` |
| [`chapters/congress/`](chapters/congress/) | Riddick's: Congress | `c84e65e0-7f77-4f73-8a74-f1bc88f5d65e` |
| [`chapters/congressional-approvals-and-disapprovals/`](chapters/congressional-approvals-and-disapprovals/) | Riddick's: Congressional Approvals and Disapprovals | `75bb90ac-21b7-4c7f-b648-4f34fdb3fc39` |
| [`chapters/congressional-budget/`](chapters/congressional-budget/) | Riddick's: Congressional Budget | `1ded215a-d745-4949-b830-cc410633b843` |
| [`chapters/congressional-record/`](chapters/congressional-record/) | Riddick's: Congressional Record | `18fd08be-194c-4528-9275-18ab140dad4f` |
| [`chapters/consideration-question-of/`](chapters/consideration-question-of/) | Riddick's: Consideration, Question of | `162abeb4-7b36-4504-a4a4-a233c840b779` |
| [`chapters/constitutional-amendments/`](chapters/constitutional-amendments/) | Riddick's: Constitutional Amendments | `6aa76763-2d4e-4f5b-8524-5bc48b9d4676` |
| [`chapters/contempts/`](chapters/contempts/) | Riddick's: Contempts | `e7aedd2f-a25f-4665-8271-fd0e96e534aa` |
| [`chapters/contingent-fund/`](chapters/contingent-fund/) | Riddick's: Contingent Fund | `dd5ed303-6bfe-4a63-83d6-60e22ca6c156` |
| [`chapters/continuous-session/`](chapters/continuous-session/) | Riddick's: Continuous Session | `7fb4ff22-3eb9-49a0-be4d-73818a44b825` |
| [`chapters/contributions-for-senatorial-candidates/`](chapters/contributions-for-senatorial-candidates/) | Riddick's: Contributions for Senatorial Candidates | `17ae738b-f2d3-4ca7-999b-13a05cfe0440` |
| [`chapters/convening-of-a-new-session/`](chapters/convening-of-a-new-session/) | Riddick's: Convening of a New Session | `0b443996-5ec0-4a21-9082-9699827d60a6` |
| [`chapters/credentials-and-oath-of-office/`](chapters/credentials-and-oath-of-office/) | Riddick's: Credentials and Oath of Office | `2bd99592-3c80-4547-85bc-a412f9443357` |
| [`chapters/daily-sessions/`](chapters/daily-sessions/) | Riddick's: Daily Sessions | `8ac4c663-1bc2-4cf1-a2b1-74f23c32d3a8` |
| [`chapters/day/`](chapters/day/) | Riddick's: Day | `486b5132-decc-4632-9814-6b28b71fb8d8` |
| [`chapters/debate/`](chapters/debate/) | Riddick's: Debate | `49678ac2-fe3a-47b8-a3d9-7e591d5b993a` |
| [`chapters/decorum/`](chapters/decorum/) | Riddick's: Decorum | `05392e82-f0a3-4e98-bc82-35a8050a65c0` |
| [`chapters/departmental-inquiries/`](chapters/departmental-inquiries/) | Riddick's: Departmental Inquiries | `ba9fadd1-37e1-4d6d-a949-d8555bdeb75e` |
| [`chapters/dilatory-motions/`](chapters/dilatory-motions/) | Riddick's: Dilatory Motions | `e724bfbe-81e2-4a91-b67a-aaaa343c29bb` |
| [`chapters/discharge-of-committees/`](chapters/discharge-of-committees/) | Riddick's: Discharge of Committees | `371dbd40-eec5-4e3d-9f53-d908f83544f8` |
| [`chapters/division-of-pending-question/`](chapters/division-of-pending-question/) | Riddick's: Division of Pending Question | `dcfbeb33-cf63-4284-8c3b-c37317e9b897` |
| [`chapters/documents/`](chapters/documents/) | Riddick's: Documents | `de0b77d0-9fb9-4b11-80e7-53a0678a96c2` |
| [`chapters/electoral-vote/`](chapters/electoral-vote/) | Riddick's: Electoral Vote | `dd032652-047b-4244-93dc-557268a55590` |
| [`chapters/employment-outside-employment-of-senate-officers-and-employees/`](chapters/employment-outside-employment-of-senate-officers-and-employees/) | Riddick's: Employment—Outside Employment of Senate Officers and Employees | `986229b9-bbfb-46e6-ab2a-597e7fbcb7c2` |
| [`chapters/enacting-clause/`](chapters/enacting-clause/) | Riddick's: Enacting Clause | `e1951ef9-3f35-45fc-8f88-771e6ca49061` |
| [`chapters/engrossed-bills-and-resolutions/`](chapters/engrossed-bills-and-resolutions/) | Riddick's: Engrossed Bills and Resolutions | `45310328-f053-4a0a-94c6-84eb05184eb2` |
| [`chapters/enrolled-bills-and-joint-resolutions/`](chapters/enrolled-bills-and-joint-resolutions/) | Riddick's: Enrolled Bills and Joint Resolutions | `d0a8c26e-27bd-491c-85de-e7a071c640f3` |
| [`chapters/executive-business-and-executive-sessions/`](chapters/executive-business-and-executive-sessions/) | Riddick's: Executive Business and Executive Sessions | `63a5d478-afd2-4d9d-a919-82a3fc89e684` |
| [`chapters/expulsion-of-senators/`](chapters/expulsion-of-senators/) | Riddick's: Expulsion of Senators | `59b9d389-b749-4b17-9a2a-145016b6ba08` |
| [`chapters/financial-disclosure/`](chapters/financial-disclosure/) | Riddick's: Financial Disclosure | `72f7122e-7402-44ff-ade6-45799bad959c` |
| [`chapters/floor-privileges/`](chapters/floor-privileges/) | Riddick's: Floor Privileges | `a4425a9c-27d4-405d-98e2-824c6572610d` |
| [`chapters/flowers-in-senate-chamber/`](chapters/flowers-in-senate-chamber/) | Riddick's: Flowers in Senate Chamber | `de84b68f-121c-47c5-a86f-bb62a829864a` |
| [`chapters/foreign-memorials-and-petitions/`](chapters/foreign-memorials-and-petitions/) | Riddick's: Foreign Memorials and Petitions | `1a6020b0-6c3a-4b05-aa7b-b03c999a107c` |
| [`chapters/galleries/`](chapters/galleries/) | Riddick's: Galleries | `70e5bcef-8143-4629-b682-04f539158a1a` |
| [`chapters/gentlemens-agreement/`](chapters/gentlemens-agreement/) | Riddick's: Gentlemen's Agreement | `1b4fa950-5205-4d00-95bf-f603bb069f23` |
| [`chapters/germaneness-of-amendments/`](chapters/germaneness-of-amendments/) | Riddick's: Germaneness of Amendments | `2b5ea733-49d9-42b5-a368-4f7d603bc392` |
| [`chapters/germaneness-of-debate/`](chapters/germaneness-of-debate/) | Riddick's: Germaneness of Debate | `7ac7f0ce-c878-4943-bb12-3a66bf2eaf3e` |
| [`chapters/house-bills/`](chapters/house-bills/) | Riddick's: House Bills | `b3d15abd-c493-4370-b243-a80fdc90c457` |
| [`chapters/impeachment/`](chapters/impeachment/) | Riddick's: Impeachment | `0615f16f-038e-4b46-aaa1-8093c64aad17` |
| [`chapters/interpretation-of-bills/`](chapters/interpretation-of-bills/) | Riddick's: Interpretation of Bills | `8559428a-8f6e-4ac0-85a5-02c34ffa4000` |
| [`chapters/interpretation-of-legislation/`](chapters/interpretation-of-legislation/) | Riddick's: Interpretation of Legislation | `c9138ffd-d5a6-4478-9399-12deb09fcad0` |
| [`chapters/investigations-and-inquiries/`](chapters/investigations-and-inquiries/) | Riddick's: Investigations and Inquiries | `8408ad59-51ef-441c-9fd0-d57fce107a08` |
| [`chapters/joint-committees/`](chapters/joint-committees/) | Riddick's: Joint Committees | `82c4f796-e2d1-4628-b8fd-ca663de4a027` |
| [`chapters/joint-sessions/`](chapters/joint-sessions/) | Riddick's: Joint Sessions | `12339279-d1ff-42d5-a22c-2a83f2586e7c` |
| [`chapters/journal/`](chapters/journal/) | Riddick's: Journal | `cb03c116-c429-4cbd-a005-71afb7f3e583` |
| [`chapters/lay-aside-temporarily/`](chapters/lay-aside-temporarily/) | Riddick's: Lay Aside Temporarily | `3f4df1d5-9d13-42c5-ae0e-1e3e66534d1f` |
| [`chapters/legislation-on-senate-resolution-out-of-order/`](chapters/legislation-on-senate-resolution-out-of-order/) | Riddick's: Legislation on Senate Resolution Out of Order | `6bdcc256-eb4e-4298-9b1b-1f4aea6a6c11` |
| [`chapters/legislation-takes-precedence-over-treaties/`](chapters/legislation-takes-precedence-over-treaties/) | Riddick's: Legislation Takes Precedence Over Treaties | `3dd3af83-bb83-4458-90e3-4d98536ad659` |
| [`chapters/legislative-reorganization-act/`](chapters/legislative-reorganization-act/) | Riddick's: Legislative Reorganization Act | `7636e313-bd2c-4c86-a006-29c0faa81ad7` |
| [`chapters/legislative-sessions/`](chapters/legislative-sessions/) | Riddick's: Legislative Sessions | `49910982-4c26-42b7-a330-868e333fee57` |
| [`chapters/lie-on-table/`](chapters/lie-on-table/) | Riddick's: Lie on Table | `fdc0d6ac-531f-4b1c-955d-5c937d3c5190` |
| [`chapters/majority-vote/`](chapters/majority-vote/) | Riddick's: Majority Vote | `72ed9b6a-6b22-484c-8a35-3fe687f1922c` |
| [`chapters/memorial-services/`](chapters/memorial-services/) | Riddick's: Memorial Services | `d4821447-3dea-40cd-b5a4-87c4b5a76277` |
| [`chapters/mileage-pay-for-travel-of-senators/`](chapters/mileage-pay-for-travel-of-senators/) | Riddick's: Mileage Pay for Travel of Senators | `fee72cef-1e79-4aa0-b53e-0a911eceb200` |
| [`chapters/morning-business/`](chapters/morning-business/) | Riddick's: Morning Business | `e53cf856-8c48-4eb5-9fb8-35edadb985a4` |
| [`chapters/morning-hour/`](chapters/morning-hour/) | Riddick's: Morning Hour | `521df597-8416-4b7e-a12b-b4c41a109fa5` |
| [`chapters/motions/`](chapters/motions/) | Riddick's: Motions | `2e2bb717-fd1d-45dc-8e49-75b7328b1f9d` |
| [`chapters/nominations/`](chapters/nominations/) | Riddick's: Nominations | `d0374081-06c9-4d61-92e6-f7bcc3448d03` |
| [`chapters/nonprivileged-business/`](chapters/nonprivileged-business/) | Riddick's: Nonprivileged Business | `523c448b-bf83-436c-a077-a451c34eb079` |
| [`chapters/officers-of-the-senate/`](chapters/officers-of-the-senate/) | Riddick's: Officers of the Senate | `11af254d-0598-413a-a1c7-180c8271d31b` |
| [`chapters/official-reporters-read-back-transcript/`](chapters/official-reporters-read-back-transcript/) | Riddick's: Official Reporters—Read Back Transcript | `ba0c2b76-4029-4be0-b7dc-2c16eeceda82` |
| [`chapters/order-of-the-senate/`](chapters/order-of-the-senate/) | Riddick's: Order of the Senate | `006b1e16-72eb-41c3-9048-74e91941a13a` |
| [`chapters/over-under-the-rule/`](chapters/over-under-the-rule/) | Riddick's: Over Under the Rule | `21f6be67-c7a4-404b-a7f7-54267b69dadc` |
| [`chapters/pairs/`](chapters/pairs/) | Riddick's: Pairs | `00f2f366-ed20-495a-90cc-bf3319b680e0` |
| [`chapters/papers/`](chapters/papers/) | Riddick's: Papers | `0f30e3a5-a5bf-4484-a3c7-5290adc39597` |
| [`chapters/parliamentary-inquiry/`](chapters/parliamentary-inquiry/) | Riddick's: Parliamentary Inquiry | `d9a18789-1394-4502-aac8-7fa96591eb77` |
| [`chapters/pay-increases/`](chapters/pay-increases/) | Riddick's: Pay Increases | `1b33379e-66ae-452c-ae02-5af6bd89f048` |
| [`chapters/pending-business/`](chapters/pending-business/) | Riddick's: Pending Business | `c0ed36c7-ef10-46fd-a046-69b0863d1854` |
| [`chapters/pending-question/`](chapters/pending-question/) | Riddick's: Pending Question | `b127f957-cef1-4715-9ed1-d2fb194ba765` |
| [`chapters/personal-privilege/`](chapters/personal-privilege/) | Riddick's: Personal Privilege | `74dbb669-506c-4e3e-a221-045d0004357b` |
| [`chapters/photographs-of-chamber/`](chapters/photographs-of-chamber/) | Riddick's: Photographs of Chamber | `d732302a-d116-49b5-856e-5331d0309940` |
| [`chapters/points-of-order/`](chapters/points-of-order/) | Riddick's: Points of Order | `d03ed2fe-20dd-4772-93e8-ca7b0d96fe75` |
| [`chapters/postpone-motion-to/`](chapters/postpone-motion-to/) | Riddick's: Postpone, Motion To | `43b718e2-1df5-4565-827c-adf57e25b93f` |
| [`chapters/prayer-in-senate/`](chapters/prayer-in-senate/) | Riddick's: Prayer in Senate | `3f47aa3d-a4a3-40e9-a96b-9339996f861a` |
| [`chapters/preambles/`](chapters/preambles/) | Riddick's: Preambles | `ea7e442d-f10f-4d08-8787-a9b6114e5c8e` |
| [`chapters/president-of-the-united-states/`](chapters/president-of-the-united-states/) | Riddick's: President of the United States | `25a736e4-6ccb-4609-aeab-133067e62d73` |
| [`chapters/president-pro-tempore/`](chapters/president-pro-tempore/) | Riddick's: President Pro Tempore | `a0e5a299-79c8-49d9-9f06-0c147d8726b4` |
| [`chapters/presiding-officer/`](chapters/presiding-officer/) | Riddick's: Presiding Officer | `aae24684-f975-47cf-8874-94b4d1d7907d` |
| [`chapters/private-bills/`](chapters/private-bills/) | Riddick's: Private Bills | `eaa63838-d344-40fc-9d13-c355c832a229` |
| [`chapters/privileged-business/`](chapters/privileged-business/) | Riddick's: Privileged Business | `28ddd44e-bf16-4808-a002-033533122e4f` |
| [`chapters/quorum/`](chapters/quorum/) | Riddick's: Quorum | `b406e44b-c65f-496f-bd3d-69526aaaf7e9` |
| [`chapters/reading/`](chapters/reading/) | Riddick's: Reading | `94204d91-5c52-4fb2-b2f2-11a00d0abe24` |
| [`chapters/recess/`](chapters/recess/) | Riddick's: Recess | `7194b92d-d741-40a5-a756-746752e30a09` |
| [`chapters/recognition/`](chapters/recognition/) | Riddick's: Recognition | `69904a8a-eae8-4555-b053-0ad875205fec` |
| [`chapters/recommit/`](chapters/recommit/) | Riddick's: Recommit | `0ab51568-d1ae-40b7-8f64-07ec7ee935ef` |
| [`chapters/reconsideration/`](chapters/reconsideration/) | Riddick's: Reconsideration | `5994306d-d0bc-4ead-b372-49a4394e092f` |
| [`chapters/references-to-committees/`](chapters/references-to-committees/) | Riddick's: References to Committees | `cad2a37b-4ca1-4551-80e2-55177e99139f` |
| [`chapters/reorganization-plans/`](chapters/reorganization-plans/) | Riddick's: Reorganization Plans | `0319bebe-b0ee-4d3a-8c78-317a0f60c9f8` |
| [`chapters/reports/`](chapters/reports/) | Riddick's: Reports | `d75b0a47-72ff-4712-9312-3a1e50c11e25` |
| [`chapters/resolutions/`](chapters/resolutions/) | Riddick's: Resolutions | `2e8a2565-630b-4e4f-8ee8-df5015539126` |
| [`chapters/revenue/`](chapters/revenue/) | Riddick's: Revenue | `3b10c4d0-18df-428d-b21c-cc61281cdf1b` |
| [`chapters/rules/`](chapters/rules/) | Riddick's: Rules | `f8d999b1-670b-4b67-81fc-ad365c7a79b9` |
| [`chapters/secretary-of-the-senate/`](chapters/secretary-of-the-senate/) | Riddick's: Secretary of the Senate | `cbb64b04-3ea8-4369-bca6-fb5ee60e5075` |
| [`chapters/senate/`](chapters/senate/) | Riddick's: Senate | `4ffea996-eef1-4468-ba03-b147f1dccc5c` |
| [`chapters/senate-chamber-display-of-charts/`](chapters/senate-chamber-display-of-charts/) | Riddick's: Senate Chamber—Display of Charts | `a03376ba-45b6-4a39-892c-178c08729dec` |
| [`chapters/senate-chamber-use-of-chamber/`](chapters/senate-chamber-use-of-chamber/) | Riddick's: Senate Chamber, Use of Chamber | `82ec491b-fded-4e37-80d6-7f1144f02d01` |
| [`chapters/senate-legal-counsel/`](chapters/senate-legal-counsel/) | Riddick's: Senate Legal Counsel | `c3c08e80-026e-4867-b71d-c6896f66c4ae` |
| [`chapters/senators/`](chapters/senators/) | Riddick's: Senators | `ee0b81c4-239e-4fa2-a569-1f8d4f714314` |
| [`chapters/sergeant-at-arms/`](chapters/sergeant-at-arms/) | Riddick's: Sergeant at Arms | `2462a3e0-434c-4b0a-89eb-7f9ddccf7d54` |
| [`chapters/smoking-in-chamber/`](chapters/smoking-in-chamber/) | Riddick's: Smoking in Chamber | `75c475c6-40b2-4fd1-82e3-edd5e24c1ae4` |
| [`chapters/special-orders/`](chapters/special-orders/) | Riddick's: Special Orders | `0cc64cca-8de5-4217-a298-ff49116b6a60` |
| [`chapters/subpoena/`](chapters/subpoena/) | Riddick's: Subpoena | `a7b30857-b941-4a7b-9c79-8bc18d3b5cd5` |
| [`chapters/sunday-sessions-of-senate/`](chapters/sunday-sessions-of-senate/) | Riddick's: Sunday Sessions of Senate | `efca191f-9cb2-42d3-a7f5-3fe3e37fcd19` |
| [`chapters/suspension-of-rules/`](chapters/suspension-of-rules/) | Riddick's: Suspension of Rules | `0266616e-60f4-4350-8b7d-88e411d3b3c3` |
| [`chapters/table/`](chapters/table/) | Riddick's: Table | `30c11d9a-c389-4e7f-aaa1-28296a615100` |
| [`chapters/three-readings-of-bill-and-consideration-of-resolution/`](chapters/three-readings-of-bill-and-consideration-of-resolution/) | Riddick's: Three Readings of Bill and Consideration of Resolution | `c68599c5-e9bb-44c5-9d50-a9677749baaa` |
| [`chapters/titles-of-bills-and-resolutions/`](chapters/titles-of-bills-and-resolutions/) | Riddick's: Titles of Bills and Resolutions | `933a7fb3-a88d-4765-ab93-1680af799836` |
| [`chapters/treaties/`](chapters/treaties/) | Riddick's: Treaties | `09842614-1e90-49c7-bf4f-a8bcd9284da5` |
| [`chapters/unanimous-consent-agreements/`](chapters/unanimous-consent-agreements/) | Riddick's: Unanimous Consent Agreements | `dbec1216-e773-4cc5-ac96-2ca0e0db75b2` |
| [`chapters/unfinished-business/`](chapters/unfinished-business/) | Riddick's: Unfinished Business | `2734112d-4118-4aba-9580-a8856a74a40c` |
| [`chapters/vetoes/`](chapters/vetoes/) | Riddick's: Vetoes | `86738574-ff6c-4c4d-9488-ce5db3d9683f` |
| [`chapters/vice-president/`](chapters/vice-president/) | Riddick's: Vice President | `c7da5555-5dea-4d56-a2fa-aa250106abaa` |
| [`chapters/voting/`](chapters/voting/) | Riddick's: Voting | `45c62f4d-f703-490f-9afe-158b5bee0eab` |
| [`chapters/washingtons-farewell-address/`](chapters/washingtons-farewell-address/) | Riddick's: Washington's Farewell Address | `cad506b1-bb5e-4b66-814a-ea323da162e7` |
