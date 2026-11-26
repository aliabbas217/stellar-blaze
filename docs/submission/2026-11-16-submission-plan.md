# Submission plan: deck, documents and video (2026-11-16)

Owner: the architect (Claude) for Ali Baig. Status: plan v1, written Mon 16 Nov. Nothing here changes a lock, a result file, a model or an ADR. Every number in every artefact is bound to a committed result file by the ledger in section 7; nothing is typed by hand.

## Amendment 1 (Mon 16 Nov, afternoon): the organisers' real form and template supersede the secondhand assumptions

Source: the Project Submission page pasted by Ali, and the reference template `[PUB] Future Health Digital Innovation Challenge _ Submission Template.pptx` (16 slides, 16:9, Outfit font, in Downloads). Where this amendment and a later section differ, this amendment wins.

**Verified facts.**
- **Deadline:** 20 Nov 2026, 23:29 IST, which is 22:59 in Karachi. The page showed "closing in 4 days 7 hours 13 minutes" on Monday afternoon.
- **The deck:** "It is mandatory to use the reference PPT to submit all the requirements mentioned in the template." Upload is **PDF only, up to 5 MB**.
- **Fields:** Challenge (select); solution summary (2,000); solution stage (select); what has been built (1,500); technology type (tick boxes: AI agent, Machine learning, Software application, Analytics, Wearable, Sensor, Connected device, Other hardware); prototype or deployment link (required, 1,024); deck upload; conflict-of-interest declaration (tick all that apply, or "None"); software, hardware or both; demo video link (1,024).
- **The video:** a link to YouTube, Vimeo, Google Drive or similar that is "viewable by anyone who has it", under 3 minutes, "show what your solution does and how it works".
- **There is an AI evaluation score.** The page ends with "How accurately does the AI evaluation score reflect your latest submission?" (1 to 5). So a model reads the submission, and the submission can be revised ("your latest submission").
- **Technology type to tick:** Machine learning, Software application, Analytics. Not "AI agent": the product has no agent. Software, not hardware.

**What changes.**
1. **Write for a machine reader as well as a human one.** Use the template's headings and order exactly; put each claim next to its evidence; keep every table and number as real text (the PDF must carry a text layer, never a slide rasterised to a picture); give every image a text caption that carries what the image shows; make the demo link's first screen state the judge's path in plain text. Never write hidden text or instructions aimed at a model: everything on the page is written for people, and a model reading it sees the same thing.
2. **Submit a complete first version early** (target Wednesday evening), read the AI score and its feedback, and improve before Friday. Ali must confirm that the dashboard lets him edit and resubmit before the deadline and that the score is shown. If resubmitting is not possible, the first submission is the final one and Thursday is the date.
3. **The deck is the template, filled.** The slide map below replaces section 9. Continuation slides marked "(continued)" may follow a template slide where the evidence needs room; the "Additional Slide" carries the six-criteria scorecard and the links.
4. **The video is under 3 minutes** and hosted where anyone can open it without an account. Its description repeats the demo URL and carries the narration as a transcript.
5. **Two template slides are now compliance documents:** data sources and the legal right to use them (slide 8, master text in `data-sources.md`), and pre-existing IP and third-party materials (slide 13, `third-party.md`). Both state what is verified and what is not.

**Slide map (template order; status Mon 16 Nov).**

| # | Template slide | Our content | Master text | Status |
|---|---|---|---|---|
| 1 | Title: team name, size, problem statement | Stellar Blaze; 1; Challenge 07, Climate-Resilient Worker Health; the through-line | this plan | To build |
| 2 | Team members | Name, country, role, organisation, age confirmation | Ali to confirm the organisation line | Needs Ali |
| 3 | Team capability summary (max 1,000 characters) | Relevant capability, shown by the build; tools disclosure | `third-party.md` section 2 | To write; needs Ali's decision |
| 4 | Architecture or workflow diagram | One pipeline picture plus a text legend: data, corrector, zone engine, planner, independent validator, governance, API, installable app, hosting boundary | ADRs | To draw |
| 5 | Target users and intended outcome | Worker, supervisor, regulator and judge; the outcome per user | Challenge text | To write |
| 6 | How will success be measured | The statement's item-6 measures with how each is measured in a pilot, and what we already measure | Evaluation report | To write |
| 7 | Evidence supporting the approach (plus continuation) | The scoreboard, the plan scoreboard with its rest cost, forecast skill and ranges, the pre-registration; citations | Ledger, evaluation report | To build from the ledger |
| 8 | Data sources and legal right to use them | The table in `data-sources.md` | `data-sources.md` | Drafted; three open actions |
| 9 | Risks and safeguards | Privacy, security, bias, explainability, misuse, human oversight, failure modes; the limits, in the section-5 voice | ADR 0054, 0065, 0072; evaluation caveats | To write |
| 10 | Hardware requirements | Software only; optional site sensors are a pilot step | none | One line |
| 11 | Login or guest | No login: the demo opens as a guest; the judge's path | ADR 0062 | To confirm on the deployed build |
| 12 | Path to pilot and scale | Stakeholders, integration, regulatory needs, timeline, sustainability, cost per worker-month | ADR 0070, 0072; the roadmap | To write |
| 13 | Pre-existing IP and third-party materials | The inventory in `third-party.md` | `third-party.md` | Drafted; scans repeat at freeze |
| 14 | Conflict-of-interest declaration | Ali's answer to the same checklist as the form | none | Needs Ali |
| 15 | Additional slide | The six-criteria scorecard, the demo URL, the video link, the repository | section 3 | To build |

**Deck production (resolved, same day).** Claude Slides was rejected (the template is mandatory) and so was Google Slides through the connector (every image would pass through the model as text, and the files would go to Ali's Drive). The deck is built locally: `tools/render_deck.sh` fills the organisers' PPTX from the rendered deck text (`tools/build_deck.py`, python-pptx), exports it to PDF with a portable LibreOffice 26.8.3 kept in `D:	ools\libreoffice` (SHA-256 checked against the winget manifest, nothing installed system-wide; the template's font Outfit, SIL OFL, sits in its own fonts folder), and runs `tools/check_deck.py` (5 MB limit, a text layer on every page, every template heading present, page previews to look at). The organisers' template is copied to `D:	ools\deck-work	emplate.pptx`, outside the repository. First full render, 16 Nov: 19 pages, 0.70 MB, all checks passing. Product screenshots and the demo and video links are the remaining placeholders; the lint's `--final` mode fails while any placeholder or UNVERIFIED marker remains.

## 1. The standard, and the test we will hold ourselves to

Ali's restaurant lesson: everything was good, and when he sat down to write two lines about it nothing was out of the ordinary. Competent is not memorable. A top-three place across all ten challenge statements needs one thing a judge cannot un-see, plus a package so clear that nobody has to work out why we should win.

**The two-line review test (the acceptance test for the video and the deck).** Show the finished video, cold, to two people who know nothing about the project (Lubna is one; a non-technical friend is the other). Ask each to write two lines as if posting a review. If either review could be written about any heat app ("a useful dashboard for workers"), the cut fails and we re-cut. A pass names a specific thing: the hours the ban does not cover, the receipt behind a number, the refusal, the Urdu sign.

## 2. What the organisers asked for (verified) and what is still unknown

Verified from the captured event page, FAQ and T&C (`D:\dev\future-health-challenge\research\raw\`):
- A working prototype by 20 Nov, with **technical documentation and a clear statement of assumptions, dependencies and limitations**. "Full requirements are shared when you register."
- **Declare every data source**; use only data we have the right to use; avoid unneeded personal data.
- May be asked to share the code base for evaluation. IP stays with the team.
- Six criteria, no published weights, in this order: health impact and clinical relevance; technical depth and architecture; working solution and demonstration quality; responsible AI, safety and data governance; scalability and deployment readiness; commercial viability and path to pilot. The page says: "Impact first. Then proof that it works."
- Top three are "selected solely based on evaluations"; no pitch round before selection is documented. The T&C's 7-minute demo plus 3-minute Q&A applies to shortlisted teams. **The package must work with nobody in the room; a live pitch is second.**
- T&C: no third-party copyrighted content in the submission (so no commercial music, stock footage or fonts without a licence); no falsehoods or misrepresentations (so the claims discipline below is also a rules compliance matter).

**Unknown, and Ali holds the answer:** the real submission form (secondhand it is: solution summary 2,000 characters; solution stage; "what has been built during the challenge" 1,500 characters; technology type; prototype or demo link; deck upload; software, hardware or both; demo video link, YouTube public or unlisted). Any video length, deck page or file-size limit stated on the registered dashboard or in the recorded Thursday sessions. Until Ali pastes the form, the drafts target the secondhand fields.

## 3. The judge map: every criterion answered in one line, with a place to click

This table is slide 13 of the deck, the top of the README, and the closing card of the video. A scorer clicking a mark under a question should never have to hunt.

| # | Criterion | The one-line answer | The artefact a scorer opens |
|---|---|---|---|
| 1 | Health impact and clinical relevance | Warns the hours the ban leaves uncovered and turns each warning into the regulator's own work-rest cycle; every action traces to ADOSH-SF CoP 11.0 | Scoreboard row, policy-to-clause table |
| 2 | Technical depth and architecture | A learned forecast correction with honest ranges, a rule planner, and an independent validator, tested once on a summer we committed to before running it | Evaluation report headline table, reliability diagram |
| 3 | Working solution and demonstration quality | A live URL with no login and a five-click judge's path; the replay runs on frozen real data | The replay screen |
| 4 | Responsible AI, safety and data governance | No employer path to individual health data: a request is refused, logged and shown to the worker; the model never sets a rule or a threshold: fixed zone rules read its range, and a supervisor signs off | The refusal screen, the access matrix |
| 5 | Scalability and deployment readiness | One modular core; production data path with a licence that allows commercial use; designed for Azure UAE North (the public demo runs in France Central: never claim in-UAE hosting for the demo); infrastructure as code | The architecture diagram with the in-country boundary, labelled as the design |
| 6 | Commercial viability and path to pilot | One site group, one summer, the statement's own item-6 measures as KPIs; a buyer, a regulator route, a cost per worker-month | The pilot plan |

## 4. The awe design

**Through-line (one sentence, used everywhere):** Heat stops work in the UAE on a legal clock; Stellar Blaze turns tomorrow's forecast into a checked, worker-first work-and-rest plan, and every number comes with its receipt.

**What the judges should feel, in order, and the beat that earns it** (extends the demo story of 15 Nov; the beats are unchanged, the order and the framing are sharpened):

| Feeling | Beat | Why it is real |
|---|---|---|
| Scale | The 3D heat field of real forecast data over the UAE (2D fallback), dropping to one airport | Real ECMWF forecast, ADR 0037 |
| A fact they did not know | The count of worked hours in the High-risk zone that a midday ban leaves unwarned (about 250 in summer 2026 at Abu Dhabi airport, with its interval and definition) | `policy_scoreboard.json`, truth by observation-derived zone |
| Respect | "We published the test before we ran it." The pre-registration, the lock, the one run | Protocol, lock and go-marker hashes in the evaluation report |
| Proof, not claims | The scoreboard races four policies; tap a number and its receipt opens (protocol line committed before the results, script, commit, file hash) | Proof chips generated from `provenance` blocks |
| Problem solving | The supervisor tries a plan and the law checker refuses it, citing the article | Planner plus independent validator, real 422 |
| Humanity | One big sign, in Urdu, right to left; "I feel unwell" in three taps that send nothing | ADR 0065; six locales, machine-translated and labelled |
| Trust | An employer asks for a worker's health data, is refused, and the worker sees the logged attempt | Live 403 `individual-data-refused`, hash-chained audit (ADR 0054) |
| Promise | One page: what a pilot summer and a modest budget buy | Roadmap, ADR 0070 and 0072 |

**Optional beat, only if the real-phone check passes and is measured:** the supervisor presses Stop and a second phone, in Urdu, shows the stop. If push is unmeasured by Wednesday evening, the in-app crew relay is shown instead and the wording stays "within a few minutes" (ADR 0072 amendment: never "immediately", and never "within about two minutes" before a measured figure exists).

## 5. How we state limits: openly, calmly, never leading with them

Ali's instruction: state limitations openly, but do not put weaknesses in the judges' faces. The rule that satisfies both:

1. **Placement.** Limits never appear in a headline or in the first two slides or the first 90 seconds. They appear in three fixed places: (a) small print under every number that needs it ("airport station, not a worksite"; "assumed crew of 20"; "derived truth, not a certified reading"); (b) one calm slide near the end, framed as "What the evidence says, and what a pilot proves"; (c) the required limitations document. A scorer who looks for them finds them in seconds. A scorer who does not is not misled, because the small print travels with the number.
2. **Wording.** Each limit is paired with the step that closes it ("one test summer; a pilot summer with on-site sensors and worker-reported outcomes is how this becomes a health claim"). We describe what the evidence supports, not what it lacks. No apology, no hedging adverbs, no "unfortunately".
3. **Never hidden.** The scoreboard shows all four policies including the ones we lose to on a column (the naive rule misses fewer danger hours at the price of more false alarms; raw ADOSH raises fewer false alarms and misses more). We present that as a dial the employer sets, which is what it is. Anything the claims table lists as "not allowed" stays out; anything a hostile reader could find in a file we link must already be in our own text.
4. **Words we never use** (claims table, evaluation report section 7, demo story): "catches 90% of danger hours", "calibrated probabilities", "beats every policy", "beats ADOSH", "works at any airport", "untouched 2026", "tamper-proof", "restricted members are protected", "immediately" for a stop push, "minutes avoided", "illness prevented". The lint in section 7 fails the build on them.

## 6. The package

| # | Artefact | Where it is used | Source of content | Status (16 Nov) |
|---|---|---|---|---|
| A | Form text: summary (2,000 characters) and "what was built" (1,500) | The first thing a scorer reads | Ledger plus this plan | Draft v0 in `2026-11-16-form-text-draft.md` |
| B | README top: the section-3 table, the five-click judge's path, one-command run | The repository front door | This plan, ADR index | Not started |
| C | Required documents: `docs/submission/` results, governance and safety, architecture and deployment, pilot plan, **limitations (assumptions, dependencies, limitations)**, **data-source declaration**, judge access | Evidence the scorer can open | Evaluation report, ADRs, I1 runbook | Not started; the data declaration does not exist yet and is mandatory |
| D | Deck: 13 slides plus appendix, exported to PDF and PPTX | "Solution deck upload" | Ledger, real screenshots from the deployed app | Not started; outline in section 9 |
| E | 3-minute public video with burned-in English captions | "Demo video link" | Script in section 8, scripted capture of the deployed app, Ali's voice | Not started |
| F | Live-pitch fallback: the same story in 7 minutes plus a recorded fallback | If a jury slot happens before or at GITEX | Video script extended | After A to E |
| G | The numbers ledger and the claims lint | Everything above | B3 result files, evaluation report | Section 7; build first |

## 7. Numbers discipline: the ledger and the lint (built first, so nothing else can drift)

- `docs/submission/numbers.json` is generated by a script that reads only the committed result files (`artifacts/eval/2026/*.json`, `artifacts/eval/dev/*`, the lock and run metadata) and writes each headline number with its source path, key, rounding and the label that must travel with it (REAL, REAL weather plus assumed crew, SIMULATED, ASSUMED). The deck, video script, form text and documents use `{{ledger.key}}` slots and are rendered from it.
- `lint_claims` scans every submission text for (a) the banned phrases in section 5, (b) any digit sequence that is not in the ledger or on a short allow-list (dates, counts of slides), and (c) any ledger number used without its required label or paired figure (for example violation minutes without the rest cost beside them; "6 of 7" without "at theta 0.30" and the naive rule's "7 of 7"). A failure blocks the export.
- Anything not in a file is not said. A number the ledger cannot supply is cut, not rounded from memory (the withdrawn "58%" line is the precedent).

## 8. The video (3:00 hard cap; target 2:50)

**Superseded in order, 2026-11-18 (script v2, owner decision D10).** The table below is the v1 intent. The script now follows the redesigned app's story order: cold open, the product (front door, crew plan with Stop and Undo, the worker's phone in Urdu), the evidence (the scoreboard, with a plain line that the regulator's own zones raise fewer false alarms and miss more danger hours at the protective setting, and that at the balanced setting the two cannot be told apart), the pre-registered day with the law checker, the boundary (the refusal), the roadmap, the close. 2:53 in total, 317 words, no beat above 131 words a minute. The source is `2026-11-16-video-script.tpl.md`; the v1 order is `video-script-v1.tpl.md.orig`. The capture list changes with it: the front door and the crew screen come first, and the scoreboard recording must show the regulator's-zones bar.

**Method.** Scripted, repeatable capture of the deployed app with Playwright (1080p, fixed viewport, fixed replay clock), so every shot can be re-taken after a fix; Ali records the narration in his own voice (a human voice, no synthetic narration, no voice cloning); burned-in English captions; no music unless it is CC0 with its licence filed in the repository; the cold open uses the 3D field, with the 2D fallback tested. The target is about 380 spoken words (roughly 150 words a minute with room to breathe).

| Time | Beat | On screen | Voice (draft intent; final wording is generated from the ledger) |
|---|---|---|---|
| 0:00-0:12 | Cold open | Black, one line, then the 3D field rising over the UAE, then one airport | "Last summer at Abu Dhabi airport, about two hundred and fifty working hours were in the High-risk zone. A midday ban does not cover them." Small print: definition, margin, truth source |
| 0:12-0:25 | The promise | Title and the through-line | "Stellar Blaze turns tomorrow's forecast into a checked, worker-first plan, tonight." |
| 0:25-1:05 | The scoreboard | Four policies, counters ticking; tap a number; the receipt opens, with the commit date before the results | "We played summer 2026 back against the airport's own observations, using only a forecast made a day ahead (the numbers shown are lead 1; the 'evening before' stamp is reserved for the lead-2 row, per the claims table), and we committed to this test before we ran it. Warn nothing, warn everything, or trust the raw zones: each has a cost. This is ours, and the dial is yours." |
| 1:05-1:35 | The day and the plan | 14 June chart; the supervisor's crew plan; try a plan; the checker refuses with the article; Stop work; Undo | "On the hardest day, the forecast and the plan; then a supervisor tries a six-hour run and the law checker says no, and cites the article." |
| 1:35-2:00 | The worker | Phone, Urdu, right to left; the sign; "I feel unwell" | "A worker sees one sign. In their language. Unwell sends nothing to anyone." One quiet line: machine-translated, awaiting native review |
| 2:00-2:25 | The refusal | Employer role asks for a worker's health data; refused; the worker's phone shows the attempt | "The employer asked. The system said no, wrote it down, and told the worker." |
| 2:25-2:50 | The promise | One-page roadmap | "One summer, one site: a pilot is how this becomes a health claim. These are the next steps and what they need." |
| 2:50-3:00 | Close | Every number opens its receipt; the URL | Close line and the address |

Acceptance for the video: it passes the two-line review test; a stranger can name two specific things; every figure on screen is in the ledger; the captions match the voice; the URL in the closing card loads without a login.

## 9. The deck

Serious and adult in tone (the competition-UI feedback applies): the product's own visual system, real screenshots from the deployed app (not mock-ups), one idea per slide, the headline on every slide is a sentence that states the point.

1. Cold open: the number and the through-line.
2. The problem on a clock: the ban's two and a half hours against the hours that are dangerous.
3. What we built: one pipeline, three audiences (worker, supervisor, regulator and judge).
4. The test we committed to: the pre-registration, the lock, the one run (a timeline).
5. The scoreboard: four policies, both thresholds, the dial.
6. The plan, with its cost beside it: violation minutes down, rest added shown with them.
7. The forecast and its honest ranges: one chart.
8. The product: real worker and supervisor screens.
9. Worker-first by architecture: the refusal, the audit chain, the unwell flow.
10. Field-ready: faults, offline, six languages.
11. Scalable and deployable: in-country boundary, production data path, cost per worker-month (labelled computed, with its assumptions).
12. What the evidence says, and what a pilot proves; what a budget buys.
13. The scorecard (section 3) and the way in (URL, five clicks).

Appendix: the pre-registration detail, the data-source declaration, the architecture diagram, the ADR index, the claims ledger.

## 10. The documents (`docs/submission/`)

Each begins with its answer in two sentences and a link to the evidence, then the detail. `limitations.md` is the organisers' required statement of assumptions, dependencies and limitations, written in the section-5 voice. `data-sources.md` declares every source (what, why, licence, access date, hash) and states that no personal or real worker data is used. `judge-access.md` is the five-click path, the demo reset, the offline behaviour and the known cold start.

## 11. Schedule (Karachi time)

| When | What | Gate |
|---|---|---|
| Mon 16 | This plan; the ledger and lint; form text v0; data-source declaration; limitations v0 | Ali pastes the real form fields |
| Tue 17 | Documents B and C; deck v1 on prototype and gate imagery; video script v1 and shot list; scripted-capture harness | Script reads under 3:00 aloud |
| Wed 18 12:00 | Feature freeze. 14:00: capture real screenshots and clips from the integration build; deck v2; the ledger re-run | Lint passes |
| Wed 18 evening | Deployed URL checked end to end; real-phone push check if Ali can; the first rough cut | Two-line review test on the rough cut |
| Thu 19 | Narration, edit, captions; deck export to PDF and PPTX; a cold read of every document by a fresh agent for factual errors | Internal deadline 19 Nov |
| Fri 20 | Submit in the morning; verify the saved submission, links and the video from a logged-out browser | Done |

## 12. Risks and fallbacks

| Risk | Fallback |
|---|---|
| The 3D field or any WebGL beat fails on a judge's machine | 2D fallback is the tested default for the video; the live page degrades the same way |
| The deployed demo is cold or down when a judge opens it | Cold-start line on the first screen, warm window 18 Nov to 11 Dec, a recorded walkthrough linked beside the URL |
| Real-phone push is unmeasured | The optional beat is cut; the wording stays "within a few minutes" |
| The form has limits we have not seen | Section 2: the drafts are short; every artefact has a short and a long form |
| A number drifts between artefacts | One ledger; the lint blocks the export |
| Narration slips | A scripted-capture video can be re-cut in under an hour; the script is the master |
| Judges read only the first screen | The summary and the first 12 seconds carry the through-line and the hook |

## 13. What I need from Ali

1. The real submission form fields, and any video or deck limits (paste or screenshot from the dashboard; anything said in the recorded Thursday sessions).
2. Confirm that he records the narration in his own voice.
3. Confirm the team line (name and role) may appear in the deck and form text, with no clinical consultant named.
4. The code-sharing decision (the repository link, or a statement that code is available on request).
5. Whether the clinical consultant's review will complete before Thursday; if not, "Not clinically reviewed" stays, framed as a next step.
