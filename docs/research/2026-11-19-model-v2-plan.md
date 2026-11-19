# Model v2 bake-off: plan, metrics, selection rule and release rule

- **Written:** 2026-11-19, by the Sonnet implementer of the v2 bake-off, on branch `feat/m2-model-v2` (from `origin/main` `ca004c0`).
- **Committed before:** any candidate was scored on a held-out summer. Later changes are dated amendments at the bottom, never silent edits.
- **Brief:** `D:\dev\_agent-rules\model-v2-brief.md` (Ali Baig, 2026-11-19: "our model is giving too much false positives ... try some other more powerful model ... keep working on it and update it in the website if it becomes better"). Design decided in [ADR 0070](../decisions/0070-validation-rotates-clusters-not-summers.md), "Next model".
- **Honesty clause.** A negative result, reported straight, is an acceptable outcome. A flattering result obtained by touching the test data is not. v1 (`corrector-20261114-d327987-6edafa`) and everything under `artifacts/eval/2026/` stay exactly as they are.

## 1. Label that travels with every v2 number

> **development, leave-one-summer-out; not pre-registered; N candidates tried**

2026 was v1's pre-registered test summer. For v2 it is a **development fold** (ADR 0070). Nothing in this work is a held-out result. The prospective test is summer 2027. The N in the label is the number of candidates and variants actually run, taken from `artifacts/eval/dev3/candidates_tried.json`, which the scripts append to; no failure is dropped.

## 2. What Stage 0 established (all numbers from files under `artifacts/eval/dev3/`)

Stage 0 ran before this plan was written and scored v1 and the raw forecast on 2026, which is v1's own already-run test, not a v2 candidate.

1. **Reproduction.** The repo's own scoreboard code (`inputs_2026`, `warnings_scoreboard`, ruleset `ae-heat-2026.1`, margin 7 W/m2, the released model's sampler) run on the committed `corrected_series_OMAA.parquet` (SHA-256 checked against its manifest) reproduced every missed-danger and false-alarm figure of the committed `policy_scoreboard.json` at leads 1, 2 and 3: lead 1 P1 19 / 276.5, P2 80.5 / 74.5, P3_protect 45.5 / 183.5, P3_balanced 96.5 / 73.5 (`stage0_reproduction.json`, `all_equal: true`). Nothing after this is untrustworthy for that reason.
2. **Real event, OMAA 2026, lead 1** (`stage0_real_event_v1.json`; 1,064 rows, 252.5 danger hours and 765 non-danger hours, 139 days; paired 7-day block bootstrap, 2,000 replicates, seed 20261119): weighted ROC AUC of C0 (the raw forecast through the zone engine, margin swept) 0.898, of v1's P(High or Red) 0.874; the paired difference v1 minus C0 is -0.023 with interval [-0.042, -0.006]. At lead 2 it is -0.027 [-0.048, -0.009]. v1 sits **below** the C0 frontier at both registered thetas: at theta 0.30 v1 has POD 0.820 at 183.5 false-alarm hours, C0 reaches 0.861 at the same false-alarm hours (difference -0.042 [-0.091, +0.011]); at theta 0.45, POD 0.618 at 73.5 hours against C0's 0.676 (-0.058 [-0.144, +0.022]). At lead 2 the differences are -0.087 [-0.133, -0.041] and -0.087 [-0.169, -0.017]. The proxy result of the brief (WBGT >= 32) is **confirmed, not contradicted**, and is slightly stronger on the real event.
3. **A raw-WBGT threshold is a better no-AI ranking than the raw-TWL zone engine** on the real event: AUC 0.906 (C0W, the raw IFS WBGT swept) against 0.898 (C0), OMAA 2026 lead 1. The truth event is defined from TWL, not WBGT, and the raw TWL is still the worse ranker; the reason is not established and is not needed for the decision. The plan therefore carries C0W as a second reference (section 5).

4. **Where v1 loses its ranking** (`stage0_diagnosis_v1.json`; OMAA 2026, exact weighted AUC on the same 1,064 lead-1 hours, paired intervals against C0 or v1): (i) Monte-Carlo noise of 50 samples costs a little: the released model drawn with 500 or 1,000 samples gives AUC 0.881 against 0.874 with 50, and its gap to C0 shrinks from -0.023 [-0.042, -0.005] to -0.016 [-0.034, +0.001]; (ii) the corrected median alone, with no sampling, is already -0.019 [-0.039, -0.001] below C0; (iii) correcting only one variable (the others raw): T costs -0.008, **Td costs -0.025** (the largest, interval [-0.036, -0.012]), wind costs -0.001 (nothing). So most of the loss is in what the corrector does to the dew point, not in the sampling or the wind. This is the data-derived reason for two things in section 5: a direct classifier that keeps the raw ranking signal as a feature (C4), and for not expecting a more flexible learner of the same targets (C5) to fix it. It is a diagnosis on one site-summer, not a claim.

## 3. Folds and what "held out" means

- **Folds.** Leave-one-summer-out over 2024, 2025, 2026; all 8 stations; the models of held-out summer `s` are trained only on the other two summers, each with its own time-blocked calibration window exactly as v1 (`calibration_window = "weeks_4_8_12_16"`: summer days 22-28, 50-56, 78-84, 106-112 are calibration rows, 15 May to 31 August minus those weeks are fit rows, `backend/training/configs/corrector-v1.toml`). Fold statistics (climatology) are fitted on the two training summers only. Nothing of the held-out summer enters any fitted object, including its own earlier days except through C3's recent-error features, which read only the held-out summer's own past observations, dated before the issue date (section 4.3).
- **Which summers an IFS cycle covers.** 2026 is the IFS 50r1 summer (from 12 May 2026). Folds 2024 and 2025 therefore train on one old-cycle summer and the new-cycle summer. This is a property of the data; it is reported, not corrected.
- **Cluster blocking (new-site claim).** Only the finalist, only if time remains: leave-one-cluster-out inside each fold with the cold feature set (no station identity). The regime-(c) check is labelled as such; no new-site claim is made from the main folds.
- **Hyperparameters.** The registered grid (pre-registration 6.1: `num_leaves` in {7, 15} x `min_child_samples` in {200, 1000} x `n_estimators` in {150, 400}, eight configurations). The LightGBM quantile candidates (C1, C3 and the base of C5) use the configuration v1 registered (7, 1000, 150) as fixed in advance, so there is no selection on a held-out summer. The finalist is then re-run on all eight configurations and the spread across them is reported (no selection from that spread). The classifier C4 has no registered configuration: its configuration is chosen **inside the training summers** (inner leave-one-summer-out over the two training summers, weighted log-loss) among the same eight, so the held-out summer never selects it.
- **No tuning on the test summer, no looking before locking.** Metric definitions, budgets and the release rule below are fixed in this file before the first candidate score. Any later change is a dated amendment that says what changed and why; results scored before an amendment stay in the record.

## 4. Data, event and features

### 4.1 Rows and the real event

Scored rows: IFS rows at leads 1, 2, 3 (leads 1 and 2 are the headline), UTC hours 06 to 14 (working daytime), the 8 stations (OMAA, OMAD, OMAL, OMDB, OMDW, OMFJ, OMRK, OMSJ), the season 15 May to 30 September of the held-out summer (139 days). Models are trained on leads 1-7 and hours 02-15 UTC, as v1 (lead is a feature).

The event is the scoreboard's danger hour: the truth effective TWL (observed T, Td, wind with the lead-0 reference radiation and pressure, assumption A2; margin 7 W/m2; the ruleset's withdrawal switch, off) in the High or Red zone of `ae-heat-2026.1` (below 115 W/m2). Every hour carries its ban weight (`ml.scoreboards.ban_weights`: 08 UTC in the ban season weighs 0.5, 09 and 10 UTC weigh 0). Missed hours, false-alarm hours and POD are weighted sums, as in `warnings_scoreboard`. All methods are scored on the **same rows**: truth, raw TWL and raw WBGT finite, the hour worked, and a finite score from every method compared (the count dropped for a missing score is reported).

### 4.2 Data

Gold pairs `D:\dev\sb-task11-run\data\gold\pairs.parquet` (SHA-256 `8124c86c6f3ff55c40184f85be06b54a9ed289cdba1a625347efe4809544a1db`, the file the 2026 lock pins), IFS and GFS rows for C0-C6; AIFS rows for C7 only. Read-only, by this work's own reader (`backend/training/experiments/common.py`), after hashing; the 2026 gate (`open_gate`, `load_test_pairs`) is neither opened nor needed.

### 4.3 Recent-error features (C3): the availability rule

A lead-`L` forecast for valid time `V` (UTC date `D`, hour `h`) is "the value predicted 24 hours before valid time" (Open-Meteo Previous Runs `previous_day<L>`), so its issue time is at or after 00:00 UTC of date `D - L` (hour `h` of that date, or the 00/06/12/18 UTC run at or before it; `h` is at least 2). The Previous Runs issue-time audit (`2026-11-13-previous-runs-issue-time-audit.md`, verdict (c)) could not measure which run feeds `previous_day1`; the rule below holds under every reading that audit considers, because it never needs more than "the issue time is not before 00:00 UTC of `D - L`".

The daily value of a UTC date `X` and hour-block (`early` 02-05, `peak` 06-10, `late` 11-15 UTC, the repo's blocks) is the mean over that date's hours in the block of **observed minus raw IFS forecast** (T, Td and wind; lead-1 IFS rows), complete at 00:00 UTC of `X + 1`. It exists at issue time only if `X + 1` is not after `D - L`, that is `X <= D - L - 1`. The window of size `k` is the dates `D - L - k` to `D - L - 1`; the feature is the mean of the daily values of the dates that have data; an empty window is null (LightGBM's missing branch) and nothing is filled. `k` in {3, 7, 14}. This is the repo's own L3 rule (`history_features`: dates `D - L - 7` to `D - L - 1`) with three windows and no station climatology; it is conservative, because the hours of the issue date before the issue hour are known operationally and are not used.

Guards (both must exist and pass before C3 is scored): (i) `recent_error.causal_violations` recomputes for every feature row the latest source date that fed each window and returns the rows where it is not strictly before `D - L`; (ii) a unit test perturbs every observation dated on or after `D - L` (and every forecast and observation after it) and asserts that the features of the rows are bit-identical, and a second test shows that a deliberately leaky builder (window ending at `D - L`) **fails** the guard.

## 5. Candidates

The ledger counts every row of this table that is run, each variant separately.

| Id | What | Variants (all counted) | Notes |
|---|---|---|---|
| **C0** | Raw IFS forecast through the zone engine; the margin is swept (`115 - raw effective TWL` as the score; margin 7 is the registered P2 policy). No model. | none | The benchmark every model must beat. Not a "candidate tried" for N; it is the reference. |
| **C0W** | Raw IFS WBGT swept (P1 is the threshold 32). No model. | none | Added after Stage 0 (section 2, item 3): a better no-AI ranking than C0 on the real event. Reference, reported next to C0; the release rule is written against C0 as the brief fixes it, and the bake-off states loudly whether a candidate also beats C0W. |
| **C0P** | C0's score turned into a probability by isotonic regression fitted on the two training summers (monotone, so the ranking is C0's). | one | Reference for ECE only: what calibration alone buys with no model. Not a candidate. |
| **C1** | v1 recipe (`corrector-v1.toml`) refit under the folds: LightGBM quantile, 19 levels, CQR per lead x hour-block, Gaussian copula, 50 joint samples through Liljegren and the TWL solver, P(High or Red) = share of samples in the zones. Cold features. | one | The reference v1 frontier and reliability. Fold 2026 must reproduce the released model's grids (checked). |
| **C2** | C1 plus recalibration of P(High or Red): isotonic regression and beta calibration, fitted only on out-of-fold predictions of the two training summers (nested: each training summer predicted by a model trained on the other training summer alone). | isotonic, beta (2) | Monotone maps leave the ranking (almost) unchanged; this tests whether the overstated probabilities are fixable cheaply. |
| **C3** | C1 plus the recent-error features of section 4.3 (nine columns). | k = 3, 7, 14 alone, and all three together (4) | The only structural change that targets the new-site finding (B3d beat the corrector there). |
| **C4** | Direct danger-hour classifier: LightGBM binary on the real event, C3's features plus the raw TWL and the raw WBGT and radiation inputs, monotone constraint increasing in raw WBGT and decreasing in raw TWL, then isotonic regression (nested as C2). Also the C3 feature set without the recent errors. | with and without recent errors (2); eight configurations chosen inside the training summers | The event is learned directly, bypassing the joint sampling. |
| **C5** | Distributional regression network (torch, CUDA): a multi-output quantile network for the T, Td and wind errors (19 levels each, monotone by cumulative softplus), station embedding, C3's features, 5-seed ensemble, early stopping on an inner time block; its grids go through the same CQR, copula, joint-sample and zone pipeline as C1 so that only the learner changes. | one (5 seeds) | ADR 0018's revisit trigger. |
| **C6** | TabPFN (classifier on the real event, C3's features). The licence of the exact checkpoint and package version is verified from the primary source and written in the progress log **first**; if the weights are non-commercial, this is a labelled research comparison. Row limit: sub-sample inside the limit (stratified by day, fixed seed) and say how. | one | Cannot ship in a commercial pilot unless the licence allows. |
| **C7** | Only if time remains: C3 plus multi-model features (GFS exists for all summers; AIFS only for 2025 and 2026, ADR 0020), so fold 2024 cannot use AIFS: evaluate folds 2025 and 2026 only, flagged. | one | Flagged as a two-fold result. |

**Not a candidate: time-series foundation models (Chronos, TimesFM).** No data-derived reason: the task is post-processing of a physical NWP forecast with the forecast as an input, not univariate series forecasting. No other family is added at this point; any addition is a dated amendment with its reason.

## 6. Metrics

All per held-out summer, OMAA first (the website scoreboard is OMAA), then pooled over the 8 stations; leads 1, 2 (headline) and 3.

1. **POD against false-alarm hours, as a frontier**: every method's score is swept over its thresholds; the frontier is read at **matched false-alarm hours** against C0, with two budgets defined by C0 on the same resample:
   - *balanced*: the false-alarm hours of C0 at margin 7 (the registered P2 rule); the candidate's POD at that many false-alarm hours minus C0's POD there (`d_pod_bal`);
   - *protective*: the false-alarm hours at which C0's frontier reaches POD 0.90 (the design target of the protective setting, `artifacts/eval/dev/theta.json`); the candidate's POD there minus 0.90 (`d_pod_prot`).
   A discrete score (50 samples give 51 levels) is read by linear interpolation along its frontier, the POD of a rule that mixes the two adjacent thresholds. Also reported: the false-alarm hours each method needs to reach POD 0.90 and C0's balanced POD, the POD at fixed false-alarm rates (1, 2, 5, 10% of non-danger hours), the area under POD against false-alarm rate, and average precision. Intervals: paired moving-block bootstrap over UTC days, blocks of 7 days, 2,000 replicates, seed 20261119 (the resampler replicates `ml.bootstrap`; summers never share a block); every method is read on the same replicates, so differences against C0 and against C1 are paired. Where v1 or C1 sits at the registered thetas 0.30 and 0.45 relative to the C0 frontier is stated in the same terms.
2. **Brier score and expected calibration error** of P(High or Red), weighted by ban weight, with the pre-registered reliability bins; bins under 50 forecasts are hollow and never quoted. ECE is the weight-share-weighted mean absolute gap over all bins (`calibration.py`).
3. **Alerts per worker-shift** as the scoreboard defines it (runs of consecutive warned worked hours per day over the days with a shift), at the threshold whose false-alarm hours are the largest not above the balanced and the protective budget; OMAA, per summer.
4. **CRPS** for T, Td, wind and WBGT on the 19-level grid (comparable only between models on the same grid; C0 is the deterministic MAE); noise floor 0.1 C (METAR rounding), differences below it are "not distinguishable".
5. **Regime-(c) check** for the finalist only: leave-one-cluster-out inside each fold.

Reproducibility: every result file carries a provenance block (git SHA, gold SHA-256, seed, library versions); every number in the bake-off document comes from a result file and the table is generated by script from those files.

## 7. Selection rule among candidates that qualify

Of the candidates that satisfy the release rule, the one with the highest mean of its pooled-over-summers `d_pod_bal` and `d_pod_prot` at lead 1 on the 8-station scope; ties (within 0.005) go to the simpler model (fewer fitted parts, CPU-servable, fewer features). If none qualifies there is no selection: the negative report is the deliverable.

## 8. Release rule (fixed now, before any run)

A candidate becomes "v2" only if **all** hold:

- **(a)** it improves POD at matched false-alarm hours over **C0** in at least 2 of the 3 held-out summers, with the pooled paired 95% interval excluding zero, at lead 1. *Operationalization, fixed here:* the improvement must hold at **both** budgets (balanced and protective) on the 8-station scope: `d_pod` point estimate above zero in at least 2 of the 3 summers, and the interval of the pooled-over-three-summers paired difference entirely above zero. *Added safeguard (reason: the website scoreboard is OMAA):* the pooled-over-summers OMAA point estimate of both `d_pod` must be at least zero. A candidate that clears (a) against C0 but not against C0W is not blocked, and the bake-off says so in its first paragraph.
- **(b)** its ECE is lower than C1's in all 3 summers (lead 1, 8-station scope; lead 2 reported).
- **(c)** no CRPS regression larger than the 0.1 noise floor on T or Td at leads 1-3, against C1, in any summer (8-station scope, working daytime): candidate minus C1 at most 0.1.
- **(d)** its inference runs on CPU in the existing serving path within the current latency budget (the measured time is stated), and its licence permits commercial use. No ADR fixes a latency budget for the corrector; the nearest documented ceiling for a whole request is the planner's wall p95 of 3 s (ADR 0011), and the measured v1 time is reported beside the candidate's.

If no candidate qualifies, the deliverable is the negative report: which candidates, what each did, why none cleared the rule, and what would change the answer (more summers, the 2027 season, site sensors). That report is a deliverable, not a failure.

If a candidate qualifies, Stage 3 is release **preparation, not release**: fit on all three summers, write the model card, hash-lock the artifact as a new model id (v1 untouched), produce `artifacts/eval/dev3/policy_scoreboard.v2.json` through the repo's scoreboard code with provenance, add a draft ADR superseding nothing. v2 is **not** wired into `serving_path`, the replay or the website; the controller and Ali decide.

## 9. Amendments

**Amendment 1 (2026-11-19, written after the C1 refit and C3 (k = 3, 7, 14 together) had been scored under the three folds and their results read, and before the results of C2, C4, C5, C6 and C7 existed; the release rule is unchanged).**

1. *New reference C0S.* C1 pooled over the 8 stations ranks better than C0 (AUC +0.019 [+0.013, +0.025], lead 1, three summers pooled), while at OMAA in 2026 it ranks worse (-0.027, section 2 item 2). That is station heterogeneity: a corrector that has learned each airport's own bias is being compared with one threshold for all airports. C0S is C0 re-tuned per airport on the training summers only (isotonic P(danger | raw TWL score), per station and lead, fitted on the two other summers). It is a reference, not a candidate; the release rule stays written against C0 as fixed; the bake-off states for every candidate whether it also beats C0S and C0W, and a claim that a model beats "the raw forecast threshold" is made only against the strongest of C0, C0W and C0S.
2. *Per-airport frontier.* The frontier statistics are also written for each of the 8 airports alone (three summers pooled, leads 1 and 2): descriptive, no new gate.
3. *C3 variants.* C3 is run first with the three windows together (k = 3, 7, 14). The single-window variants are run only for the finalist and only if time remains (one variant on the three folds costs about 6 minutes of compute); the ledger counts only what ran.
4. *Reading of `d_pod`.* The reference POD at a budget is C0's frontier value at that many false-alarm hours (the best POD C0 reaches there, which on a step is at or above the POD of the registered P2 rule itself; both are in the result files as `c0_pod_bal` and `c0_pod_bal_rule`). The protective budget's reference POD is likewise C0's frontier value at the budget where C0 first reaches 0.90.

**Amendment 2 (2026-11-19, written after C2 to C6 had been scored on the three folds; no gate changed).**

1. *Reference C0B added.* C0 after a static per-airport bias correction of the raw TWL (mean of raw minus truth TWL over the two other summers, per airport, lead and hour-block), because the isotonic C0S has ties that cost it ranking at low false-alarm budgets. Like C0S it is a reference, not a candidate.
2. *Reading of the finalist.* No candidate cleared the release rule, so the selection rule of section 7 had nothing to choose from. For the two follow-ups the plan reserves for "the finalist" (the eight-configuration spread and the regime-(c) check) the finalist is C3, defined as the candidate with the highest mean of its pooled-over-summers `d_pod_bal` and `d_pod_prot` at lead 1 on the 8-station scope among those that clear clauses (b) and (c) (C3 only; C2-beta and the network fail (b) or (c)). The regime-(c) check also runs C1 on the same cluster folds, because the comparison needs the cold reference.
3. *Operational notes, no change of rule.* The C5 network's hyperparameters are fixed in `nn_train.py` before any fold was scored. C6 uses the TabPFN v2 checkpoint (licence read from the weights' own `LICENSE.txt`: Apache 2.0 with an attribution clause, commercial use not prohibited); the v2.5 to v3.5 checkpoints are non-commercial and are not used. Alerts per worker-shift are read at the loosest threshold whose false-alarm hours do not exceed the budget (no coin flip), as point estimates.
