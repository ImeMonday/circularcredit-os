"""Step 3: economy-level ML. Which economies lag on financial access/use, and what drives it?

For each outcome in config.TARGETS (adults %, Findex 2025) we train
  * a classifier   : "laggard" = value below the threshold  -> ROC-AUC, PR-AUC, F1, Brier, calibration, SHAP
  * a regressor    : the value itself                       -> R2, MAE, RMSE, Spearman
using IMF FAS supply indicators + connectivity (mobile phone, internet) as features. The outcome itself and the
other Findex outcomes are never features (no leakage). n is ~100-140 economies, so evaluation is repeated
stratified 5-fold cross-validation with out-of-fold predictions, and 95% bootstrap intervals are reported.

Outputs: models/*.joblib, models/feature_spec.json, outputs/metrics/*.json, outputs/metrics/summary.csv,
         outputs/tables/oof_predictions.csv, outputs/tables/shap_<target>.csv, outputs/figures/*.png
"""
import json
import sys
import warnings
from pathlib import Path

import joblib
import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shap  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402
from sklearn.calibration import calibration_curve  # noqa: E402
from sklearn.compose import ColumnTransformer  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression, Ridge  # noqa: E402
from sklearn.metrics import (average_precision_score, brier_score_loss, f1_score, mean_absolute_error,  # noqa: E402
                             mean_squared_error, r2_score, roc_auc_score)
from sklearn.model_selection import RepeatedKFold, RepeatedStratifiedKFold  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import FunctionTransformer, StandardScaler  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning)
FEATURES = C.FAS_FEATURES + C.FINDEX_FEATURES
N_SPLITS, N_REPEATS, N_BOOT = 5, 5, 500


def lgbm_cls():
    return lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=7, min_child_samples=5, subsample=0.8,
                              subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, random_state=C.SEED, verbose=-1)


def lgbm_reg():
    return lgb.LGBMRegressor(n_estimators=200, learning_rate=0.05, num_leaves=7, min_child_samples=5, subsample=0.8,
                             subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, random_state=C.SEED, verbose=-1)


def linear_prep(cols):
    log_cols = [c for c in cols if c in C.HEAVY_TAILED]
    lin_cols = [c for c in cols if c not in log_cols]
    log_pipe = Pipeline([("log", FunctionTransformer(np.log1p, validate=False)),
                         ("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())])
    lin_pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())])
    return ColumnTransformer([("log", log_pipe, log_cols), ("lin", lin_pipe, lin_cols)])


def baseline_cls(cols):
    return Pipeline([("prep", linear_prep(cols)), ("m", LogisticRegression(C=0.5, max_iter=3000))])


def baseline_reg(cols):
    return Pipeline([("prep", linear_prep(cols)), ("m", Ridge(alpha=3.0))])


def oof_predict(make_model, X, y, cls, seed=C.SEED):
    """Repeated K-fold out-of-fold predictions, averaged over repeats."""
    cv = (RepeatedStratifiedKFold if cls else RepeatedKFold)(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=seed)
    s, n = np.zeros(len(y)), np.zeros(len(y))
    split_iter = cv.split(X, y)
    for tr, te in split_iter:
        mdl = make_model()
        mdl.fit(X.iloc[tr], y[tr])
        s[te] += mdl.predict_proba(X.iloc[te])[:, 1] if cls else mdl.predict(X.iloc[te])
        n[te] += 1
    return s / n


def boot_ci(fn, y, p, n=N_BOOT, seed=C.SEED):
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        if len(np.unique(y[idx])) < 2 and fn in (roc_auc_score, average_precision_score):
            continue
        vals.append(fn(y[idx], p[idx]))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def cls_metrics(y, p):
    ts = np.linspace(0.1, 0.9, 81)
    f1s = [f1_score(y, p >= t, zero_division=0) for t in ts]
    frac_pos, mean_pred = calibration_curve(y, p, n_bins=5, strategy="quantile")
    return {
        "roc_auc": float(roc_auc_score(y, p)), "roc_auc_ci95": boot_ci(roc_auc_score, y, p),
        "pr_auc": float(average_precision_score(y, p)), "pr_auc_ci95": boot_ci(average_precision_score, y, p),
        "f1_at_0.5": float(f1_score(y, p >= 0.5, zero_division=0)),
        "f1_best_threshold_optimistic": float(max(f1s)), "best_threshold": float(ts[int(np.argmax(f1s))]),
        "brier": float(brier_score_loss(y, p)),
        "calibration": {"mean_predicted": mean_pred.round(3).tolist(), "fraction_positive": frac_pos.round(3).tolist()},
        "base_rate": float(np.mean(y)),
    }


def reg_metrics(y, p):
    return {"r2": float(r2_score(y, p)), "r2_ci95": boot_ci(r2_score, y, p),
            "mae": float(mean_absolute_error(y, p)), "rmse": float(np.sqrt(mean_squared_error(y, p))),
            "spearman": float(spearmanr(y, p)[0])}


def shap_table(model, X, name):
    exp = shap.TreeExplainer(model)
    sv = exp.shap_values(X)
    if isinstance(sv, list):
        sv = sv[1]
    sv = np.asarray(sv)
    if sv.ndim == 3:
        sv = sv[:, :, 1]
    df = pd.DataFrame(sv, columns=X.columns)
    imp = df.abs().mean().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    imp.head(10)[::-1].plot.barh(ax=ax, color="#2a7f62")
    ax.set_xlabel("mean |SHAP| (impact on predicted laggard probability, log-odds)")
    ax.set_title(f"Drivers of low {name}")
    fig.tight_layout()
    fig.savefig(C.FIGURES / f"shap_{name}.png", dpi=150)
    plt.close(fig)
    return df, imp


def main():
    C.ensure_dirs()
    path = C.PROCESSED / "macro_table.csv"
    if not path.exists():
        raise SystemExit("Run scripts/02_build_macro_table.py first.")
    df = pd.read_csv(path)
    oof = df[["economy"]].copy()
    summary, spec = [], {"features": FEATURES, "targets": C.TARGETS, "seed": C.SEED, "models": {}}

    for target, thr in C.TARGETS.items():
        d = df[df[target].notna()].reset_index(drop=True)
        X = d[FEATURES].astype(float)
        y_cont = d[target].to_numpy(float)
        y = (y_cont < thr).astype(int)
        if min(y.sum(), len(y) - y.sum()) < 10:
            print(f"[skip] {target}: too few examples in one class ({y.sum()} laggards of {len(y)})")
            continue
        print(f"\n=== {target}: n={len(d)}, laggards (<{thr:g}%) = {y.sum()} ===")

        p_lgb = oof_predict(lgbm_cls, X, y, True)
        p_base = oof_predict(lambda: baseline_cls(FEATURES), X, y, True)
        r_lgb = oof_predict(lgbm_reg, X, y_cont, False)
        r_base = oof_predict(lambda: baseline_reg(FEATURES), X, y_cont, False)

        metrics = {"target": target, "laggard_threshold_pct": thr, "n": int(len(d)), "n_laggards": int(y.sum()),
                   "cv": f"{N_SPLITS}-fold x {N_REPEATS} repeats, out-of-fold",
                   "classification": {"lightgbm": cls_metrics(y, p_lgb), "logistic_baseline": cls_metrics(y, p_base)},
                   "regression": {"lightgbm": reg_metrics(y_cont, r_lgb), "ridge_baseline": reg_metrics(y_cont, r_base)},
                   "features": FEATURES}

        # final fits on all rows (used for SHAP and the app)
        clf = lgbm_cls().fit(X, y)
        reg = lgbm_reg().fit(X, y_cont)
        sh, imp = shap_table(clf, X, target)
        sh.insert(0, "economy", d.economy.values)
        sh.to_csv(C.TABLES / f"shap_{target}.csv", index=False)
        metrics["top_drivers_mean_abs_shap"] = {k: round(float(v), 4) for k, v in imp.head(8).items()}
        metrics["medians_for_missing"] = {c: (None if np.isnan(X[c].median()) else float(X[c].median())) for c in FEATURES}

        joblib.dump(clf, C.MODELS / f"{target}_laggard_lgbm.joblib")
        joblib.dump(reg, C.MODELS / f"{target}_level_lgbm.joblib")
        (C.METRICS / f"{target}_metrics.json").write_text(json.dumps(metrics, indent=2))
        spec["models"][target] = {"classifier": f"{target}_laggard_lgbm.joblib", "regressor": f"{target}_level_lgbm.joblib"}

        # out-of-fold predictions for the app: expected level and over/under-performance
        tmp = pd.DataFrame({"economy": d.economy, f"p_laggard_{target}": p_lgb, f"expected_{target}": np.clip(r_lgb, 0, 100)})
        tmp[f"gap_{target}"] = d[target].values - tmp[f"expected_{target}"]
        oof = oof.merge(tmp, on="economy", how="left")

        c, r = metrics["classification"]["lightgbm"], metrics["regression"]["lightgbm"]
        b = metrics["classification"]["logistic_baseline"]
        summary.append({"target": target, "n": len(d), "laggards": int(y.sum()),
                        "lgbm_roc_auc": round(c["roc_auc"], 3), "lgbm_pr_auc": round(c["pr_auc"], 3),
                        "lgbm_f1@0.5": round(c["f1_at_0.5"], 3), "lgbm_brier": round(c["brier"], 3),
                        "logit_roc_auc": round(b["roc_auc"], 3), "reg_r2": round(r["r2"], 3), "reg_mae_pts": round(r["mae"], 2)})
        print(pd.DataFrame(summary).tail(1).T.to_string(header=False))
        print("top drivers:", list(imp.head(5).index))

    oof.to_csv(C.TABLES / "oof_predictions.csv", index=False)
    pd.DataFrame(summary).to_csv(C.METRICS / "summary.csv", index=False)
    (C.MODELS / "feature_spec.json").write_text(json.dumps(spec, indent=2))
    print("\nSaved models, metrics, SHAP tables and oof_predictions.csv")


if __name__ == "__main__":
    main()
