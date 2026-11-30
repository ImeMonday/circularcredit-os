"""CircularCredit OS - Streamlit app (Macro Explorer, Nigeria Individuals, Underwriting Lab).

Place at app/streamlit_app.py (or the project root) and run from the project root:
    streamlit run app/streamlit_app.py
Needs the Phase 1 outputs (scripts 02-05) and:  pip install streamlit plotly
"""
import copy
import json
import sys
from pathlib import Path

import joblib
import pandas as pd
import plotly.express as px
import streamlit as st

HERE = Path(__file__).resolve()
ROOT = next(p for p in [HERE.parent, *HERE.parents] if (p / "src" / "sme_engine.py").exists())
sys.path.insert(0, str(ROOT))
from src import config as C  # noqa: E402
from src.sme_engine import DEFAULT_ASSUMPTIONS, SME, UPGRADES, decision_receipt, green_scenario, underwrite  # noqa: E402

st.set_page_config(page_title="CircularCredit OS", layout="wide")

OUTCOMES = {"has_account": "Has an account", "digital_payment": "Made/received a digital payment",
            "borrowed_formally": "Borrowed formally"}
FEATS = {"internet_use": "Internet use (%)", "mobile_phone": "Owns a mobile phone (%)",
         "branches_per_100k": "Bank branches per 100k adults", "atms_per_100k": "ATMs per 100k adults",
         "deposit_accts_per_1000": "Deposit accounts per 1,000 adults", "total_loans_pct_gdp": "Bank loans (% GDP)",
         "sme_loans_pct_gdp": "Reported SME loans (% GDP)",
         "digital_first_index": "Digital-first access index (proxy, not environmental performance)"}
FIELDS = [("monthly_revenue", "Monthly revenue"), ("material_spend", "Material spend"), ("fuel_spend", "Fuel spend"),
          ("grid_energy_spend", "Grid energy spend"), ("other_opex", "Other opex"),
          ("waste_value", "Waste value (part of materials)"), ("existing_debt_service", "Existing debt service")]


EXTRA = {"loan_accts_per_1000": "Loan accounts per 1,000 adults", "total_deposits_pct_gdp": "Bank deposits (% GDP)",
         "mm_accounts_per_1000": "Mobile money accounts per 1,000 adults", "mm_agents_per_100k": "Mobile money agents per 100k adults",
         "mm_value_pct_gdp": "Mobile money transactions (% GDP)", "gender_ratio_borrowers": "Female/male borrower ratio",
         "sme_share_of_corp_loan_accts": "SME share of corporate loan accounts"}


def lab(i):
    return FEATS.get(i) or EXTRA.get(i) or i.replace("_", " ")


def fmt(v, suffix="%"):
    return "n/a" if pd.isna(v) else f"{v:.0f}{suffix}"


def _read(path, kind):
    if not path.exists():
        return None
    return pd.read_csv(path) if kind == "csv" else json.loads(path.read_text())


@st.cache_data
def load(kind, rel):
    return _read(ROOT / rel, kind)


# ------------------------------------------------------------------ page 1
def macro_page():
    df = load("csv", "outputs/tables/macro_country_table.csv")
    if df is None:
        st.error("Run scripts 02-04 first (outputs/tables/macro_country_table.csv is missing).")
        return
    countries = sorted(df.economy)
    c1, c2, c3 = st.columns([1.2, 1.2, 1.6])
    country = c1.selectbox("Economy", countries, index=countries.index("Nigeria") if "Nigeria" in countries else 0)
    target = c2.selectbox("Outcome", list(OUTCOMES), format_func=OUTCOMES.get)
    xcol = c3.selectbox("Compare against", list(FEATS), format_func=FEATS.get)
    row = df[df.economy == country].iloc[0]
    gap_col, exp_col = f"gap_{target}", f"expected_{target}"
    k = st.columns(4)
    k[0].metric(OUTCOMES[target], fmt(row[target]))
    if exp_col in df and pd.notna(row.get(exp_col)):
        k[1].metric("Expected from supply + connectivity", fmt(row[exp_col]),
                    delta=f"{row[gap_col]:+.1f} pts vs expected")
    k[2].metric("Internet use", fmt(row.internet_use))
    k[3].metric("Typology", str(row.typology).split(":")[0])
    st.caption(str(row.typology))
    if isinstance(row.dq_flags, str) and row.dq_flags:
        st.warning("Data-quality flags: " + row.dq_flags)

    d = df.dropna(subset=[target, xcol]).copy()
    d["group"] = d.economy.map(lambda e: "Selected" if e == country else "Other economies")
    fig = px.scatter(d, x=xcol, y=target, color="group", hover_name="economy", log_x=xcol in C.HEAVY_TAILED,
                     color_discrete_map={"Selected": "#d1495b", "Other economies": "#7a8b99"},
                     labels={xcol: FEATS[xcol], target: OUTCOMES[target] + " (% adults)"})
    fig.update_traces(marker_size=9)
    st.plotly_chart(fig)

    m, sh = load("json", f"outputs/metrics/{target}_metrics.json"), load("csv", f"outputs/tables/shap_{target}.csv")
    left, right = st.columns(2)
    if sh is not None:
        imp = sh.drop(columns="economy").abs().mean().sort_values(ascending=False).head(8)
        left.subheader("Key drivers of low access")
        left.plotly_chart(px.bar(x=imp.values[::-1], y=[lab(i) for i in imp.index[::-1]], orientation="h",
                                 labels={"x": "mean |SHAP|", "y": ""}))
        left.caption("Mean |SHAP| of the laggard classifier. An association, not a causal effect.")
        r = sh[sh.economy == country]
        if not r.empty:
            right.subheader(f"Why {country}?")
            s = r.drop(columns="economy").iloc[0].sort_values(key=abs, ascending=False).head(6)[::-1]
            right.plotly_chart(px.bar(x=s.values, y=[lab(i) for i in s.index], orientation="h",
                                      color=["toward laggard" if v > 0 else "away from laggard" for v in s.values],
                                      color_discrete_map={"toward laggard": "#d1495b", "away from laggard": "#2a7f62"},
                                      labels={"x": "SHAP (log-odds)", "y": "", "color": ""}))
            right.caption("Positive = pushes toward 'laggard', negative = away (log-odds).")
    if m:
        def ci(x):
            return f"{x[0]:.2f} to {x[1]:.2f}"
        c, b = m["classification"]["lightgbm"], m["classification"]["logistic_baseline"]
        rows = [{"Model": "LightGBM", "ROC-AUC": f"{c['roc_auc']:.2f} ({ci(c['roc_auc_ci95'])})",
                 "PR-AUC": f"{c['pr_auc']:.2f} ({ci(c['pr_auc_ci95'])})", "F1@0.5": f"{c['f1_at_0.5']:.2f}",
                 "Brier": f"{c['brier']:.2f}", "R2 (level)": f"{m['regression']['lightgbm']['r2']:.2f}"},
                {"Model": "Logistic baseline", "ROC-AUC": f"{b['roc_auc']:.2f} ({ci(b['roc_auc_ci95'])})",
                 "PR-AUC": f"{b['pr_auc']:.2f} ({ci(b['pr_auc_ci95'])})", "F1@0.5": f"{b['f1_at_0.5']:.2f}",
                 "Brier": f"{b['brier']:.2f}", "R2 (level)": f"{m['regression']['ridge_baseline']['r2']:.2f}"}]
        st.subheader("Model quality (out-of-fold)")
        st.table(pd.DataFrame(rows).set_index("Model"))
        st.caption(f"n = {m['n']} economies; laggard = below {m['laggard_threshold_pct']:g}%; {m['cv']}. "
                   "Small n means wide intervals.")
    if gap_col in df:
        st.subheader("Over- and under-performers vs. what supply and connectivity predict")
        cols = ["economy", target, exp_col, gap_col]
        a, b2 = st.columns(2)
        a.caption("Furthest below expected")
        a.dataframe(df.dropna(subset=[gap_col]).nsmallest(8, gap_col)[cols].round(1), hide_index=True)
        b2.caption("Furthest above expected")
        b2.dataframe(df.dropna(subset=[gap_col]).nlargest(8, gap_col)[cols].round(1), hide_index=True)


# ------------------------------------------------------------------ page 2
def lab_page():
    sm = load("csv", "data/processed/synthetic_smes.csv")
    if sm is None:
        st.error("Run scripts/05_generate_synthetic_smes.py first.")
        return
    st.warning("All SME profiles are SYNTHETIC. Scores and decisions are deterministic rules, not trained models.")
    macro = load("csv", "outputs/tables/macro_country_table.csv")
    if macro is not None and (macro.economy == "Nigeria").any():
        n = macro[macro.economy == "Nigeria"].iloc[0]
        if pd.notna(n.get("expected_borrowed_formally")):
            st.info(f"Context: Nigeria formal borrowing is {n.borrowed_formally:.0f}% of adults vs "
                    f"{n.expected_borrowed_formally:.0f}% expected from supply and connectivity.")

    A = copy.deepcopy(DEFAULT_ASSUMPTIONS)
    with st.sidebar.expander("Assumptions (editable)"):
        A["base_rate_annual"]["value"] = st.number_input("Base rate (per year)", 0.05, 0.60, 0.22, 0.01)
        A["tenor_months"]["value"] = st.number_input("Tenor (months)", 6, 60, 24, 6)
        A["diesel_price_usd_per_litre"]["value"] = st.number_input("Diesel price (USD/litre)", 0.2, 3.0, 1.0, 0.05)
        A["min_dscr"]["value"] = st.number_input("Minimum DSCR", 1.0, 2.0, 1.20, 0.05)
        st.caption("Still ILLUSTRATIVE: " + ", ".join(k for k, x in A.items() if x["status"] == "ILLUSTRATIVE"))

    st.subheader("1 · Choose an SME")
    c1, c2 = st.columns(2)
    sector = c1.selectbox("Sector", sorted(sm.sector.unique()))
    pool = sm[sm.sector == sector].assign(fuel_share=lambda x: x.fuel_spend / x.monthly_revenue)
    pool = pool.assign(rank=(pool.ledger_months < 12).astype(int)).sort_values(["rank", "fuel_share"], ascending=[True, False])
    sid = c2.selectbox("SME", pool.sme_id.tolist())  # fuel-heavy, established SMEs first: the most telling demos
    base = sm[sm.sme_id == sid].iloc[0].to_dict()
    with st.expander("Edit ledger inputs (monthly, USD)"):
        cols = st.columns(4)
        for i, (f, lab) in enumerate(FIELDS):
            base[f] = cols[i % 4].number_input(lab, 0.0, 1e7, float(base[f]), 50.0, key=f"{sid}_{f}")
        base["circular_input_share"] = cols[3].slider("Circular input share", 0.0, 1.0, float(base["circular_input_share"]),
                                                      0.01, key=f"{sid}_circ")
        base["ledger_months"] = cols[0].number_input("Ledger months", 1, 120, int(base["ledger_months"]), 1, key=f"{sid}_led")
    s = SME(**{f: (str(base[f]) if f in ("sme_id", "sector", "country") else bool(base[f]) if f == "synthetic"
                   else int(base[f]) if f == "ledger_months" else float(base[f])) for f in SME.__dataclass_fields__})
    req = st.number_input("Working-capital request (USD)", 500.0, 500000.0, float(max(500.0, round(s.monthly_revenue * 2, -2))),
                          500.0, key=f"req_{sid}")

    st.subheader("2 · Underwriting decision")
    r = underwrite(s, req, A)
    (st.success if r["decision"] == "APPROVE" else st.error if r["decision"] == "DECLINE" else st.warning)(
        f"{r['decision']} · approved ${r['approved_usd']:,.0f} of ${r['requested_usd']:,.0f}"
        + (" · thin file: limit haircut applied" if r["thin_file"] else ""))
    m = st.columns(4)
    m[0].metric("DSCR at request", r["dscr_at_request"])
    m[1].metric("DSCR at approved", r["dscr_at_approved"] if r["approved_usd"] > 0 else "n/a")
    m[2].metric("Resource score (0-100)", r["resource_score"])
    m[3].metric("Green programme", "Eligible" if r["green_programme_eligible"] else "Not yet")
    a, b = st.columns(2)
    a.caption("Rules triggered")
    a.dataframe(pd.DataFrame(r["rules"]).astype(str), hide_index=True)
    b.caption("Resource score components (0 = poor, 1 = good)")
    b.bar_chart(pd.Series({k: v["score"] for k, v in r["resource_components"].items()}))

    st.subheader("3 · Test a green upgrade")
    up = st.selectbox("Upgrade", list(UPGRADES), format_func=lambda k: UPGRADES[k]["label"])
    cap = UPGRADES[up]["capex_usd"]
    alloc = st.slider("Green tranche (USD)", 0, int(cap), int(cap), 500)
    g = green_scenario(s, req, up, float(alloc), A)

    def line(name, x):
        return {"Scenario": name, "Decision": x["decision"], "Requested": x["requested_usd"],
                "Approved": x["approved_usd"], "DSCR": x["dscr_at_approved"] if x["approved_usd"] > 0 else None, "Resource score": x["resource_score"],
                "Rate": f"{x['rate_annual']:.1%}"}
    st.dataframe(pd.DataFrame([line("Baseline (working capital only)", g["baseline"]),
                               line("Same total ask, no upgrade", g["same_total_no_upgrade"]),
                               line("After verified upgrade", g["after_verified"])]), hide_index=True)
    k = st.columns(6)
    k[0].metric("Score gain", g["score_gain"])
    k[1].metric("Rate step-down", f"{g['stepdown_bps']} bps")
    k[2].metric("Payback", "n/a" if g["payback_months"] is None else f"{g['payback_months']:.0f} months")
    k[3].metric("CO2e avoided", f"{g['co2e_avoided_tonnes_per_year']:.1f} t/yr")
    k[4].metric("Waste avoided", f"${g['waste_value_avoided_per_month_usd']:,.0f}/mo")
    k[5].metric("Approved vs no upgrade", f"${g['after_verified']['approved_usd'] - g['same_total_no_upgrade']['approved_usd']:+,.0f}")
    st.caption(g["note"] + " Step-down locks only after: " + "; ".join(g["milestones"]) + ".")
    st.caption("Step-down tiers (ILLUSTRATIVE policy): +10 score points = 100 bps, +20 = 175 bps, +30 = 250 bps.")

    rec = json.loads(json.dumps(decision_receipt(s, g["after_verified"] if alloc > 0 else r, A, g if alloc > 0 else None),
                                default=str))
    if rec["unverified_assumptions"]:
        st.warning("Unverified (ILLUSTRATIVE) assumptions used: " + ", ".join(rec["unverified_assumptions"]))
    with st.expander("Decision receipt (audit trail)"):
        st.json(rec, expanded=False)
        st.download_button("Download receipt (JSON)", json.dumps(rec, indent=2), f"receipt_{rec['receipt_id']}.json")


# ------------------------------------------------------------------ page 3
def nigeria_page():
    gaps = load("csv", "outputs/tables/nga_access_gaps.csv")
    met = load("json", "outputs/metrics/nga_individual_metrics.json")
    if gaps is None or met is None:
        st.error("Run scripts/06_nigeria_individual_model.py first (needs the Nigeria Findex microdata).")
        return
    st.caption(f"Findex 2025 microdata, Nigeria, n = {met['n']} adults. Rates use survey weights; bars show 95% bootstrap intervals.")
    c1, c2 = st.columns(2)
    tgt = c1.selectbox("Outcome", ["has_account", "digital_payment"], format_func=OUTCOMES.get)
    dim = c2.selectbox("Break down by", sorted(gaps.dimension.unique()))
    d = gaps[(gaps.target == tgt) & (gaps.dimension == dim)].copy()
    d["up"], d["down"] = d.ci95_high - d.weighted_rate_pct, d.weighted_rate_pct - d.ci95_low
    d["group"] = d.group + " (n=" + d.n.astype(str) + ")"
    fig = px.bar(d, x="group", y="weighted_rate_pct", error_y="up", error_y_minus="down",
                 labels={"weighted_rate_pct": OUTCOMES[tgt] + " (% adults)", "group": ""})
    st.plotly_chart(fig)
    g = met[tgt]
    st.info(f"Women minus men: {g['gender_gap_pts_female_minus_male']} pts (95% CI {g['gender_gap_ci95'][0]} to "
            f"{g['gender_gap_ci95'][1]}). Rural minus urban: {g['residence_gap_pts_rural_minus_urban']} pts.")

    st.subheader("Outreach scorer (prioritisation only, never used in credit decisions)")
    a = st.columns(4)
    age = a[0].number_input("Age", 15, 90, 28)
    fem = a[1].selectbox("Gender", ["Female", "Male"])
    edu = a[2].selectbox("Education", [1, 2, 3], index=1, format_func={1: "Primary or less", 2: "Secondary", 3: "Tertiary"}.get)
    inc = a[3].selectbox("Income quintile", [1, 2, 3, 4, 5], index=1)
    b = st.columns(4)
    urb, wk = b[0].checkbox("Urban", True), b[1].checkbox("In workforce", True)
    ph, net = b[2].checkbox("Owns a mobile phone", True), b[3].checkbox("Uses the internet", False)
    X = pd.DataFrame([{"is_female": float(fem == "Female"), "age": float(age), "educ": float(edu), "inc_q": float(inc),
                       "in_workforce": float(wk), "urban": float(urb), "mobile_phone": float(ph), "internet_use": float(net)}])
    out = st.columns(2)
    for col, t in zip(out, ["has_account", "digital_payment"]):
        col.metric(f"P({OUTCOMES[t]})", f"{joblib.load(ROOT / 'models' / f'nga_{t}_lgbm.joblib').predict_proba(X)[0, 1]:.0%}")
    st.caption("A low probability marks profiles worth reaching first with accounts and digital payments.")

    with st.expander("Model quality and fairness checks"):
        rows = [{"Target": t, "Model": m, "ROC-AUC": f"{met[t][k]['roc_auc']:.2f}", "PR-AUC": f"{met[t][k]['pr_auc']:.2f}",
                 "Brier": f"{met[t][k]['brier']:.3f}"} for t in ["has_account", "digital_payment"]
                for m, k in [("LightGBM", "lightgbm"), ("Logistic", "logistic")]]
        st.table(pd.DataFrame(rows).set_index("Target"))
        fair = load("csv", "outputs/tables/nga_model_fairness.csv")
        if fair is not None:
            st.dataframe(fair[fair.target == tgt][["dimension", "group", "n", "actual_rate", "mean_predicted", "tpr", "fpr"]],
                         hide_index=True)
        st.caption("Out-of-fold, n = 1,000: wide intervals. Gender coding inferred (code 1 = female); confirm in the codebook.")


# ------------------------------------------------------------------ main
st.title("CircularCredit OS")
st.caption("Findex 2025 (country table + Nigeria microdata) · IMF FAS · deterministic SME underwriting on synthetic SMEs")
page = st.sidebar.radio("Page", ["Macro Explorer", "Nigeria Individuals", "Underwriting Lab"])
{"Macro Explorer": macro_page, "Nigeria Individuals": nigeria_page, "Underwriting Lab": lab_page}[page]()
with st.expander("Method and limits"):
    st.markdown(
        "- Country models use 98-141 economies: wide intervals, associations only, FAS years can lag Findex 2024.\n"
        "- No firm-level energy or default data: SME profiles are synthetic and the score is a rule-based index. Individual-level microdata covers Nigeria only (n = 1,000).\n"
        "- Flagged FAS outliers (e.g. Nigerian mobile-money counts) are shown, not hidden.\n"
        "- Green upgrade effects are editable scenario assumptions, not learned causal effects.")
