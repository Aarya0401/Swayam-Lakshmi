# What the team's own data says (for the paper)

Data: 60 businesses, 1,740 weekly rows, 27.1% at-risk. Tested only on businesses the model never saw
(5 groups x 3 repeats = 15 test folds). Numbers are mean +/- approx. 95% CI. Full table: `models/TRAINING_REPORT.md`.

## 1. The 70-74% accuracy is almost the best anyone could do
- "Always say stable" scores 72.9% accuracy without any model.
- The best possible rule (use the risk_score the label was made from, flag at 3 or more) scores only **76.1%**,
  because the label has 5% flipped answers plus a probabilistic draw built in.
- All models score 74.0-75.4%. They are at the ceiling, and they got there by learning the label formula, which is what
  the paper worried about in Iteration 1. Say this openly; do not present 74.1% as a result about real businesses.

## 2. "XGBoost beats everything" is not supported
The paper's table (XGBoost 74.1% accuracy, recall 0.37) is reproduced exactly by `compare_models.py`, which uses ONE random
split (seed 42, about 12 test businesses). It is a single draw, not a stable ranking.
Logistic regression, random forest, XGBoost and monotone XGBoost are statistically tied (overlapping CIs).
Plain XGBoost had the lowest accuracy (74.0%) and the highest expected cost (0.536 vs 0.494-0.508).

Over 10 different random splits (`model/compare_models.py`) accuracy is 74.9-75.9% for all four families against 72.8% for
"always stable". The model with the best recall was XGBoost in 5 splits, LightGBM in 3, Random Forest in 2: no stable winner.

## 3. Recall was low because of the 0.5 cut-off, not because the task is impossible
At the default 0.5 cut-off recall is 0.25-0.40. With the cut-off tuned (a miss costs 3x a false alarm, chosen on a
validation split inside each training fold) recall is 0.65-0.69 at precision 0.42-0.46.

## 4. A real safety problem, confirmed
As profit collapses, plain XGBoost's risk goes UP then FLAT then stays well below the peak; with the monotone
constraint, risk never falls as things get worse. The paper's out-of-distribution finding is reproducible and fixable.

## 5. Early warning (next week) does NOT work on this data
Label = "flagged at risk next week". Carrying forward this week's flag scores **56% accuracy, worse than always
saying stable (73%)**. Best model PR-AUC 0.395 vs 0.27 base rate. No model passed the deployment gate
(`reports/next_week_experiment/TRAINING_REPORT.md`). Why: the flag is built from week-over-week drops, and the generator's
weekly shocks are independent, so a bad week is usually followed by a rebound. For Phase 2, define "at risk" on a
persistent outcome (for example margin below a floor for 2 weeks) together with the partner organisation.

## 6. Data issue to mention
111 of 1,800 weeks (6%) show 1-2 unsold pieces even when everything sold. The live app computes 0 for those weeks.
The new model was trained on features computed the way the live app computes them.

## 7. Feature importance depends on how you measure it
With permutation importance on unseen businesses (`model/feature_importance.py`, logistic regression) the top features are
revenue_change_pct (0.137), expense_change_pct (0.107) and profit_change_pct (0.048). The paper's claim that profit_change_pct and
profit_margin_change top all tree models came from built-in importance on one split. Either way, the label is built from five rules
(revenue change < -3, expense change > 5, profit change < -5, margin change < -3, unsold-rate change > 3), so the top features simply
mirror those rules. Do not present them as discoveries about real businesses.

## 8. Reproducibility (good news)
`model/generate_data.py` regenerates both CSV files byte-for-byte (fixed seed), and `model/compare_models.py` reproduces the paper's
table at seed 42. Say so in the paper.
