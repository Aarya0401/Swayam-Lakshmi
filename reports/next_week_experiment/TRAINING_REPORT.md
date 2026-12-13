# Training report

Data: csv:swayam_lakshmi_final_data.csv label=next. Rows: 1680. At-risk share: 0.270.

Values are mean ± approx. 95% CI over 15 grouped test folds.

| model                          | accuracy@0.5   | recall@0.5   | roc_auc      | pr_auc       | brier        | threshold    | recall@tuned   | precision@tuned   | cost@tuned   |
|:-------------------------------|:---------------|:-------------|:-------------|:-------------|:-------------|:-------------|:---------------|:------------------|:-------------|
| baseline_always_stable         | 0.73 ±0.007    | 0.0 ±0.0     | 0.5 ±0.0     | 0.27 ±0.007  | nan          | nan          | 0.0 ±0.0       | 0.0 ±0.0          | 0.811 ±0.021 |
| baseline_flag_everyone         | 0.27 ±0.007    | 1.0 ±0.0     | 0.5 ±0.0     | 0.27 ±0.007  | nan          | nan          | 1.0 ±0.0       | 0.27 ±0.007       | 0.73 ±0.007  |
| baseline_repeat_this_week_flag | 0.561 ±0.014   | 0.191 ±0.021 | 0.5 ±0.0     | 0.27 ±0.007  | nan          | nan          | 0.191 ±0.021   | 0.19 ±0.021       | 0.876 ±0.026 |
| logreg                         | 0.729 ±0.005   | 0.069 ±0.011 | 0.64 ±0.014  | 0.395 ±0.016 | 0.188 ±0.004 | 0.244 ±0.025 | 0.677 ±0.088   | 0.34 ±0.024       | 0.638 ±0.02  |
| random_forest                  | 0.72 ±0.005    | 0.073 ±0.011 | 0.609 ±0.011 | 0.359 ±0.015 | 0.195 ±0.003 | 0.241 ±0.054 | 0.673 ±0.143   | 0.312 ±0.02       | 0.692 ±0.023 |
| xgb_plain                      | 0.697 ±0.009   | 0.146 ±0.015 | 0.575 ±0.013 | 0.329 ±0.013 | 0.214 ±0.006 | 0.201 ±0.069 | 0.64 ±0.138    | 0.315 ±0.024      | 0.702 ±0.027 |
| xgb_monotone                   | 0.696 ±0.013   | 0.104 ±0.024 | 0.529 ±0.01  | 0.302 ±0.012 | 0.216 ±0.005 | 0.154 ±0.078 | 0.742 ±0.129   | 0.278 ±0.013      | 0.744 ±0.026 |

Deployment gate: {'logreg': {'monotone': False, 'beats_trivial': True, 'cost': 0.638}, 'xgb_monotone': {'monotone': True, 'beats_trivial': False, 'cost': 0.744}}

**NO MODEL SAVED: no candidate passed the gate (see above). Do not ship a model from this data/label.**
