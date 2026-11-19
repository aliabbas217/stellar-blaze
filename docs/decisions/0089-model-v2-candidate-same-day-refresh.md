# ADR 0089 (draft): A model v2 candidate that cuts false alarms with the morning's observations; v1 stays the released model

- **Status:** **Draft, proposed by the implementer of the model v2 work; not accepted.** Nothing is wired into `serving_path`, the replay or the website. v1 (`corrector-20261114-d327987-6edafa`) remains the released model until the controller and Ali decide.
- **Date:** 2026-11-19
- **Deciders:** the controller and Ali Baig (the implementer proposes, and recommends below)
- **Supersedes / superseded by:** none. Builds on [ADR 0070](0070-validation-rotates-clusters-not-summers.md) (the design of the next model: leave-one-summer-out, 2027 as the prospective test); explains a limit of [ADR 0007](0007-ml-quantile-corrector-conformal.md) and [0018](0018-cut-drn-comparator.md) (a bigger learner does not help; information does).
- **Evidence:** `docs/research/2026-11-19-model-v2-plan.md` (Amendment 3 committed as `0ca80bb` before any round-2 score); `docs/research/2026-11-19-model-v2-bakeoff.md` (round 2, sections R0 to R10); `artifacts/eval/dev3/release_round2.json`, `frontier_round2.*.json`, `fa_table_round2.*.json`, `d1_false_alarms.1.json`, `latency_samples.json`, `policy_scoreboard.v2.json`. Every number below is from those files and carries the label **development, leave-one-summer-out; not pre-registered; 23 candidates tried**.

## Context
Ali asked (2026-11-19): "How can we bring down the false positive rate? I need a solution." Round 1 of the bake-off (14 candidates and variants) found that no candidate cleared the release rule and that a bigger learner does not help: the bottleneck is information, not capacity. Round 2 (9 more variants, Amendment 3) tested four mechanisms. What the data say:

- **H-A, same-day information: supported.** The morning of the shift has already revealed part of the day's forecast error (hours 02-05 UTC are observed by 06:00 UTC). C8 (C3's features plus six same-day features) cuts the false-alarm hours needed for a detection rate of 80% by 24% [18%, 29%] and for 90% by 21% [17%, 25%] against the raw rule (8 airports pooled, lead 1, hours per summer: 1,044 to 797, and 1,791 to 1,409). **A one-line rule on the same observations (C0N, no model) gets 7% and 7%**, about 30% of it; C8 is still 16% to 18% below C0N in false-alarm hours. At OMAA, the website's airport, neither does anything established (C8 +2% [-11%, +16%] and 0% [-10%, +13%]).
- **H-C, hourly flicker: not supported.** A 3-hour smoothing of the score adds false alarms (C0: +69 h per summer [+32, +95] at 80%).
- **H-D, variance: partly.** 500 joint samples instead of 50 cut C3 by 54 h [19, 84] and C8 by 43 h [21, 70] per summer at 80%; a blend with the raw WBGT did not cut false alarms pooled.
- **H-B, near misses: half.** Under half of the raw rule's false-alarm hours are within 10 W/m2 of the High edge (44% at the balanced budget, 31% at the protective one, 8 airports); 37% to 54% sit next to a true danger hour; 42% to 64% fall at 06-08 UTC, the morning ramp.

The release rule (plan section 8, unchanged, OMAA safeguard included) is cleared by **one** candidate: **C9b**, the equal-weight rank average of C8 and the raw WBGT (isotonic probability, nested out-of-fold). It uses the morning's observations. (a) POD above C0 at matched false-alarm hours: +0.058 [+0.045, +0.071] balanced and +0.031 [+0.026, +0.037] protective, 8 airports, positive in all three summers; OMAA pooled +0.0625 and +0.0172. (b) ECE below C1's in every summer (0.0442 vs 0.0609, 0.0124 vs 0.0199, 0.0483 vs 0.0510). (c) No CRPS regression (C8's forecasts are better than C1's at every lead and summer: T by 0.04 to 0.08 C, Td by 0.10 to 0.22 C). (d) CPU, 50 samples: 0.65 s for one 98-row request in one process against the planner's 3 s (ADR 0011). In false-alarm hours it needs 19% [15%, 23%] and 19% [16%, 22%] fewer than the raw rule pooled, and 12% [5%, 23%] and 8% [1%, 18%] fewer at OMAA.

## Options
1. **Do nothing; keep v1.** No risk; the false-alarm rate stays as measured (v1 is below the raw frontier at OMAA).
2. **Propose C9b as v2 (recommended for preparation, not for release now).** The only candidate that clears the whole rule; it is the one that also repairs OMAA.
3. **Propose C8 or C8@500 instead.** They cut more false alarms pooled (C8@500: 28% and 24%) but C8 misses the OMAA safeguard by 0.0008 POD at the protective budget, and C8@500 fails clause (b) (2025: 0.0218 vs 0.0199) and clause (d) (500 samples cost 5.9 s for 98 rows in one process, against 3 s; it would need parallel solving, not measured in the serving path).
4. **Wait for summer 2027** (the prospective test) before shipping anything that uses a same-day input.

## Decision (proposed)
Recommend **option 2 as preparation, with option 4 as the gate for any release or website claim**: the candidate is built (a hash-locked directory under `artifacts/eval/dev3/v2_candidate/`, a development scoreboard, this ADR), not served. Reasons: 23 candidates were tried on three summers (a pass is necessary, not sufficient); the 2026 ECE margin of clause (b) is small; the model has not been checked at a new airport (C3's own check was worse than the raw forecast at held-out airports); the thresholds for a policy are not registered. If the controller and Ali choose to show it on the website before 2027, the claim wording is "using the morning's observations (a same-day refresh at about 10:00 local)" and the label stays "development".

## Serving contract (what shipping would need; none of it exists in code)

**Which requests it applies to.** A forecast row whose valid date `D` is today in UTC and whose request time is at or after 06:00 UTC of `D` (10:00 Gulf time). Every other row (valid dates after today, or a request before 06:00 UTC) is served exactly as v1 serves it today. The model never sees a morning that has not happened.

**Which observations it needs, and when.** For each station of the request, for UTC hours 02, 03, 04 and 05 of `D`: the hourly observed 2 m temperature, dew point and 10 m wind, binned exactly as the training truth was binned (the METAR nearest to the hour; a report at HH:50 belongs to HH+1; so the value of hour 05 rests on reports issued by 05:30 UTC and is complete half an hour before the 06:00 UTC issue time). It also needs the lead-`L` IFS forecast values of the same station for the same four hours (the `previous_day<L>` values the forecast table already carries for each served lead `L`), because the error is observed minus the forecast of the vintage being corrected.

**What it computes.** For each lead `L` served for date `D`: `sderr_{t,td,wind}`, the mean over the available hours of observed minus the lead-`L` forecast, and `s5err_{t,td,wind}`, the same error at hour 05 alone. A variable is averaged over the hours where both observation and forecast are finite.

**What the planner returns when they are missing (fallback, never a failure).** If any of the six features is null for a station (the three means need at least one hour of T, Td and wind; `s5err` needs hour 05), the planner serves that station's rows with v1, unchanged, and says so in the row's provenance ("morning observations unavailable: v1"). It never fails the request, never fills a missing observation and never serves the refresh model with a null feature. In the historical data this fallback would have been taken on 0.12% of station-days at leads 1 to 3 (`sderr_t`, `sderr_td` and `sderr_wind` are null together on 12 of 10,008 station-date-leads, that is 4 station-days; Dubai Al Maktoum 0.48%, Dubai 0.24%, Ras Al Khaimah 0.24%, the others 0%); a live feed outage would take it for every station until the feed returns. The fallback has to be exercised by a test before any wiring.

**What it does not change.** The truth is still the observed state; the zone engine, the ruleset `ae-heat-2026.1`, the margin of 7 W/m2 and the ban weights are untouched. A v2 policy needs its own registered thresholds (v1's thetas 0.30 and 0.45 were selected for v1's probabilities and are not re-tuned in the development scoreboard).

**What it costs.** One more join of at most six numbers per station and lead; the cost of the number of joint samples is reported in the bake-off (section R8).

## Consequences
- **If adopted later:** one new input (the morning's hourly observations, binned as the training truth) and one new join per request; the zone engine, ruleset and margin are untouched; a v2 policy needs its own registered thresholds (the development scoreboard reuses v1's thetas 0.30 and 0.45 un-retuned: at OMAA 2026, lead 1, P3 protective 27.5 missed / 198.0 false-alarm hours against v1's 45.5 / 183.5, P3 balanced 62.5 / 91.5 against 96.5 / 73.5; P0 to P2 equal the committed v1 board exactly; this is not a same-detection comparison, the frontier tables are).
- **Cost of being wrong:** the gain at OMAA rests on 3 site-summers and the interval at the protective budget is [0.002, 0.032]; the pooled gain is eight airports, about 4.4 independent sites; the morning's observations may be absent in production more often than in the gold data (4 station-days of 3,336, 0.12%).
- A day-ahead result stays untouched: the day-ahead candidates (C3@500, C9a) cut false alarms by 17% to 18% and 14% to 17% pooled, fail OMAA or clause (b) or (d), and are not proposed.

## Revisit trigger
Summer 2027 (the prospective test, with the thresholds registered first); a pilot site with its own sensor; a corrector latency budget (so clause (d) is not judged against the planner's whole-request ceiling); a third AIFS summer (C10, C8 plus AIFS, two folds only: +0.082 / +0.048 pooled, OMAA protective -0.006).

## Links
[ADR 0070](0070-validation-rotates-clusters-not-summers.md) · [0007](0007-ml-quantile-corrector-conformal.md) · [0011](0011-heat-aware-planner.md) · [0018](0018-cut-drn-comparator.md) · [0020](0020-cut-aifs-feature-corrector.md) · plan Amendment 3 · bake-off round 2
