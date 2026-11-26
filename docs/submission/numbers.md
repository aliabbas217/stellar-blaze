# Numbers ledger (generated; do not edit)

Built from `D:/dev/stellar-blaze-int/artifacts/eval/2026`. Source file hashes: `policy_scoreboard.json` be82c0045f0a, `plan_scoreboard.json` ae28956ffd95, `demo_day.json` 6c38d7e65c94, `forecast_skill.json` ffda39863657, `run_meta.json` b4dbeffd57f6

| Key | Value | 95% interval | Unit | Label | Source |
|---|---|---|---|---|---|
| `season.start` | 2026-05-15 |  | date | REAL | policy_scoreboard.json:season_start |
| `season.end` | 2026-09-30 |  | date | REAL | policy_scoreboard.json:season_end |
| `warn.days` | 139 |  | days | REAL | policy_scoreboard.json:n_days |
| `warn.margin_w_m2` | 7 |  | W/m2 | ASSUMED (margin) | policy_scoreboard.json:margin_w_m2 |
| `crew.size` | 20 |  | workers | assumed crew of 20 doing heavy work (ASSUMED) | policy_scoreboard.json:assumed_crew_size |
| `warn.l1.truth_danger_hours` | 252.5 | [191.5, 315.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].truth_danger_hours |
| `warn.l1.P0.missed_danger_hours` | 252.5 | [191.5, 315.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P0].missed_danger_hours |
| `warn.l1.P0.false_alarm_hours` | 0 | [0, 0] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P0].false_alarm_hours |
| `warn.l1.P0.pod` | 0 | [0, 0] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P0].pod |
| `warn.l1.P0.far` | 0 |  | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P0].far |
| `warn.l1.P0.csi` | 0 | [0, 0] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P0].csi |
| `warn.l1.P0.alerts_per_shift` | 0 | [0, 0] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P0].alerts_per_shift |
| `warn.l1.P1.missed_danger_hours` | 19 | [7.488, 34.01] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P1].missed_danger_hours |
| `warn.l1.P1.false_alarm_hours` | 276.5 | [224.5, 325] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P1].false_alarm_hours |
| `warn.l1.P1.pod` | 0.9248 | [0.8696, 0.9707] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P1].pod |
| `warn.l1.P1.far` | 0.5422 | [0.4756, 0.6131] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P1].far |
| `warn.l1.P1.csi` | 0.4414 | [0.3719, 0.5026] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P1].csi |
| `warn.l1.P1.alerts_per_shift` | 1.345 | [1.072, 1.604] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P1].alerts_per_shift |
| `warn.l1.P2.missed_danger_hours` | 80.5 | [53.5, 110] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P2].missed_danger_hours |
| `warn.l1.P2.false_alarm_hours` | 74.5 | [49.99, 103] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P2].false_alarm_hours |
| `warn.l1.P2.pod` | 0.6812 | [0.6017, 0.7632] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P2].pod |
| `warn.l1.P2.far` | 0.3022 | [0.2176, 0.3977] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P2].far |
| `warn.l1.P2.csi` | 0.526 | [0.4506, 0.6] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P2].csi |
| `warn.l1.P2.alerts_per_shift` | 0.8777 | [0.6691, 1.108] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P2].alerts_per_shift |
| `warn.l1.P3_protect.theta` | 0.3 |  | threshold | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_protect].theta |
| `warn.l1.P3_protect.missed_danger_hours` | 45.5 | [27, 66.01] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_protect].missed_danger_hours |
| `warn.l1.P3_protect.false_alarm_hours` | 183.5 | [135.5, 233.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_protect].false_alarm_hours |
| `warn.l1.P3_protect.pod` | 0.8198 | [0.7544, 0.8833] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_protect].pod |
| `warn.l1.P3_protect.far` | 0.4699 | [0.366, 0.581] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_protect].far |
| `warn.l1.P3_protect.csi` | 0.4748 | [0.3812, 0.5598] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_protect].csi |
| `warn.l1.P3_protect.alerts_per_shift` | 1.36 | [1.115, 1.59] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_protect].alerts_per_shift |
| `warn.l1.P3_balanced.theta` | 0.45 |  | threshold | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_balanced].theta |
| `warn.l1.P3_balanced.missed_danger_hours` | 96.5 | [65.49, 130.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_balanced].missed_danger_hours |
| `warn.l1.P3_balanced.false_alarm_hours` | 73.5 | [53.5, 92.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_balanced].false_alarm_hours |
| `warn.l1.P3_balanced.pod` | 0.6178 | [0.5302, 0.7082] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_balanced].pod |
| `warn.l1.P3_balanced.far` | 0.3203 | [0.2408, 0.4179] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_balanced].far |
| `warn.l1.P3_balanced.csi` | 0.4785 | [0.3986, 0.5524] | ratio | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_balanced].csi |
| `warn.l1.P3_balanced.alerts_per_shift` | 0.9784 | [0.7554, 1.194] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=1].rows[policy=P3_balanced].alerts_per_shift |
| `warn.l2.truth_danger_hours` | 252.5 | [191.5, 315.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].truth_danger_hours |
| `warn.l2.P0.missed_danger_hours` | 252.5 | [191.5, 315.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P0].missed_danger_hours |
| `warn.l2.P0.false_alarm_hours` | 0 | [0, 0] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P0].false_alarm_hours |
| `warn.l2.P0.pod` | 0 | [0, 0] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P0].pod |
| `warn.l2.P0.far` | 0 |  | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P0].far |
| `warn.l2.P0.csi` | 0 | [0, 0] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P0].csi |
| `warn.l2.P0.alerts_per_shift` | 0 | [0, 0] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P0].alerts_per_shift |
| `warn.l2.P1.missed_danger_hours` | 15.5 | [5.5, 27.51] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P1].missed_danger_hours |
| `warn.l2.P1.false_alarm_hours` | 266 | [219.5, 312] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P1].false_alarm_hours |
| `warn.l2.P1.pod` | 0.9386 | [0.8957, 0.9758] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P1].pod |
| `warn.l2.P1.far` | 0.5288 | [0.4677, 0.5943] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P1].far |
| `warn.l2.P1.csi` | 0.4571 | [0.3937, 0.5129] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P1].csi |
| `warn.l2.P1.alerts_per_shift` | 1.353 | [1.094, 1.597] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P1].alerts_per_shift |
| `warn.l2.P2.missed_danger_hours` | 80.5 | [54.49, 108] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P2].missed_danger_hours |
| `warn.l2.P2.false_alarm_hours` | 83 | [58, 110] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P2].false_alarm_hours |
| `warn.l2.P2.pod` | 0.6812 | [0.6, 0.7616] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P2].pod |
| `warn.l2.P2.far` | 0.3255 | [0.2365, 0.4218] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P2].far |
| `warn.l2.P2.csi` | 0.5127 | [0.4323, 0.5903] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P2].csi |
| `warn.l2.P2.alerts_per_shift` | 0.9281 | [0.7266, 1.144] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P2].alerts_per_shift |
| `warn.l2.P3_protect.theta` | 0.3 |  | threshold | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_protect].theta |
| `warn.l2.P3_protect.missed_danger_hours` | 50.5 | [31, 71.01] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_protect].missed_danger_hours |
| `warn.l2.P3_protect.false_alarm_hours` | 190.5 | [153, 226.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_protect].false_alarm_hours |
| `warn.l2.P3_protect.pod` | 0.8 | [0.7346, 0.8685] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_protect].pod |
| `warn.l2.P3_protect.far` | 0.4854 | [0.4032, 0.5727] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_protect].far |
| `warn.l2.P3_protect.csi` | 0.456 | [0.3833, 0.5232] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_protect].csi |
| `warn.l2.P3_protect.alerts_per_shift` | 1.345 | [1.101, 1.568] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_protect].alerts_per_shift |
| `warn.l2.P3_balanced.theta` | 0.45 |  | threshold | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_balanced].theta |
| `warn.l2.P3_balanced.missed_danger_hours` | 97 | [66.5, 128] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_balanced].missed_danger_hours |
| `warn.l2.P3_balanced.false_alarm_hours` | 91 | [65.49, 115.5] | hours | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_balanced].false_alarm_hours |
| `warn.l2.P3_balanced.pod` | 0.6158 | [0.5279, 0.7023] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_balanced].pod |
| `warn.l2.P3_balanced.far` | 0.3692 | [0.2762, 0.4673] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_balanced].far |
| `warn.l2.P3_balanced.csi` | 0.4527 | [0.3777, 0.5261] | ratio | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_balanced].csi |
| `warn.l2.P3_balanced.alerts_per_shift` | 1.022 | [0.7698, 1.273] | alerts per worker-shift | REAL | policy_scoreboard.json:leads[lead_days=2].rows[policy=P3_balanced].alerts_per_shift |
| `warn.H4.P3_protect_vs_P0.missed_danger_hours` | -207 | [-261.5, -154.5] | difference (hours) | REAL | policy_scoreboard.json:verdicts[H4] |
| `warn.H4.P3_protect_vs_P1.false_alarm_hours` | -93 | [-148.5, -36.98] | difference (hours) | REAL | policy_scoreboard.json:verdicts[H4] |
| `warn.H5.P3_protect_vs_P2.missed_danger_hours` | -35 | [-54, -19.5] | difference (hours) | REAL | policy_scoreboard.json:verdicts[H5] |
| `warn.H5.P3_protect_vs_P2.false_alarm_hours` | 109 | [67.49, 160] | difference (hours) | REAL | policy_scoreboard.json:verdicts[H5] |
| `warn.H4-lead2.P3_protect_vs_P0.missed_danger_hours` | -202 | [-255, -150.5] | difference (hours) | REAL | policy_scoreboard.json:verdicts[H4-lead2] |
| `warn.H4-lead2.P3_protect_vs_P1.false_alarm_hours` | -75.5 | [-119, -32.5] | difference (hours) | REAL | policy_scoreboard.json:verdicts[H4-lead2] |
| `demo.date` | 2026-06-14 |  | date | REAL | demo_day.json:date |
| `demo.candidates` | 138 |  | count | REAL | demo_day.json:candidates |
| `demo.high_hours` | 7 |  | count | REAL | demo_day.json:high_hours |
| `demo.high_hours_outside_ban` | 7 |  | count | REAL | demo_day.json:high_hours_outside_ban |
| `demo.raw_hits` | 5 |  | count | REAL | demo_day.json:raw_hits |
| `demo.p3_hits` | 6 |  | count | REAL | demo_day.json:p3_hits |
| `demo.score` | 7 |  | count | REAL | demo_day.json:score |
| `demo.p1_hits` | 7 |  | count | REAL | demo_day.json:hours[truth_zone,warned_by] |
| `plan.days` | 138 |  | days | REAL weather + assumed crew | plan_scoreboard.json:n_days |
| `plan.crew` | SIMULATED crew: 20 experienced adults, heavy work |  | text | REAL weather + assumed crew | plan_scoreboard.json:crew_label |
| `plan.shift_minutes_per_day` | 480 |  | minutes | REAL weather + assumed crew | plan_scoreboard.json:roster |
| `plan.scheduled_minutes` | 66240 |  | minutes | REAL weather + assumed crew | plan_scoreboard.json:roster x n_days |
| `plan.naive.violation_minutes_per_season` | 3.388e+04 | [2.742e+04, 4.021e+04] | crew-plan minutes summed over the scored days | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=naive].violation_minutes_per_season |
| `plan.naive.rest_minutes_added_vs_naive` | 0 | [0, 0] | minutes | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=naive].rest_minutes_added_vs_naive |
| `plan.naive.missed_protection_ticks` | 2,219 | [1,525, 2,998] | ticks | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=naive].missed_protection_ticks |
| `plan.naive.high_cycled_share` | 0 | [0, 0] | ratio | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=naive].high_cycled_share |
| `plan.ban_only.violation_minutes_per_season` | 3.388e+04 | [2.742e+04, 4.021e+04] | crew-plan minutes summed over the scored days | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=ban_only].violation_minutes_per_season |
| `plan.ban_only.rest_minutes_added_vs_naive` | 0 | [0, 0] | minutes | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=ban_only].rest_minutes_added_vs_naive |
| `plan.ban_only.missed_protection_ticks` | 2,219 | [1,525, 2,998] | ticks | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=ban_only].missed_protection_ticks |
| `plan.ban_only.high_cycled_share` | 0 | [0, 0] | ratio | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=ban_only].high_cycled_share |
| `plan.rule_raw.violation_minutes_per_season` | 1.522e+04 | [1.135e+04, 1.922e+04] | crew-plan minutes summed over the scored days | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=rule_raw].violation_minutes_per_season |
| `plan.rule_raw.rest_minutes_added_vs_naive` | 1.356e+04 | [1.045e+04, 1.674e+04] | minutes | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=rule_raw].rest_minutes_added_vs_naive |
| `plan.rule_raw.missed_protection_ticks` | 675 | [405, 1,005] | ticks | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=rule_raw].missed_protection_ticks |
| `plan.rule_raw.high_cycled_share` | 0.6079 | [0.4925, 0.7156] | ratio | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=rule_raw].high_cycled_share |
| `plan.rule_corrected.violation_minutes_per_season` | 2,140 | [699.9, 3,835] | crew-plan minutes summed over the scored days | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=rule_corrected].violation_minutes_per_season |
| `plan.rule_corrected.rest_minutes_added_vs_naive` | 3.168e+04 | [2.745e+04, 3.514e+04] | minutes | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=rule_corrected].rest_minutes_added_vs_naive |
| `plan.rule_corrected.missed_protection_ticks` | 89 | [19, 183] | ticks | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=rule_corrected].missed_protection_ticks |
| `plan.rule_corrected.high_cycled_share` | 0.9482 | [0.9093, 0.9825] | ratio | REAL weather + assumed crew | plan_scoreboard.json:rows[plan=rule_corrected].high_cycled_share |
| `plan.rule_raw.rest_share` | 0.2047 |  | share of scheduled minutes | REAL weather + assumed crew | plan_scoreboard.json (derived) |
| `plan.rule_corrected.rest_share` | 0.4783 |  | share of scheduled minutes | REAL weather + assumed crew | plan_scoreboard.json (derived) |
| `plan.H6.rule_corrected_vs_ban_only.violation_minutes_per_season` | -3.174e+04 | [-3.742e+04, -2.584e+04] | difference | REAL weather + assumed crew | plan_scoreboard.json:verdicts[H6] |
| `plan.H7.rule_corrected_vs_rule_raw.missed_protection_ticks` | -586 | [-830.1, -367] | difference | REAL weather + assumed crew | plan_scoreboard.json:verdicts[H7] |
| `fc.t.l1.crps_corrector` | 0.8244 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=1,block=working].crps_corrector |
| `fc.t.l1.crps_b2d` | 1.03 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=1,block=working].crps_b2d |
| `fc.t.l1.crps_diff_b2d` | -0.2052 | [-0.2517, -0.1592] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=1,block=working].crps_diff_b2d |
| `fc.t.l2.crps_corrector` | 0.8709 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=2,block=working].crps_corrector |
| `fc.t.l2.crps_b2d` | 1.073 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=2,block=working].crps_b2d |
| `fc.t.l2.crps_diff_b2d` | -0.2023 | [-0.2445, -0.1573] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=2,block=working].crps_diff_b2d |
| `fc.t.l3.crps_corrector` | 0.9284 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=3,block=working].crps_corrector |
| `fc.t.l3.crps_b2d` | 1.121 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=3,block=working].crps_b2d |
| `fc.t.l3.crps_diff_b2d` | -0.1927 | [-0.2345, -0.1511] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=t,lead=3,block=working].crps_diff_b2d |
| `fc.td.l1.crps_corrector` | 2.114 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=1,block=working].crps_corrector |
| `fc.td.l1.crps_b2d` | 2.463 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=1,block=working].crps_b2d |
| `fc.td.l1.crps_diff_b2d` | -0.3498 | [-0.4438, -0.2521] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=1,block=working].crps_diff_b2d |
| `fc.td.l2.crps_corrector` | 2.185 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=2,block=working].crps_corrector |
| `fc.td.l2.crps_b2d` | 2.612 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=2,block=working].crps_b2d |
| `fc.td.l2.crps_diff_b2d` | -0.4268 | [-0.5079, -0.3394] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=2,block=working].crps_diff_b2d |
| `fc.td.l3.crps_corrector` | 2.338 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=3,block=working].crps_corrector |
| `fc.td.l3.crps_b2d` | 2.848 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=3,block=working].crps_b2d |
| `fc.td.l3.crps_diff_b2d` | -0.5094 | [-0.6132, -0.404] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=td,lead=3,block=working].crps_diff_b2d |
| `fc.wbgt.l1.crps_corrector` | 0.6634 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=1,block=working].crps_corrector |
| `fc.wbgt.l1.crps_b2d` | 0.761 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=1,block=working].crps_b2d |
| `fc.wbgt.l1.crps_diff_b2d` | -0.0976 | [-0.133, -0.0546] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=1,block=working].crps_diff_b2d |
| `fc.wbgt.l2.crps_corrector` | 0.6897 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=2,block=working].crps_corrector |
| `fc.wbgt.l2.crps_b2d` | 0.7852 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=2,block=working].crps_b2d |
| `fc.wbgt.l2.crps_diff_b2d` | -0.09543 | [-0.1288, -0.05855] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=2,block=working].crps_diff_b2d |
| `fc.wbgt.l3.crps_corrector` | 0.7349 |  | degC (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=3,block=working].crps_corrector |
| `fc.wbgt.l3.crps_b2d` | 0.8391 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=3,block=working].crps_b2d |
| `fc.wbgt.l3.crps_diff_b2d` | -0.1042 | [-0.1411, -0.06286] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=wbgt,lead=3,block=working].crps_diff_b2d |
| `fc.wind.l1.crps_corrector` | 0.6875 |  | m/s (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=1,block=working].crps_corrector |
| `fc.wind.l1.crps_b2d` | 0.849 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=1,block=working].crps_b2d |
| `fc.wind.l1.crps_diff_b2d` | -0.1615 | [-0.1821, -0.1403] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=1,block=working].crps_diff_b2d |
| `fc.wind.l2.crps_corrector` | 0.7137 |  | m/s (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=2,block=working].crps_corrector |
| `fc.wind.l2.crps_b2d` | 0.8747 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=2,block=working].crps_b2d |
| `fc.wind.l2.crps_diff_b2d` | -0.1611 | [-0.1827, -0.1402] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=2,block=working].crps_diff_b2d |
| `fc.wind.l3.crps_corrector` | 0.7444 |  | m/s (CRPS) | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=3,block=working].crps_corrector |
| `fc.wind.l3.crps_b2d` | 0.9143 |  | CRPS | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=3,block=working].crps_b2d |
| `fc.wind.l3.crps_diff_b2d` | -0.1699 | [-0.1898, -0.149] | CRPS difference (negative favours the corrector) | REAL | forecast_skill.json:regimes.a.skill[target=wind,lead=3,block=working].crps_diff_b2d |
| `fc.cov90.min` | 0.8594 |  | ratio | REAL | forecast_skill.json:regimes.a.skill (leads 1-3, all blocks) |
| `fc.cov90.max` | 0.9302 |  | ratio | REAL | forecast_skill.json:regimes.a.skill (leads 1-3, all blocks) |
| `fc.wbgt.l1.bss_vs_clim_30` | 0.5304 |  | Brier skill score | REAL | forecast_skill.json:regimes.a.skill[wbgt,lead=1,working].bss_c_clim_30 |
| `fc.wbgt.l1.bss_vs_clim_32` | 0.5132 |  | Brier skill score | REAL | forecast_skill.json:regimes.a.skill[wbgt,lead=1,working].bss_c_clim_32 |
| `fc.wbgt.l2.bss_vs_clim_30` | 0.5256 |  | Brier skill score | REAL | forecast_skill.json:regimes.a.skill[wbgt,lead=2,working].bss_c_clim_30 |
| `fc.wbgt.l2.bss_vs_clim_32` | 0.4952 |  | Brier skill score | REAL | forecast_skill.json:regimes.a.skill[wbgt,lead=2,working].bss_c_clim_32 |
| `fc.wbgt.l3.bss_vs_clim_30` | 0.5064 |  | Brier skill score | REAL | forecast_skill.json:regimes.a.skill[wbgt,lead=3,working].bss_c_clim_30 |
| `fc.wbgt.l3.bss_vs_clim_32` | 0.4655 |  | Brier skill score | REAL | forecast_skill.json:regimes.a.skill[wbgt,lead=3,working].bss_c_clim_32 |
| `fc.regime_c.cov90.min` | 0.7415 |  | ratio | REAL | forecast_skill.json:regimes.c.skill (leads 1-3, all blocks) |
| `fc.regime_c.cov90.below_85` | 23 |  | strata | REAL | forecast_skill.json:regimes.c.skill (leads 1-3, all blocks) |
| `rel.q.obs_freq` | 0.5852 |  | ratio | REAL | reliability.json:regimes.a.quoted_bin |
| `rel.q.bin_lo` | 0.65 |  | ratio | REAL | reliability.json:regimes.a.quoted_bin.bin_lo |
| `rel.q.bin_hi` | 0.75 |  | ratio | REAL | reliability.json:regimes.a.selection.edges |
| `rel.q.mean_p` | 0.6999 |  | ratio | REAL | reliability.json:regimes.a.quoted_bin |
| `rel.q.count` | 769 |  | forecasts | REAL | reliability.json:regimes.a.quoted_bin |
| `run.model_id` | corrector-20261114-d327987-6edafa |  | id | record | run_meta.json:model_id |
| `run.protocol_sha256` | ce116fe64a00b8b5509ae567a72973e85d1cf2120af725127b970bdb8885b7b8 |  | id | record | run_meta.json:protocol_sha256 |
| `run.protocol_commit` | 661b373b3bf8257e997cf5cebb8691ddc9e9d693 |  | id | record | run_meta.json:protocol_commit |
| `run.go_sha256` | 3f818deffaae5207acc0093dc82fc421b932a80821c5edc663f9a6ebbf1e3729 |  | id | record | run_meta.json:go_sha256 |
| `run.gold_sha256` | 8124c86c6f3ff55c40184f85be06b54a9ed289cdba1a625347efe4809544a1db |  | id | record | run_meta.json:gold_sha256 |
| `run.amendments` | 3 |  | count | record | run_meta.json:amendments |
| `fact.backend.direct` | 26 |  | packages | SCAN | facts.json:backend.direct |
| `fact.backend.closure` | 89 |  | packages | SCAN | facts.json:backend.closure |
| `fact.backend.mpl` | 3 |  | packages | SCAN | facts.json:backend.mpl |
| `fact.frontend.direct` | 15 |  | packages | SCAN | facts.json:frontend.direct |
