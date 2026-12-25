# Validation matrix

**VALIDATION-ONLY · EXPLORATORY MODEL DEVELOPMENT · SUBJECT TO MODEL-SELECTION BIAS · NOT CONFIRMATORY EVIDENCE**

## Ordered registry

Loss is on individually paired dates. The common score uses survivors only within each schedule. Runtime includes the original path run for pinned inputs.

|ID|Component|Value|Individual loss|Common score|Forecast pairs|Fallback|Excess T/fill|Net Sharpe|Runtime s|Screen|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
|0|default|None|0.108152|0.108768|48/48|4.17%|0.0415|0.94209|pinned|eligible|
|1|states|3|0.120341|—|48/48|43.75%|0.0360|0.93803|7.68|fallback|
|2|states|4|0.089036|—|48/48|93.75%|0.0068|0.88492|6.72|fallback|
|3|states|5|0.091971|—|48/48|95.83%|0.0045|0.89259|13.62|fallback|
|4|hmm_sessions|756|0.096850|—|48/48|16.67%|0.0396|0.89331|4.97|fallback|
|5|hmm_sessions|1260|0.099007|0.099129|48/48|0.00%|0.0281|0.88163|6.2|eligible|
|6|covariance_sessions|126|0.180557|—|48/48|33.33%|0.0210|0.92533|4.72|fallback|
|7|covariance_sessions|504|0.068985|0.0682|48/48|0.00%|0.0592|1.01035|5.01|proposal|
|8|refit|quarterly|0.097206|0.097298|48/48|0.00%|0.0378|0.93773|2.31|eligible|
|9|rebalance|quarterly|0.087484|0.087484|16/16|0.00%|0.0140|0.95759|4.05|proposal|
|10|shrinkage|diagonal_0.15|0.093078|—|48/48|4.17%|0.0240|0.94105|pinned|exploratory|
|11|shrinkage|ledoit_wolf|0.099815|—|48/48|4.17%|0.0286|0.91995|3.68|exploratory|
|12|state_ess|20|0.108152|0.108768|48/48|4.17%|0.0415|0.94209|3.55|eligible|
|13|state_ess|60|0.105751|—|48/48|20.83%|0.0408|0.95825|3.43|fallback|
|14|confidence|0.55|0.108768|0.108768|46/48|8.33%|0.0392|0.94175|3.39|eligible|
|15|confidence|0.7|0.109803|—|45/48|10.42%|0.0395|0.94149|3.55|coverage, fallback|
|16|turnover_penalty|0.001|0.108152|—|48/48|4.17%|0.0373|0.95108|3.59|exploratory|
|17|turnover_penalty|0.005|0.108152|—|48/48|4.17%|0.0258|0.96162|3.52|exploratory|
|18|max_weight|0.2|0.108152|0.108768|48/48|4.17%|0.0524|0.89385|3.53|eligible|
|19|max_weight|0.4|0.108152|0.108768|48/48|4.17%|0.0315|1.17662|3.67|eligible|
|20|estimation_window|expanding|0.162210|—|48/48|16.67%|0.0217|0.88659|9.41|fallback|

## Matched comparisons

A8 rows follow 3, 4 and 5 states. A6 follows 0.001 and 0.005. A7 uses the displayed bps versus zero. All daily contrasts use 1,007 pairs. Intervals are exploratory unadjusted 95% basic intervals.

|Arm|bps|Loss improvement|Net Sharpe change|Sharpe interval|Vol change|Drawdown change|Turnover change|Fallback|Coverage|
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
|A8|10|-0.012188|-0.004069|-0.10634, 0.12027|-0.000437|0.000591|-0.26647|43.75%|100.00%|
|A8|10|0.019117|-0.057174|-0.18989, 0.07162|0.000620|-0.000650|-1.66812|93.75%|100.00%|
|A8|10|0.016181|-0.049505|-0.18332, 0.07929|0.000648|-0.000650|-1.77741|95.83%|100.00%|
|A6|10|0.0|0.008987|-0.00230, 0.01953|0.000061|0.000118|-0.20473|4.17%|100.00%|
|A6|10|0.0|0.019524|-0.01690, 0.05849|0.000340|-0.000000|-0.75539|4.17%|100.00%|
|A1|10|-0.024281|-0.392323|-0.74080, -0.01110|0.000534|-0.009058|1.53418|0.00%|100.00%|
|A2|10|-0.039954|0.037029|-0.18713, 0.29171|-0.000130|0.001645|3.37579|0.00%|100.00%|
|A3|10|0.000191|0.007502|-0.01359, 0.02181|-0.000111|0.000008|-0.14640|0.00%|100.00%|
|A4|10|0.015074|-0.001040|-0.06133, 0.06317|-0.000613|0.001271|-0.84133|4.17%|100.00%|
|A5|10|0.008912|0.005382|-0.14113, 0.11880|-0.000573|-0.000416|-1.37695|4.17%|100.00%|
|A7|5|—|-0.009981|-0.01306, -0.00536|-0.000002|0.000000|0.00000|4.17%|100.00%|
|A7|10|—|-0.019979|-0.02616, -0.01070|-0.000003|0.000000|0.00000|4.17%|100.00%|
|A7|25|—|-0.050067|-0.06560, -0.02659|-0.000001|-0.000000|0.00000|4.17%|100.00%|
|A7|50|—|-0.100504|-0.13183, -0.05261|0.000017|0.000000|0.00000|4.17%|100.00%|

## State-count diagnostics

Ranked by within-fit training volatility. Occupancy is the average historical posterior mass fraction. ESS values average the dated state estimates.

- 2 states. Mean normalized entropy 0.0900, nonconverged fits 0.
  - occupancy 0.5031, 0.4969
  - ess 130.0219, 128.5131
  - durations 85.1248, 54.3834
- 3 states. Mean normalized entropy 0.0516, nonconverged fits 0.
  - occupancy 0.2911, 0.338, 0.3709
  - ess 80.7785, 93.8229, 96.7731
  - durations 48.667, 34.0718, 51.0533
- 4 states. Mean normalized entropy 0.0436, nonconverged fits 1.
  - occupancy 0.3503, 0.1397, 0.2387, 0.2712
  - ess 91.4032, 38.888, 63.9435, 70.3236
  - durations 57.348, 47.513, 22.4379, 31.5954
- 5 states. Mean normalized entropy 0.0626, nonconverged fits 1.
  - occupancy 0.2311, 0.1665, 0.1376, 0.1998, 0.2649
  - ess 63.1352, 48.5245, 40.0507, 56.1733, 69.493
  - durations 39.5204, 24.6443, 36.1661, 19.3797, 34.4869
