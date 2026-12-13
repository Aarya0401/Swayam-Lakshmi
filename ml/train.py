"""Honest evaluation + training. Fixes the paper's evaluation flaws:
 - majority-class and flag-everyone baselines
 - repeated grouped cross-validation (no business in both train and test) with confidence intervals
 - threshold tuned on a validation split inside each training fold using a stated cost ratio
 - PR-AUC, ROC-AUC, Brier score next to accuracy/recall
 - an 'oracle' that sees the hidden health, to show how much risk is truly unpredictable
 - monotone-constrained XGBoost, so a worse decline can never LOWER the risk
 - sensitivity to the simulator's noise settings

Usage:  python -m ml.train                      # synthetic data
        python -m ml.train --csv my_weekly.csv  # real/seed data with columns in ml.features.RAW + at_risk_next
"""
import argparse, json, os, time
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler
from xgboost import XGBClassifier

from .features import FEATURES, TYPE_ORDER, build_features
from .generate_data import simulate

MISS_COST, FALSE_ALARM_COST = 3.0, 1.0     # a missed at-risk business is 3x worse than a false alarm
MONO = {"profit_change_pct": -1, "profit_margin_change": -1, "revenue_change_pct": -1,
        "expense_change_pct": 1, "unsold_rate": 1, "unsold_rate_change": 1, "profit_margin": -1}


def make_model(name, seed=42):
    if name == "logreg":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
    if name == "random_forest":
        return RandomForestClassifier(n_estimators=150, min_samples_leaf=5, n_jobs=-1, random_state=seed)
    kw = dict(n_estimators=200, max_depth=4, learning_rate=0.1, eval_metric="logloss", random_state=seed, n_jobs=2)
    if name == "xgb_plain":
        return XGBClassifier(**kw)
    if name in ("xgb_monotone", "oracle_with_hidden_health"):
        cols = FEATURES + (["health"] if name.startswith("oracle") else [])
        return XGBClassifier(monotone_constraints=tuple(MONO.get(c, 0) for c in cols), **kw)
    raise ValueError(name)


def cols_for(name):
    return FEATURES + (["health"] if name.startswith("oracle") else [])


def cost(y, pred):
    fn = ((y == 1) & (pred == 0)).sum()
    fp = ((y == 0) & (pred == 1)).sum()
    return (MISS_COST * fn + FALSE_ALARM_COST * fp) / len(y)


def best_threshold(y, p):
    grid = np.linspace(0.05, 0.95, 91)
    return float(grid[int(np.argmin([cost(y, (p >= t).astype(int)) for t in grid]))])


def metrics(y, p, t):
    pred = (p >= t).astype(int)
    tp = ((y == 1) & (pred == 1)).sum()
    prec = tp / max(pred.sum(), 1)
    rec = tp / max((y == 1).sum(), 1)
    return dict(accuracy=(pred == y).mean(), precision=prec, recall=rec,
                f1=0 if prec + rec == 0 else 2 * prec * rec / (prec + rec), cost=cost(y, pred))


def group_folds(groups, k, seed):
    ids = np.unique(groups)
    rng = np.random.default_rng(seed)
    rng.shuffle(ids)
    return [set(ids[i::k]) for i in range(k)]


def evaluate(df, models, k=5, repeats=3, verbose=True, extra_baselines=None):
    y_all = df["at_risk_next"].values
    rows, thresholds = [], {m: [] for m in models}
    base = y_all.mean()
    for r in range(repeats):
        for f, test_groups in enumerate(group_folds(df["business_id"].values, k, seed=r)):
            te = df["business_id"].isin(test_groups).values
            tr_df, te_df = df[~te], df[te]
            ytr, yte = tr_df["at_risk_next"].values, te_df["at_risk_next"].values
            # inner split by business to choose the threshold without touching the test fold
            tr_ids = tr_df["business_id"].unique()
            rng = np.random.default_rng(100 + r * 10 + f)
            val_ids = set(rng.choice(tr_ids, size=max(1, len(tr_ids) // 5), replace=False))
            inner_val = tr_df["business_id"].isin(val_ids).values
            for name in models:
                c = cols_for(name)
                inner = make_model(name).fit(tr_df[~inner_val][c], ytr[~inner_val])
                thr = best_threshold(ytr[inner_val], inner.predict_proba(tr_df[inner_val][c])[:, 1])
                thresholds[name].append(thr)
                m = make_model(name).fit(tr_df[c], ytr)
                p = m.predict_proba(te_df[c])[:, 1]
                row = dict(model=name, repeat=r, fold=f, threshold=thr,
                           roc_auc=roc_auc_score(yte, p), pr_auc=average_precision_score(yte, p),
                           brier=brier_score_loss(yte, p))
                for tag, t in (("@0.5", 0.5), ("@tuned", thr)):
                    for k_, v in metrics(yte, p, t).items():
                        row[f"{k_}{tag}"] = v
                rows.append(row)
            # baselines: no model at all
            baselines = [("baseline_always_stable", np.zeros(len(yte), int)),
                         ("baseline_flag_everyone", np.ones(len(yte), int))]
            for bname, fn in (extra_baselines or {}).items():
                baselines.append((bname, np.asarray(fn(te_df)).astype(int)))
            for name, pred in baselines:
                row = dict(model=name, repeat=r, fold=f, threshold=np.nan, roc_auc=0.5,
                           pr_auc=yte.mean(), brier=np.nan)
                for k_, v in metrics(yte, pred.astype(float), 0.5).items():
                    row[f"{k_}@0.5"] = v
                    row[f"{k_}@tuned"] = v
                rows.append(row)
        if verbose:
            print(f"  repeat {r + 1}/{repeats} done", flush=True)
    res = pd.DataFrame(rows)
    return res, thresholds, base


def summarize(res):
    cols = [c for c in res.columns if c not in ("model", "repeat", "fold")]
    g = res.groupby("model")[cols]
    mean, sd, n = g.mean(), g.std(), g.size()
    ci = 1.96 * sd.div(np.sqrt(n), axis=0)   # approximate: folds overlap across repeats
    return mean, ci


def monotonicity_check(model_name, df, seed=42):
    """Sweep a collapsing profit with everything else at typical values. Must never fall."""
    m = make_model(model_name, seed).fit(df[cols_for(model_name)], df["at_risk_next"])
    typical = df[FEATURES].median().to_frame().T
    sweep = np.array([50, 0, -25, -50, -100, -200, -400, -800])
    X = pd.concat([typical] * len(sweep), ignore_index=True)
    X["profit_change_pct"] = sweep
    if "health" in cols_for(model_name):
        X["health"] = df["health"].median()
    p = m.predict_proba(X[cols_for(model_name)])[:, 1]
    return dict(zip(sweep.tolist(), p.round(3).tolist())), bool(np.all(np.diff(p) >= -1e-9))


def sensitivity(seeds=(0,)):
    out = []
    for label, kw in (("low noise", dict(shock_p=0.03, shock_scale=0.15, health_vol=0.04)),
                      ("base", dict()),
                      ("high noise", dict(shock_p=0.12, shock_scale=0.35, health_vol=0.12))):
        d = simulate(n_businesses=250, seed=7, **kw)
        res, _, base = evaluate(d, ["logreg", "xgb_monotone"], k=4, repeats=1, verbose=False)
        mean, _ = summarize(res)
        m = fit_importance(d)
        out.append(dict(setting=label, base_rate=round(base, 3),
                        logreg_pr_auc=round(mean.loc["logreg", "pr_auc"], 3),
                        xgb_monotone_pr_auc=round(mean.loc["xgb_monotone", "pr_auc"], 3),
                        top_feature=m))
    return out


def fit_importance(d):
    m = make_model("xgb_monotone").fit(d[FEATURES], d["at_risk_next"])
    imp = pd.Series(m.get_booster().get_score(importance_type="gain")).sort_values(ascending=False)
    return list(imp.index[:3])


def wrap_with_clip(model, lo, hi):
    """Pipeline that clips raw features to the range seen in training, so the app can call
    model.predict_proba(features) unchanged and still never see an absurd value."""
    from sklearn.preprocessing import FunctionTransformer
    from sklearn.pipeline import Pipeline
    lo_a = np.array([lo[c] for c in FEATURES], dtype=float)
    hi_a = np.array([hi[c] for c in FEATURES], dtype=float)
    return Pipeline([("clip", FunctionTransformer(np.clip, kw_args={"a_min": lo_a, "a_max": hi_a})),
                     ("model", model)])


def load_team_csv(path, label_mode):
    """Team weekly file (columns: business_id, business_type, week, quantity_produced, quantity_sold,
    selling_price, expenses, business_risk, risk_score ...). Features are RECOMPUTED with the app's own
    formulas so training matches what the live app will feed the model."""
    from .features import RAW
    raw = pd.read_csv(path)
    feats = build_features(raw[RAW])
    lab = raw[["business_id", "week", "business_risk"] + (["risk_score"] if "risk_score" in raw else [])]
    df = feats.merge(lab, on=["business_id", "week"], how="left")
    df = df.sort_values(["business_id", "week"]).dropna(subset=["profit_change_pct"]).reset_index(drop=True)
    if label_mode == "next":      # will this business be flagged at risk NEXT week?
        df["at_risk_next"] = df.groupby("business_id")["business_risk"].shift(-1)
        df = df.dropna(subset=["at_risk_next"])
    else:                          # same-week flag (what the paper used)
        df["at_risk_next"] = df["business_risk"]
    df["at_risk_next"] = df["at_risk_next"].astype(int)
    return df.reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--label", choices=["next", "current"], default="next",
                    help="next = flagged at risk NEXT week (early warning); current = same-week flag")
    ap.add_argument("--businesses", type=int, default=400)
    ap.add_argument("--out", default="models")
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    t0 = time.time()

    extra = {}
    if a.csv:
        df = load_team_csv(a.csv, a.label)
        source = f"csv:{os.path.basename(a.csv)} label={a.label}"
        if a.label == "next":   # strong naive baseline: just repeat this week's flag
            extra["baseline_repeat_this_week_flag"] = lambda t: t["business_risk"].values
        if a.label == "current" and "risk_score" in df:   # best possible given the label noise
            extra["ceiling_rule_risk_score>=3"] = lambda t: (t["risk_score"] >= 3).values
    else:
        df = simulate(n_businesses=a.businesses, seed=0)
        source = f"synthetic:{a.businesses} businesses (assumed parameters, not field data)"
    print(f"data: {len(df)} rows, {df['business_id'].nunique()} businesses, at-risk share {df['at_risk_next'].mean():.3f}")

    models = ["logreg", "random_forest", "xgb_plain", "xgb_monotone"]
    if "health" in df.columns:
        models.append("oracle_with_hidden_health")
    res, thr, base = evaluate(df, models, k=3 if a.quick else 5, repeats=1 if a.quick else 3, extra_baselines=extra)
    mean, ci = summarize(res)

    show = ["accuracy@0.5", "recall@0.5", "roc_auc", "pr_auc", "brier",
            "threshold", "recall@tuned", "precision@tuned", "cost@tuned"]
    table = mean[show].round(3).astype(str) + " ±" + ci[show].round(3).astype(str)
    order = ["baseline_always_stable", "baseline_flag_everyone"] + list(extra) + models
    table = table.loc[order]
    print("\n" + table.to_string())

    mono_plain, ok_plain = monotonicity_check("xgb_plain", df)
    mono_c, ok_c = monotonicity_check("xgb_monotone", df)
    print("\nrisk as profit_change_pct collapses (plain):    ", mono_plain, "monotone:", ok_plain)
    print("risk as profit_change_pct collapses (monotone): ", mono_c, "monotone:", ok_c)

    sens = sensitivity() if "health" in df.columns else []
    for s in sens:
        print("sensitivity", s)

    # ---- deployment gate: a model is saved only if it (1) never lowers risk as profit collapses and
    #      (2) beats BOTH trivial strategies (always-stable, flag-everyone) on expected cost, beyond the CI.
    trivial = min(mean.loc["baseline_always_stable", "cost@tuned"], mean.loc["baseline_flag_everyone", "cost@tuned"])
    verdicts = {}
    for n in ["logreg", "xgb_monotone"]:
        mono_n, ok_n = monotonicity_check(n, df)
        beats = bool(mean.loc[n, "cost@tuned"] + ci.loc[n, "cost@tuned"] < trivial)
        verdicts[n] = dict(monotone=ok_n, beats_trivial=beats, cost=round(float(mean.loc[n, "cost@tuned"]), 3))
    deployable = [n for n, v in verdicts.items() if v["monotone"] and v["beats_trivial"]]
    print("\ndeployment gate:", verdicts, f"(best trivial cost {trivial:.3f})")
    if not deployable:
        msg = "NO MODEL SAVED: no candidate passed the gate (see above). Do not ship a model from this data/label."
        print("\n" + msg)
        os.makedirs(a.out, exist_ok=True)
        with open(f"{a.out}/TRAINING_REPORT.md", "w") as f:
            f.write(f"# Training report\n\nData: {source}. Rows: {len(df)}. At-risk share: {base:.3f}.\n\n")
            f.write(f"Values are mean ± approx. 95% CI over {len(res[res.model == 'logreg'])} grouped test folds.\n\n")
            f.write(table.to_markdown() + "\n\n" + f"Deployment gate: {verdicts}\n\n**{msg}**\n")
        return
    chosen = min(deployable, key=lambda n: mean.loc[n, "cost@tuned"])
    mono_chosen, ok_chosen = monotonicity_check(chosen, df)
    print(f"\nchosen model: {chosen}  (lowest expected cost among models that passed the gate)")
    os.makedirs(a.out, exist_ok=True)
    enc = LabelEncoder().fit(TYPE_ORDER)
    joblib.dump(enc, f"{a.out}/business_type_encoder_v2.pkl")
    final_thr = float(np.median(thr[chosen]))
    lo, hi = df[FEATURES].quantile(0.001), df[FEATURES].quantile(0.999)
    joblib.dump(wrap_with_clip(make_model(chosen), lo, hi).fit(df[FEATURES], df["at_risk_next"]), f"{a.out}/business_risk_model_v2.pkl")
    xgb_thr = float(np.median(thr["xgb_monotone"]))
    joblib.dump(wrap_with_clip(make_model("xgb_monotone"), lo, hi).fit(df[FEATURES], df["at_risk_next"]), f"{a.out}/business_risk_model_v2_xgb.pkl")
    meta = dict(features=FEATURES, model_type=chosen, threshold=round(final_thr, 3),
                xgb_monotone_threshold=round(xgb_thr, 3), miss_to_false_alarm_cost=MISS_COST / FALSE_ALARM_COST,
                clip_low=df[FEATURES].quantile(0.001).to_dict(), clip_high=df[FEATURES].quantile(0.999).to_dict(),
                label=("flagged at risk NEXT week (team's risk_score rule, shifted one week ahead)" if a.csv and a.label == "next" else
                       "same-week risk flag" if a.csv else "profit margin < 25% in either of the next 2 weeks"),
                risk_bands=dict(stable_below=round(final_thr, 3), watch_below=0.5),   # watch starts at the tuned alert level; at-risk = more likely than not
                data_source=source, rows=int(len(df)), base_rate=round(float(base), 3), seconds=round(time.time() - t0))
    json.dump(meta, open(f"{a.out}/model_meta_v2.json", "w"), indent=2)

    with open(f"{a.out}/TRAINING_REPORT.md", "w") as f:
        f.write(f"# Training report\n\nData: {source}. Rows: {len(df)}. At-risk share: {base:.3f}.\n\n")
        f.write(f"Values are mean ± approx. 95% CI over {len(res[res.model == 'logreg'])} grouped test folds.\n\n")
        f.write(table.to_markdown() + "\n\n")
        f.write(f"Saved model: {chosen} (lowest expected cost). Threshold: {final_thr:.2f}. Risk never falls as profit collapses: {ok_chosen}\n\n")
        f.write(f"Risk when profit collapses, plain XGBoost: {mono_plain} (never decreases: {ok_plain})\n\n")
        f.write(f"Risk when profit collapses, monotone XGBoost: {mono_c} (never decreases: {ok_c})\n\n")
        if sens:
            f.write("Sensitivity to simulator noise:\n\n" + pd.DataFrame(sens).to_markdown(index=False) + "\n")
    print(f"\nsaved to {a.out}/  ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
