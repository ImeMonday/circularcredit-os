"""Step 6: individual-level models on the Nigeria Findex 2025 microdata (n = 1,000 adults).

Put the unzipped CSV (e.g. Findex_Microdata_2025_updateNigeria.csv) or the zip in data/raw/findex/.

Targets (derived Findex variables, validated against the report: account 63%, digital payment 54%):
    has_account     <- account
    digital_payment <- anydigpayment
Features: gender, age, education, income quintile, workforce status, urban/rural, mobile phone, internet use.
No outcome-related variable is a feature.

Outputs: outputs/metrics/nga_individual_metrics.json, outputs/tables/nga_access_gaps.csv,
         outputs/tables/nga_model_fairness.csv, outputs/tables/nga_shap_<target>.csv,
         outputs/tables/nga_unbanked_barriers_raw.csv, models/nga_<target>_{lgbm,logit}.joblib,
         outputs/figures/nga_shap_<target>.png
Coding assumed (confirm in the codebook): female 1=FEMALE 2=male (counter-intuitive; inferred because code 1 has lower account,
internet, phone, workforce and digital-payment rates, the known Nigerian pattern; weighted sample is 50/50); urbanicity 1=rural 2=urban;
emp_in 1=in workforce 2=out; inc_q 1=poorest 20% ... 5=richest; educ 1=primary or less 2=secondary 3=tertiary; con1 1=owns phone.
"""
import json
import sys
import warnings
import zipfile
from pathlib import Path

import joblib
import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shap  # noqa: E402
from sklearn.calibration import calibration_curve  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, roc_auc_score  # noqa: E402
from sklearn.model_selection import RepeatedStratifiedKFold  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning)
FEATURES = ["is_female", "age", "educ", "inc_q", "in_workforce", "urban", "mobile_phone", "internet_use"]
TARGETS = {"has_account": "account", "digital_payment": "anydigpayment"}
GROUPS = {
    "gender": ("is_female", {0: "Male", 1: "Female"}),
    "residence": ("urban", {0: "Rural", 1: "Urban"}),
    "income_quintile": ("inc_q", {1: "Poorest 20%", 2: "Q2", 3: "Q3", 4: "Q4", 5: "Richest 20%"}),
    "education": ("educ", {1: "Primary or less", 2: "Secondary", 3: "Tertiary"}),
    "age_band": ("age_band", None),
    "workforce": ("in_workforce", {0: "Outside workforce", 1: "In workforce"}),
}
N_BOOT = 500


def load_raw():
    need = {"economycode", "wgt", "account", "anydigpayment", "female", "age", "con1"}
    for f in sorted(C.RAW_FINDEX.glob("*.csv")):
        if need <= set(pd.read_csv(f, nrows=1).columns):
            return pd.read_csv(f, low_memory=False)
    for z in sorted(C.RAW_FINDEX.glob("*.zip")):
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if n.lower().endswith(".csv"):
                    df = pd.read_csv(zf.open(n), low_memory=False)
                    if need <= set(df.columns):
                        return df
    raise SystemExit(f"Findex microdata CSV (or zip) not found in {C.RAW_FINDEX}")


def prepare(raw):
    d = pd.DataFrame({
        "is_female": (raw.female == 1).astype(float), "age": raw.age.astype(float),
        "educ": raw.educ.astype(float), "inc_q": raw.inc_q.astype(float),
        "in_workforce": (raw.emp_in == 1).astype(float), "urban": (raw.urbanicity == 2).astype(float),
        "mobile_phone": (raw.con1 == 1).astype(float), "internet_use": raw.internet_use.astype(float)})
    d["age_band"] = pd.cut(d.age, [14, 24, 34, 49, 120], labels=["15-24", "25-34", "35-49", "50+"]).astype(str)
    y = {t: raw[col].astype(int).to_numpy() for t, col in TARGETS.items()}
    return d, y, raw.wgt.to_numpy(float)


def logit():
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))


def gbm():
    return lgb.LGBMClassifier(n_estimators=150, learning_rate=0.05, num_leaves=4, min_child_samples=15, subsample=0.8,
                              subsample_freq=1, colsample_bytree=0.8, reg_lambda=2.0, random_state=C.SEED, verbose=-1)


def oof(make, X, y, repeats=10):
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=repeats, random_state=C.SEED)
    s, n = np.zeros(len(y)), np.zeros(len(y))
    for tr, te in cv.split(X, y):
        m = make().fit(X.iloc[tr], y[tr])
        s[te] += m.predict_proba(X.iloc[te])[:, 1]
        n[te] += 1
    return s / n


def boot(fn, *arrs, n=N_BOOT):
    rng = np.random.default_rng(C.SEED)
    v = []
    for _ in range(n):
        i = rng.integers(0, len(arrs[0]), len(arrs[0]))
        try:
            v.append(fn(*[a[i] for a in arrs]))
        except ValueError:
            continue
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def cls_metrics(y, p, w):
    ts = np.linspace(0.1, 0.9, 81)
    f1 = [f1_score(y, p >= t, zero_division=0) for t in ts]
    fp, mp = calibration_curve(y, p, n_bins=5, strategy="quantile")
    return {"roc_auc": float(roc_auc_score(y, p)), "roc_auc_ci95": boot(roc_auc_score, y, p),
            "roc_auc_weighted": float(roc_auc_score(y, p, sample_weight=w)),
            "pr_auc": float(average_precision_score(y, p)), "pr_auc_ci95": boot(average_precision_score, y, p),
            "f1_at_0.5": float(f1_score(y, p >= 0.5, zero_division=0)),
            "f1_best_threshold_optimistic": float(max(f1)), "brier": float(brier_score_loss(y, p)),
            "calibration": {"mean_predicted": mp.round(3).tolist(), "fraction_positive": fp.round(3).tolist()},
            "base_rate_unweighted": float(y.mean())}


def wrate(y, w):
    return 100 * float(np.average(y, weights=w))


def gap_tables(d, y, w, target):
    rows = []
    for dim, (col, labels) in GROUPS.items():
        for val in sorted(d[col].dropna().unique(), key=str):
            m = (d[col] == val).to_numpy()
            if m.sum() < 15:
                continue
            lo, hi = boot(wrate, y[m], w[m])
            lab = labels.get(int(val), str(val)) if labels else str(val)
            rows.append({"target": target, "dimension": dim, "group": lab, "n": int(m.sum()),
                         "weighted_rate_pct": round(wrate(y[m], w[m]), 1), "ci95_low": round(lo, 1), "ci95_high": round(hi, 1)})
    return rows


def diff_ci(d, y, w, col, a, b):
    ma, mb = (d[col] == a).to_numpy(), (d[col] == b).to_numpy()
    rng = np.random.default_rng(C.SEED)
    v = []
    ia, ib = np.where(ma)[0], np.where(mb)[0]
    for _ in range(N_BOOT):
        sa, sb = rng.choice(ia, len(ia)), rng.choice(ib, len(ib))
        v.append(wrate(y[sa], w[sa]) - wrate(y[sb], w[sb]))
    est = wrate(y[ma], w[ma]) - wrate(y[mb], w[mb])
    return round(est, 1), [round(float(np.percentile(v, 2.5)), 1), round(float(np.percentile(v, 97.5)), 1)]


def fairness(d, y, p, target, thr=0.5):
    rows = []
    for dim, (col, labels) in GROUPS.items():
        for val in sorted(d[col].dropna().unique(), key=str):
            m = (d[col] == val).to_numpy()
            if m.sum() < 30:
                continue
            pos, neg = y[m] == 1, y[m] == 0
            pred = p[m] >= thr
            rows.append({"target": target, "dimension": dim, "group": labels.get(int(val), str(val)) if labels else str(val),
                         "n": int(m.sum()), "actual_rate": round(float(y[m].mean()), 3), "mean_predicted": round(float(p[m].mean()), 3),
                         "tpr": round(float(pred[pos].mean()), 3) if pos.any() else None,
                         "fpr": round(float(pred[neg].mean()), 3) if neg.any() else None,
                         "selection_rate": round(float(pred.mean()), 3)})
    out = pd.DataFrame(rows)
    gaps = out.groupby("dimension").tpr.agg(lambda s: s.max() - s.min()).round(3)
    out["tpr_gap_in_dimension"] = out.dimension.map(gaps)
    out["flag_tpr_gap_gt_0.10"] = out.tpr_gap_in_dimension > 0.10
    return out


def shap_for(model, X, target):
    sv = shap.TreeExplainer(model).shap_values(X)
    sv = sv[1] if isinstance(sv, list) else np.asarray(sv)
    sv = sv[:, :, 1] if sv.ndim == 3 else sv
    df = pd.DataFrame(sv, columns=X.columns)
    imp = df.abs().mean().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(6.5, 4))
    imp[::-1].plot.barh(ax=ax, color="#2a7f62")
    ax.set_xlabel("mean |SHAP| (log-odds)")
    ax.set_title(f"Nigeria adults: drivers of {target}")
    fig.tight_layout()
    fig.savefig(C.FIGURES / f"nga_shap_{target}.png", dpi=150)
    plt.close(fig)
    df.to_csv(C.TABLES / f"nga_shap_{target}.csv", index=False)
    return imp


def main():
    C.ensure_dirs()
    raw = load_raw()
    d, ys, w = prepare(raw)
    X = d[FEATURES]
    print(f"n = {len(raw)} adults; weighted account {wrate(ys['has_account'], w):.1f}%, "
          f"digital payment {wrate(ys['digital_payment'], w):.1f}% (report: 63 / 54)")
    out, gaps, fair = {"n": int(len(raw)), "features": FEATURES, "cv": "5-fold x 10 repeats, out-of-fold"}, [], []
    for t, y in ys.items():
        p_g, p_l = oof(gbm, X, y), oof(logit, X, y)
        out[t] = {"lightgbm": cls_metrics(y, p_g, w), "logistic": cls_metrics(y, p_l, w)}
        mdl_g, mdl_l = gbm().fit(X, y), logit().fit(X, y)
        imp = shap_for(mdl_g, X, t)
        out[t]["top_drivers_mean_abs_shap"] = {k: round(float(v), 4) for k, v in imp.items()}
        lr = mdl_l.named_steps["logisticregression"]
        out[t]["logit_std_coefficients"] = {f: round(float(c), 3) for f, c in zip(FEATURES, lr.coef_[0])}
        joblib.dump(mdl_g, C.MODELS / f"nga_{t}_lgbm.joblib")
        joblib.dump(mdl_l, C.MODELS / f"nga_{t}_logit.joblib")
        gaps += gap_tables(d, y, w, t)
        out[t]["gender_gap_pts_female_minus_male"], out[t]["gender_gap_ci95"] = diff_ci(d, y, w, "is_female", 1.0, 0.0)
        out[t]["residence_gap_pts_rural_minus_urban"], out[t]["residence_gap_ci95"] = diff_ci(d, y, w, "urban", 0.0, 1.0)
        fair.append(fairness(d, y, p_g, t))
        c = out[t]["lightgbm"]
        print(f"\n[{t}] LightGBM ROC-AUC {c['roc_auc']:.2f} {np.round(c['roc_auc_ci95'], 2)}  PR-AUC {c['pr_auc']:.2f}  "
              f"Brier {c['brier']:.3f} | logistic ROC-AUC {out[t]['logistic']['roc_auc']:.2f}")
        print("  drivers:", list(imp.index[:4]),
              f"\n  gender gap (F-M): {out[t]['gender_gap_pts_female_minus_male']} pts {out[t]['gender_gap_ci95']}",
              f"\n  rural-urban gap: {out[t]['residence_gap_pts_rural_minus_urban']} pts {out[t]['residence_gap_ci95']}")

    pd.DataFrame(gaps).to_csv(C.TABLES / "nga_access_gaps.csv", index=False)
    fdf = pd.concat(fair)
    fdf.to_csv(C.TABLES / "nga_model_fairness.csv", index=False)
    print("\nFairness flags (TPR gap > 0.10):", fdf[fdf["flag_tpr_gap_gt_0.10"]][["target", "dimension"]].drop_duplicates().values.tolist())

    # raw barrier answers among the unbanked (labels need the Findex codebook, so they are NOT interpreted here)
    unb = (raw.account == 0).to_numpy()
    rows = [{"variable": c, "n_unbanked_answered": int(raw.loc[unb, c].notna().sum()),
             "weighted_pct_yes": round(wrate((raw.loc[unb & raw[c].notna().to_numpy(), c] == 1).astype(int).to_numpy(),
                                             w[unb & raw[c].notna().to_numpy()]), 1)}
            for c in raw.columns if c.startswith("fin11") and raw.loc[unb, c].notna().any()]
    pd.DataFrame(rows).to_csv(C.TABLES / "nga_unbanked_barriers_raw.csv", index=False)
    out["unbanked_n"] = int(unb.sum())
    (C.METRICS / "nga_individual_metrics.json").write_text(json.dumps(out, indent=2))
    print("\nSaved metrics, gap tables, fairness table, SHAP tables, models.")


if __name__ == "__main__":
    main()
