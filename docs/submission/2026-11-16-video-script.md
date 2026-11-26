# Video script v3: template (2026-11-20)

Three minutes, hard cap; v3 targets 2:55 at most and adds the cost of protection and the measured next step. v2 follows the story order of the redesigned app (problem, product, evidence, day, boundary; ADR 0076) and adds the regulator's-zones line the owner approved (decision D10): the product comes before the numbers, and the evidence says plainly where the regulator's own zones do better. Every number is a ledger slot; the rendered script is `2026-11-16-video-script.md`, and the timing is in `video-script-timing.txt`. Edit this template, never the rendered file. `VO:` lines are the narration Ali records in his own voice; `SCREEN:` lines are what the scripted capture shows; `PRINT:` lines are the small print that stays on screen under a number. Wording that depends on a screen not yet captured is marked `(CHECK ON CAPTURE)`. The v1 order is kept in `video-script-v1.tpl.md.orig`.

### 0:00-0:12 Cold open
SCREEN: black; one line of text; then the 3D heat field rises over the UAE and drops to a single airport pin (OMAA). 2D fallback tested.
VO: Last summer, at Abu Dhabi airport, about 250 working hours were in the High-risk zone. A midday ban does not cover them.
PRINT: Hours that station observations (a derived heat-stress truth) put in the ADOSH High zone, summer 2026, working daytime; 95% interval 192 to 316; airport station, not a worksite; zone margin 7 W/m2 assumed.

### 0:12-0:46 The product
SCREEN: the front door with its four tiles; tap "I run a crew"; tonight's plan, the crews listed worst first; Stop work on one crew, then Undo (CHECK ON CAPTURE); cut to a phone in Arabic, right to left: the day's sign with its one line, "Work 20 min, rest 40 min in shade", then "I feel unwell".
VO: This is Stellar Blaze. Every evening it turns tomorrow's forecast into a work-and-rest plan for each crew. The crew lead sees which crew heats up first, and can stop work with one tap, and undo it with another. Each worker gets one sign in their own language. Here it is in Arabic, right to left. And "I feel unwell" takes three taps and sends nothing to anyone.
PRINT: Demo site, made-up crews and people; workers never need an account; machine translation, not yet reviewed by a native speaker.

### 0:46-1:32 The evidence
SCREEN: the scoreboard for summer 2026 (OMAA, lead 1): the policies as points on one trade-off line and their false-alarm hours; counters tick as the replay runs; the regulator's zones highlighted for a beat; then one tap on "Where from" opens the plain story and, under "For auditors", the receipt.
VO: We replayed summer 2026 against the airport's own readings, using only forecasts made a day ahead, after writing down how we would be judged. The midday ban alone warns on none of those hours. A fixed threshold catches 92% of them, but raises about 280 hours of false alarms. The regulator's own zones raise about 75, and miss 81 danger hours. Our strict setting misses 46 and raises 180. Every policy trades one for the other, and ours sits on the same line as the zones, not above it. What we add is the dial: the employer chooses where on that line to stand.
PRINT: Hour-weighted, REAL weather, assumed crew of 20; the fixed rule is WBGT at or above 32 C on the raw forecast; the regulator's zones are the ADOSH zones on the raw forecast; ours is shown at the protective setting, theta 0.3; at the balanced setting, theta 0.45, ours misses 96.5 hours and raises 73.5 against the regulator's zones' 80.5 and 74.5, with overlapping likely ranges; the counters show exact hours and the receipt shows their 95% intervals.

### 1:32-1:56 The price of protection
SCREEN: the plan scoreboard for summer 2026: rule-violation minutes and rest added, side by side, for the raw-forecast plan and the corrected-forecast plan (CHECK ON CAPTURE).
VO: Protection has a price, and the supervisor sees it. Plan on the raw forecast and a crew still breaks the rules for about 15,000 minutes, with about 20% rest. Plan on the corrected forecast and that falls to about 2,100 minutes, at about 48% rest. Simulated crew, real weather.
PRINT: REAL weather + assumed crew: SIMULATED crew: 20 experienced adults, heavy work, 480-minute shifts, 138 scored days; rule-violation minutes 15,225 against 2,140; rest as a share of scheduled minutes 20.5% against 47.8%; the zone engine and the validator do the protecting, the forecast sets how much rest is scheduled.

### 1:56-2:12 The day
SCREEN: the pre-registered day (14 June) as three lines (the raw forecast as issued, our range, what the station recorded); then "try a plan": a long run without a break is refused with the cited article (CHECK ON CAPTURE).
VO: Fourteenth of June, picked in advance by one rule: the forecast, our range, and what the station recorded. Then a supervisor tries a run that is far too long, and the checker names the article it breaks.
PRINT: One day is an illustration, not evidence of skill; the crew is simulated (SIMULATED crew: 20 experienced adults, heavy work).

### 2:12-2:26 The boundary
SCREEN: the employer role requests one worker's health data; the refusal (403); the worker's phone shows the logged attempt; the access log with its hash chain.
VO: An employer asks for one worker's health record. The answer is no. The attempt is logged, and every worker on the site can see that it was asked.

### 2:26-2:50 The promise
SCREEN: the one-page roadmap: the measured next step, then what a pilot summer and a modest budget buy.
VO: The measured next step is a same-day refresh at about 10:00 local, using the morning's readings. In development it cuts false-alarm hours by about 10% to 11% at seven of eight airports. That is development evidence, and it is not in the product yet. A pilot summer, with sensors on site, is how this becomes a health claim.
PRINT: Development evidence, leave-one-summer-out, not pre-registered, 23 candidates tried; the seven-airport figure was requested after the verdict (post hoc); a same-day refresh, not day-ahead; not tested at a new airport; not in the product; not yet clinically reviewed; one test summer; derived heat-stress truth; no site sensors and no heat-illness outcomes; the demo is hosted in France Central and designed for UAE North.

### 2:50-2:55 Close
SCREEN: the product name, the address, "No login".
VO: Stellar Blaze. Every number has its receipt.
