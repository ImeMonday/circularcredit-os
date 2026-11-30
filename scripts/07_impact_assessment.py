"""Step 7: impact assessment. Every number is computed here from pipeline outputs and written to
outputs/tables/impact_summary.json and docs/impact_assessment.md.

Part A (real data): inclusion gaps in Nigeria and the macro picture.
Part B (SYNTHETIC SMEs, ILLUSTRATIVE assumptions): what the engine does to a simulated portfolio, with a sensitivity grid.
"""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402
from src.sme_engine import DEFAULT_ASSUMPTIONS, UPGRADES, generate_synthetic_smes, green_scenario  # noqa: E402

N_PER_SECTOR = 60
APPROVED = ("APPROVE", "APPROVE_REDUCED")


def part_a():
    macro = pd.read_csv(C.TABLES / "macro_country_table.csv")
    gaps = pd.read_csv(C.TABLES / "nga_access_gaps.csv")
    met = json.loads((C.METRICS / "nga_individual_metrics.json").read_text())
    snap = json.loads((C.TABLES / "nigeria_snapshot.json").read_text())

    def rate(dim, group, t="has_account"):
        r = gaps[(gaps.target == t) & (gaps.dimension == dim) & (gaps.group == group)].iloc[0]
        return round(float(r.weighted_rate_pct), 1)

    a = {
        "n_economies": int(len(macro)), "n_below_80_account": int((macro.has_account < 80).sum()),
        "nigeria_account": snap["indicators"]["has_account"]["value"],
        "nigeria_account_expected": snap["has_account_expected_from_supply_and_connectivity"],
        "nigeria_borrowed": snap["indicators"]["borrowed_formally"]["value"],
        "nigeria_borrowed_expected": snap["borrowed_formally_expected_from_supply_and_connectivity"],
        "women": rate("gender", "Female"), "men": rate("gender", "Male"),
        "women_dp": rate("gender", "Female", "digital_payment"), "men_dp": rate("gender", "Male", "digital_payment"),
        "gender_gap_pts": met["has_account"]["gender_gap_pts_female_minus_male"], "gender_gap_ci": met["has_account"]["gender_gap_ci95"],
        "rural": rate("residence", "Rural"), "urban": rate("residence", "Urban"),
        "poorest": rate("income_quintile", "Poorest 20%"), "richest": rate("income_quintile", "Richest 20%"),
        "age_15_24": rate("age_band", "15-24"), "age_25_34": rate("age_band", "25-34"),
        "auc_account": round(met["has_account"]["lightgbm"]["roc_auc"], 2), "auc_digital": round(met["digital_payment"]["lightgbm"]["roc_auc"], 2),
    }
    cm = json.loads((C.METRICS / "has_account_metrics.json").read_text())
    a["country_auc_account"] = round(cm["classification"]["lightgbm"]["roc_auc"], 2)
    # reach: how many unbanked adults already hold a phone / use the internet (weighted, from the microdata if present)
    raw = next((f for f in sorted(C.RAW_FINDEX.glob("*.csv")) if {"wgt", "account", "con1"} <= set(pd.read_csv(f, nrows=1).columns)), None)
    if raw is not None:
        d = pd.read_csv(raw, low_memory=False)
        u = d[d.account == 0]
        a["unbanked_share"] = round(100 * float(np.average(d.account == 0, weights=d.wgt)), 1)
        a["unbanked_with_phone"] = round(100 * float(np.average(u.con1 == 1, weights=u.wgt)), 1)
        a["unbanked_using_internet"] = round(100 * float(np.average(u.internet_use == 1, weights=u.wgt)), 1)
    return a


def simulate(assump=None, upgrades=None):
    assump = assump or DEFAULT_ASSUMPTIONS
    upgrades = upgrades or UPGRADES
    rows = []
    for s in generate_synthetic_smes(N_PER_SECTOR, seed=C.SEED):
        req = round(s.monthly_revenue * 2.0, -2)
        up = "solar_cold_storage" if s.fuel_spend / s.monthly_revenue > 0.08 else "waste_recovery"
        g = green_scenario(s, req, up, upgrades[up]["capex_usd"], assump, upgrades)
        b, ctrl, aft = g["baseline"], g["same_total_no_upgrade"], g["after_verified"]
        rows.append({"id": s.sme_id, "sector": s.sector, "upgrade": up, "base": b["decision"], "ctrl": ctrl["decision"],
                     "after": aft["decision"], "ctrl_appr": ctrl["approved_usd"], "after_appr": aft["approved_usd"],
                     "score_gain": g["score_gain"], "bps": g["stepdown_bps"], "payback": g["payback_months"],
                     "litres": g["diesel_litres_avoided_per_year"], "co2": g["co2e_avoided_tonnes_per_year"],
                     "waste": g["waste_value_avoided_per_month_usd"], "referred": b["decision"] == "REFER"})
    return pd.DataFrame(rows)


def summarise(r):
    ok = r[~r.referred]
    newly = ok[(~ok.ctrl.isin(APPROVED)) & ok.after.isin(APPROVED)]
    return {"n_smes": int(len(r)), "n_referred_short_ledger": int(r.referred.sum()),
            "approved_baseline_wc_only": int(ok.base.isin(APPROVED).sum()),
            "approved_same_total_no_upgrade": int(ok.ctrl.isin(APPROVED).sum()),
            "approved_after_verified_upgrade": int(ok.after.isin(APPROVED).sum()),
            "newly_approved_vs_control": int(len(newly)),
            "capital_unlocked_vs_control_usd": round(float((ok.after_appr - ok.ctrl_appr).sum()), 0),
            "avg_stepdown_bps_among_approved": round(float(ok[ok.after.isin(APPROVED)].bps.mean()), 0),
            "median_payback_months": round(float(ok.payback.median()), 1),
            "diesel_litres_avoided_per_year": round(float(ok.litres.sum()), 0),
            "co2e_tonnes_avoided_per_year": round(float(ok.co2.sum()), 1),
            "waste_value_avoided_per_month_usd": round(float(ok.waste.sum()), 0)}


def sensitivity():
    out = []
    for rate in (0.15, 0.22, 0.30):
        for mult in (0.6, 1.0, 1.4):
            a = copy.deepcopy(DEFAULT_ASSUMPTIONS)
            a["base_rate_annual"]["value"] = rate
            up = copy.deepcopy(UPGRADES)
            for k in up:
                up[k]["fuel_savings_pct"] = min(0.9, up[k]["fuel_savings_pct"] * mult)
            s = summarise(simulate(a, up))
            out.append({"base_rate": rate, "fuel_saving_multiplier": mult, "newly_approved": s["newly_approved_vs_control"],
                        "capital_unlocked_usd": s["capital_unlocked_vs_control_usd"]})
    return out


def main():
    C.ensure_dirs()
    a, port, sens = part_a(), summarise(simulate()), sensitivity()
    summary = {"inclusion": a, "sme_portfolio_synthetic": port, "sensitivity": sens,
               "unverified_assumptions": sorted(k for k, x in DEFAULT_ASSUMPTIONS.items() if x["status"] == "ILLUSTRATIVE")}
    (C.TABLES / "impact_summary.json").write_text(json.dumps(summary, indent=2))
    sens_tbl = "\n".join(f"| {s['base_rate']:.0%} | x{s['fuel_saving_multiplier']} | {s['newly_approved']} | ${s['capital_unlocked_usd']:,.0f} |" for s in sens)
    lo, hi = min(s["newly_approved"] for s in sens), max(s["newly_approved"] for s in sens)
    reach = (f"Among Nigerian adults without an account ({a.get('unbanked_share', 'n/a')}% of adults), "
             f"{a.get('unbanked_with_phone', 'n/a')}% already own a mobile phone and {a.get('unbanked_using_internet', 'n/a')}% use the internet.")
    md = f"""# Impact assessment

Every figure is generated by `scripts/07_impact_assessment.py` (summary: `outputs/tables/impact_summary.json`).
Part A uses real survey and administrative data. Part B uses **synthetic SMEs and illustrative assumptions** and shows what the
engine does, not what a real lender will observe.

## A. Financial inclusion: what the real data shows

| Indicator | Value |
|---|---|
| Economies analysed / below 80% account ownership | {a['n_economies']} / {a['n_below_80_account']} |
| Nigeria account ownership vs. expected from supply and connectivity | {a['nigeria_account']:.0f}% vs. {a['nigeria_account_expected']:.0f}% |
| Nigeria formal borrowing vs. expected | {a['nigeria_borrowed']:.0f}% vs. {a['nigeria_borrowed_expected']:.0f}% |
| Account ownership, women vs. men | {a['women']}% vs. {a['men']}% (gap {a['gender_gap_pts']} pts, 95% CI {a['gender_gap_ci'][0]} to {a['gender_gap_ci'][1]}) |
| Digital payments, women vs. men | {a['women_dp']}% vs. {a['men_dp']}% |
| Account ownership, rural vs. urban | {a['rural']}% vs. {a['urban']}% |
| Account ownership, poorest vs. richest income fifth | {a['poorest']}% vs. {a['richest']}% |
| Account ownership, ages 15-24 vs. 25-34 | {a['age_15_24']}% vs. {a['age_25_34']}% |

**Reach.** {reach} Most already hold a phone (reachable by USSD, SMS or agent-assisted channels), but only about one in ten uses the internet, so an app-only channel would miss most of them.

**Models.** Out-of-fold ROC-AUC: country laggard classifier {a['country_auc_account']:.2f}; Nigeria individual models {a['auc_account']:.2f} (account) and {a['auc_digital']:.2f} (digital payment).
These are associations on small samples; intervals are in `outputs/metrics/`.

## B. Green working-capital engine on a synthetic portfolio

{port['n_smes']} synthetic SMEs ({port['n_referred_short_ledger']} referred for short ledger history and excluded below). Each asks for two months of revenue plus a financed
upgrade at full funding (solar and cold storage for fuel-heavy firms, otherwise waste recovery). The control is the same total ask with no upgrade.

| Measure | Result |
|---|---|
| Approved: working-capital ask only / same total ask, no upgrade / after verified upgrade | {port['approved_baseline_wc_only']} / {port['approved_same_total_no_upgrade']} / {port['approved_after_verified_upgrade']} |
| Newly approved versus the control | {port['newly_approved_vs_control']} |
| Capital unlocked versus the control | ${port['capital_unlocked_vs_control_usd']:,.0f} |
| Average rate step-down among approved | {port['avg_stepdown_bps_among_approved']:.0f} bps |
| Median payback of the upgrade | {port['median_payback_months']} months |
| Diesel avoided per year | {port['diesel_litres_avoided_per_year']:,.0f} litres |
| CO2e avoided per year (illustrative emission factor) | {port['co2e_tonnes_avoided_per_year']} tonnes |
| Waste value avoided per month | ${port['waste_value_avoided_per_month_usd']:,.0f} |

### Sensitivity (so no single assumption carries the story)
Lending rate and the fuel saving from the upgrade are varied. Newly approved SMEs range from **{lo} to {hi}** of {port['n_smes'] - port['n_referred_short_ledger']} assessed.

| Base rate | Fuel saving | Newly approved | Capital unlocked |
|---|---|---|---|
{sens_tbl}

## What we do not claim
- No measured default, savings or emissions outcome: SME profiles are synthetic and the upgrade effects are editable scenario assumptions.
- Illustrative assumptions still to be replaced with cited values: {', '.join(summary['unverified_assumptions'])}.
- Country and individual models show association, not causation, and rest on small samples.
"""
    (C.DOCS / "impact_assessment.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
