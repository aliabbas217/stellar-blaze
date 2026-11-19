# Model card: corrector-20261119-ad9f55a-4710c1

- Created: 2026-11-19T11:37:22.708499+00:00
- Code: git ad9f55af5a4d73de50bc1a37737d5247bee0fcbc
- Training config: `training/configs/corrector-v2-c8.toml` (SHA-256 4710c1a15eab840b9c701f6b0a72cd4f5eeab733cdfa72f615870ccc7295682e)
- Dependency lock SHA-256: 37d7b43522f967de27e75bfe6166c35b1de0db87bd2e322a1f1874f27de2ca7e
- Calibrated pairs: 0.05/0.95, 0.1/0.9, 0.15/0.85, 0.2/0.8, 0.25/0.75, 0.3/0.7, 0.35/0.65, 0.4/0.6, 0.45/0.55

## Data

- Gold pair dataset manifest SHA-256: 1b50744bcc4eba4fe897f6adfcb9143a234ecedfebc56ba416a75aba929951e3
- Forecasts: ECMWF IFS 0.25 degree (corrected backbone) and GFS (feature), previous runs, leads 1-7 days.
- Truth: IEM METAR observations binned to the nearest UTC hour (whole-degree).
- Modelled hours: 02-15 UTC (06:00-19:59 GST); one calendar date in UTC and GST.
- Summers: 2024, 2025, 2026
- Stations: OMAA, OMAD, OMAL, OMDB, OMDW, OMFJ, OMRK, OMSJ
- Fit rows: 197568; calibration rows: 65856; rows without a usable joint WBGT grid: 0

## Splits and regimes

- Fit: 15 May to 31 August of each training summer (pre-registration 2.3).
- Calibration (conformal offsets and copulas): window `weeks_4_8_12_16`, disjoint in time from the fit.
- The climatology features are fitted on the fit and calibration rows together, so they are in-sample for both sets. A fit row within 7 days of a calibration day reads that day's truth through the climatology, and a fit row after a calibration day reads it through the station history (`bias7_*`, which is legal: it uses only truth before the issue day). The boosters can therefore move when a calibration-day truth moves; the conformal offsets are fitted on the calibration rows' own errors regardless.
- Regime (a): known sites, new summer (final model, all clusters). Regime (c): a new cluster and a new summer (cold feature set). Regime (b): new cluster, known summers (leave-one-cluster-out on 2024-2025).
- Folds are whole clusters (Abu Dhabi, Dubai/Sharjah, Al Maktoum, Al Ain, Fujairah, Ras Al Khaimah); random splits and leave-one-station-out are not used.

## Features

- Feature set: `cold` (24 features)
- Columns: `lead_days`, `hour_utc`, `doy`, `fc_t_c`, `fc_td_c`, `fc_wind_ms`, `fc_sw_wm2`, `fc_direct_wm2`, `fc_pressure_hpa`, `fc_dewpoint_depression_c`, `fc_rh_pct`, `wbgt_fc_c`, `gfs_t_c`, `gfs_td_c`, `gfs_wind_ms`, `ifs_minus_gfs_t_c`, `ifs_minus_gfs_td_c`, `ifs_minus_gfs_wind_ms`, `station_elev_m`, `grid_elev_m`, `elev_diff_m`, `clim_t`, `clim_td`, `clim_wbgt`
- WBGT uncertainty: `joint`
- Station history (`bias7_*`, station climatology) uses only truth up to the day before the issue day.

## Metrics per regime (dev, 2024-2025 only)

| regime | auc_blend | d_pod_balanced_vs_c0 | d_pod_protective_vs_c0 | ece_pooled_isotonic |
|---|---|---|---|---|
| dev_loso_all8_lead1 | 0.905617 | 0.0575525 | 0.0310954 | 0.00478459 |
| dev_loso_omaa_lead1 | 0.904119 | 0.0624625 | 0.017198 | 0.0385304 |

## Calibration strata

Lead x hour-block strata (7 leads x 3 blocks = 21 per target); n counts rows, not independent days.

| target | strata | n min | n median | n max | lead-pooled fallbacks | negative offsets |
|---|---|---|---|---|---|---|
| t | 21 | 2679 | 3343 | 3357 | 0 | 117 |
| td | 21 | 2679 | 3343 | 3357 | 0 | 68 |
| wbgt | 21 | 2679 | 3343 | 3357 | 0 | 62 |
| wind | 21 | 2679 | 3343 | 3357 | 0 | 79 |

- Copula fallbacks (lead-pooled correlation): none

## Limitations

- 8 stations ≈ 4.2-4.6 independent sites; about 1,000-1,300 effective station-days in total. OMAA-only rows rest on one site-summer.
- All stations are **airports**. The claim is "held-out airport clusters", never "any worksite".
- WBGT and TWL truth are **derived** (A2): observed T, Td and wind with modelled lead-0 radiation. There is no globe or wet-bulb instrument.
- Whole-degree METAR truth (about 0.29 °C noise).
- 2026 is a new IFS cycle (50r1, from 12 May 2026), so regime (a) also tests robustness to a model upgrade. A failure there may be the upgrade, not the method.
- Open-Meteo free tier, non-commercial; data CC BY 4.0 (ADR 0005).
- The crew is **SIMULATED**; the weather is **REAL**.
- TWL is "aligned with ADOSH zones", not certified; the port reads +3.9 to +7.0 W/m² high (ADR 0006).

## Intended use

Probabilistic (19 quantiles, 5% to 95%) correction of the IFS forecast of temperature, dew point, wind speed and WBGT at UAE airport METAR stations, 1 to 7 days ahead, for 06:00-19:59 GST, as an input to worker heat safety planning. It is a research and demonstration model: its intervals are calibrated on past summers and are not a regulatory or medical determination.

## Not validated for non-airport sites

This model is not validated for non-airport sites. Every station is an airport; a worksite's microclimate (surface, shade, urban heat) is not represented. The claim is held-out airport clusters, never any worksite.


## Model v2 CANDIDATE (research artifact: NOT the released model; nothing serves it)

- **What this directory is.** The C8 quantile boosters (C3's nine recent-error features plus six same-day features, registered configuration 7 leaves, 1,000 rows per leaf, 150 trees) fitted on all three summers 2024-2026, with the C9b blend tables in `blend/` (the empirical distributions of the out-of-fold C8 score and of the raw IFS WBGT, and the isotonic knots, per lead, fitted on the three summers' out-of-fold scores). It is a **candidate prepared under plan Amendment 3, Stage D**; v1 (`corrector-20261114-d327987-6edafa`) stays the released model, and this directory is not under `backend/models` on purpose (`scan_models`).
- **Label.** development, leave-one-summer-out; not pre-registered; 23 candidates tried. 2026 is a development fold for v2 (ADR 0070); this fit has seen 2026, so **no number may be attached to this fitted model as a test result**; the numbers below are of the leave-one-summer-out folds that preceded it.
- **What it uses.** The morning's observations: for the issue date, the observed minus forecast error of temperature, dew point and wind over 02-05 UTC (mean and hour 05 alone), available by 06:00 UTC (10:00 Gulf time). It is a same-day refresh; it is **not** a day-ahead model. Wording for any claim: "using the morning's observations (a same-day refresh at about 10:00 local)". Feature definitions are in `params.json` (`feature_definitions`) and the serving contract is in ADR 0089.
- **How a warning is made.** The warning ranking is the blend score `0.5 * F_model(score) + 0.5 * F_wbgt(raw WBGT)` per lead (`blend/blend.json`, `blend/ecdf_wbgt_lead*.parquet`); the probability shown is the isotonic map of that score (`blend/blend.json`). A threshold on the score is a policy that needs its own registration; v1's thetas were selected for v1's probabilities.
- **Release rule, as written in the plan (lead 1, development folds).** (a) POD above C0 at matched false-alarm hours: 8 airports pooled +0.058 [+0.045, +0.071] at the balanced budget and +0.031 [+0.026, +0.037] at the protective one, above zero in all three summers; OMAA pooled +0.0625 and +0.0172 (the safeguard: not below zero). (b) ECE below C1's in every summer (2024 0.0442 vs 0.0609, 2025 0.0124 vs 0.0199, 2026 0.0483 vs 0.0510); the 2026 margin is small. (c) No CRPS regression (its T, Td and wind forecasts are C8's, better than C1's). (d) CPU, 50 samples, 0.65 s for one 98-row request in one process (planner ceiling 3 s). Source: `artifacts/eval/dev3/release_round2.json`.
- **Limits.** Selected from 23 candidates and variants tried on three summers: a pass of the rule is necessary, not sufficient; the prospective test is summer 2027. Known airports only: the new-airport check (regime (c)) was not run for this model, and C3's own check was worse than the raw forecast at held-out airports. The 8 airports are about 4.4 independent sites; at OMAA the margin is thin (protective budget above zero by 0.017). All stations are airports. TWL is aligned with ADOSH zones, not certified.
