# Assumptions, dependencies and limitations

The organisers ask for "a clear statement of your assumptions, dependencies, and limitations". This is that statement. It is written to be read quickly: each limit says what it is and what closes it. Every number is regenerated from the committed result files (`tools/build_all.sh`); the full list of what the evaluation does and does not support is in the evaluation report's claims table.

## Assumptions

1. **Truth is derived.** The warm-bulb globe temperature (WBGT) and the Thermal Work Limit (TWL) that score our warnings are computed from station temperature, dew point and wind plus the forecast model's lead-0 radiation and pressure. They are not worksite measurements, and whole-degree METAR rounding adds noise of a few tenths of a degree; a forecast-score difference below a tenth of a degree is treated as not distinguishable.
2. **The zone edge carries a margin.** The ADOSH High zone is taken {{warn.margin_w_m2:int}} W/m2 below the edge, and the withdrawal limits are off. Our zones are "aligned with ADOSH-SF CoP 11.0", not certified.
3. **The crew is assumed.** Plans and the plan scoreboard use a simulated crew of {{crew.size}} experienced adults doing heavy work on one roster, with weekly rest days not removed. Every number that depends on it carries the label.
4. **The test window is working daytime.** 06:00 to 14:59 UTC (10:00 to 18:59 Gulf time), 15 May to 30 September 2026, at Abu Dhabi airport; the midday ban is the 12:30 to 15:00 window of the demonstration rules.
5. **The demo replays recorded data.** The deployed demo serves recorded exports of the 2026 summer; its clock starts at the first deployment and is reset between sessions.

## Dependencies

- **Forecast and observation data:** archived forecasts via Open-Meteo (free tier, non-commercial use, CC BY 4.0) and station observations from the Iowa Environmental Mesonet; a pilot would use ECMWF Open Data (CC-BY-4.0 with the ECMWF Terms of Use; commercial use allowed with attribution; direct delivery or service access may carry ECMWF service charges). Archives for retraining need a separate source, and a same-day refresh needs a live feed of airport observations; neither source is chosen yet. The licence position is in `data-sources.md`.
- **Browser push services:** Web Push depends on the browser vendors' push services; push hosts are allow-listed (ADR 0067).
- **Hosting:** designed for Microsoft Azure UAE North with PostgreSQL, as infrastructure as code in the repository. The public demo runs in Azure France Central, on made-up data, because the free-trial subscription we used could not create the database in UAE North. No in-country hosting is claimed for the demo.
- **Software:** Python 3.13, a LightGBM model released and hash-locked as `{{run.model_id}}`, Next.js and React. Licences are listed in `third-party.md`.

## Limitations, and what closes each

**Evidence**
- *No site sensors and no heat-illness outcomes exist. This is the main limit, and it is the reason for the pilot.* Every result here is scored against airport observations, not against a worksite or a worker. Sensors on site and worker-reported outcomes in a pilot summer are the only route to a health claim.
- *One test summer and one known airport site for warnings and plans.* Eight stations are about four independent sites, and Abu Dhabi airport is in the training data. A pilot summer at a worksite with its own sensors closes this.
- *No worker-outcome data.* Nothing here measures illness or injury. Worker-reported outcomes in a pilot are the only route to a health claim.
- *The 2026 warm shift was known before the corrector was built.* A running-bias baseline was pre-registered as the fair comparator; the forecast claims carry this disclosure. The forecast model also changed version in May 2026, so a failure could be the upgrade.
- *2026 is not untouched.* Raw-forecast diagnostics were read on 11 and 12 November, before the corrector was built; every design choice was fixed on 2024 and 2025 data. Selection rotated airport clusters, not summers, so development estimates are optimistic for a new summer.

**Model**
- *Event probabilities rank hours well but are overstated.* When {{rel.q.bin_lo:pct0}} to {{rel.q.bin_hi:pct0}} was forecast for WBGT at or above 32 C, the event occurred {{rel.q.obs_freq:pct0}} of the time (about {{rel.q.mean_p:pct0}} forecast; {{rel.q.count}} forecasts). Levels come from the zone engine, not from these probabilities. Recalibration is the next model step.
- *New sites run narrower than stated.* On held-out airport clusters, {{fc.regime_c.cov90.below_85}} of {{fc.regime_c.cov90.below_85.n}} coverage strata fall below 85% (lowest {{fc.regime_c.cov90.min:pct1}}), and a running-bias correction scores better on temperature at the point estimates. Each new site is calibrated with its own sensors before use.
- *Detection at the protective setting is {{warn.l1.P3_protect.pod:pct0}}, against a design target of at least 90%.* The setting is a dial: the balanced setting trades detection for fewer false alarms, and the setting is a configuration choice for a deployment.
- *The warning layer sits on the same trade-off line as the regulator's raw zones, not above it.* In the pre-registered 2026 run at Abu Dhabi airport (REAL, hour-weighted) the raw ADOSH zones raised {{warn.l1.P2.false_alarm_hours:d1}} false-alarm hours and missed {{warn.l1.P2.missed_danger_hours:d1}} danger hours; ours at the protective setting raised {{warn.l1.P3_protect.false_alarm_hours:d1}} and missed {{warn.l1.P3_protect.missed_danger_hours:d1}}, a different trade and not a better one, and at the balanced setting the two cannot be told apart (overlapping ranges).
- *In development, the v1 recipe did not beat a threshold on the raw forecast at Abu Dhabi airport or at new airports.* Development evidence, leave-one-summer-out, not pre-registered, {{dev.n_round1}} candidates tried in round 1: at Abu Dhabi airport and at airports the model was not trained on, the v1 recipe refit did not beat a threshold on the raw forecast at matched false alarms, and its pooled gain over eight airports came from Fujairah.
- *The scoreboard and the live product are not identical.* The scored probabilities come from one Monte Carlo draw of joint samples per hour.

**Product and review**
- *Not clinically reviewed.* The action wording awaits a clinician's review; the product says so on screen.
- *Machine-made translations.* Arabic, Urdu, Hindi, Bengali and Nepali await native review and are labelled in the app.
- *The data-protection position awaits counsel.* No real worker data is used or needed for the demo.
- *Alert timing to a real phone is not measured.* We promise a few minutes until a measured figure with its date exists.
- *Cost-minimal hosting.* One region, no high availability, a cold start on the first request, hardening deferred, no GPU and therefore no voice.
- *The plan declares crew-level restrictions and does not enforce them per member.*

## Cost of protection, and the measured next step

**Protection has a price (pre-registered 2026 run).** REAL weather + assumed crew: a simulated heavy-work crew of {{crew.size}} experienced adults, {{plan.shift_minutes_per_day:int}}-minute shifts, {{plan.days}} scored days at Abu Dhabi airport. Planning on the raw forecast leaves {{plan.rule_raw.violation_minutes_per_season:int}} rule-violation minutes at {{plan.rule_raw.rest_share:pct1}} rest as a share of scheduled minutes. Planning on the corrected protective forecast leaves {{plan.rule_corrected.violation_minutes_per_season:int}} at {{plan.rule_corrected.rest_share:pct1}}. The evidence scoreboard shows both numbers side by side; the zone engine and the validator do the protecting, and the forecast sets how much rest is scheduled.

**Part of that rest is forecast margin (development, post hoc).** A separate analysis on the development summer 2025 (one airport, one simulated crew, a {{dev.pop.shift_min:int}}-minute development roster, not pre-registered, not comparable with the 2026 shares above) splits the corrected plan's {{dev.pop.total:int}} minutes of extra rest into {{dev.pop.unavoidable:int}} minutes ({{dev.pop.unavoidable_share:pct0}}, 95% interval {{dev.pop.unavoidable_share.lo:pct0}} to {{dev.pop.unavoidable_share.hi:pct0}}) that a planner told the true zones would also take, and {{dev.pop.margin:int}} minutes of forecast margin. Moving the planner from the 25th to the 10th percentile of the forecast spent {{dev.pop.step_rest:int}} more rest minutes to avoid {{dev.pop.step_viol:int}} violation minutes, which is {{dev.pop.step_ratio:d1}} rest minutes for each violation minute avoided. The planner told the true zones is a bound for this planner, not a proven minimum, and the dial gives no price for a violation minute against a rest minute.

**The measured next step (development evidence, not in the product).** Using the morning's observations (a same-day refresh at about 10:00 local), blended with the raw WBGT, cuts false-alarm hours at the same detection rate (80% and 90%) by {{dev.c9b.no_omfj.fa80:pct0}} (95% interval {{dev.c9b.no_omfj.fa80.lo:pct0}} to {{dev.c9b.no_omfj.fa80.hi:pct0}}) and {{dev.c9b.no_omfj.fa90:pct0}} ({{dev.c9b.no_omfj.fa90.lo:pct0}} to {{dev.c9b.no_omfj.fa90.hi:pct0}}) over seven of the eight airports, {{dev.c9b.omaa.fa90:pct0}} to {{dev.c9b.omaa.fa80:pct0}} at Abu Dhabi airport, and {{dev.c9b.all8.fa80:pct0}} over all eight, where Fujairah accounts for the rest. Development evidence, leave-one-summer-out, not pre-registered, {{dev.n_tried}} candidates tried. It is a same-day refresh and not a day-ahead forecast, and it is not a held-out result; the seven-airport figure was requested after the verdict (post hoc). Whether it holds at an airport the model was not trained on was not tested for this candidate. Passing our release rule is necessary and not sufficient. The candidate is built and its {{dev.v2.n_files}} files are hash-locked as `{{dev.v2.model_id}}`, but it is not wired into the product: v1, the pre-registered model, stays live. The prospective test is summer 2027.

## What we do not claim
No result at a worksite or at a new site; no health outcome; no certification of the zone engine; no clinical review; no calibrated event probabilities; no claim to outperform the regulator's zones (the raw ADOSH zones raise fewer false alarms than our protective setting and miss more); no claim that the same-day refresh is a day-ahead result, that it was held out, or that it holds at a new airport; no pre-registered result for it before summer 2027.
