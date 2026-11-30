"""Step 9: generate docs/data_dictionary.md, docs/proposal.md and docs/demo_video_script.md from the pipeline outputs.
Run after scripts 01-07.
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402

S = json.loads((C.TABLES / "impact_summary.json").read_text())
A, P, SENS = S["inclusion"], S["sme_portfolio_synthetic"], S["sensitivity"]
TEAM = "Imeobong Monday, Josephine, Nsikakabasi"

DESC = {
    "economy": "Economy name as printed in the Findex report", "fas_country": "Matching country name in the IMF FAS file",
    "has_account": "Adults (%) with a financial-institution or mobile money account, 2024 (Findex)",
    "digital_payment": "Adults (%) who made or received a digital payment (blank for 43 mostly high-income economies)",
    "saved_formally": "Adults (%) who saved formally, using an account at a bank or similar institution or a mobile money account, per the report (blank for limited-indicator economies)",
    "borrowed_formally": "Adults (%) who borrowed formally in the past year as defined in the Findex 2025 report, which includes credit card use (blank for limited-indicator economies)",
    "mobile_phone": "Adults (%) who own a mobile phone", "internet_use": "Adults (%) who used the internet in the past 3 months",
    "limited_indicators": "True when digital payment, saving and borrowing are not reported for the economy",
    "branches_per_100k": "Commercial bank branches per 100,000 adults (IMF FAS)", "atms_per_100k": "ATMs per 100,000 adults (IMF FAS)",
    "deposit_accts_per_1000": "Commercial bank deposit accounts per 1,000 adults (IMF FAS)", "loan_accts_per_1000": "Commercial bank loan accounts per 1,000 adults (IMF FAS)",
    "mm_accounts_per_1000": "Registered mobile money accounts per 1,000 adults (IMF FAS; accounts, not unique users)",
    "mm_agents_per_100k": "Registered mobile money agent outlets per 100,000 adults (IMF FAS; definitions vary)",
    "mm_value_pct_gdp": "Value of mobile money transactions, % of GDP (IMF FAS)", "total_loans_pct_gdp": "Outstanding commercial bank loans, % of GDP (IMF FAS)",
    "total_deposits_pct_gdp": "Outstanding commercial bank deposits, % of GDP (IMF FAS)",
    "sme_loans_pct_gdp": "Reported outstanding commercial bank loans to SMEs, % of GDP (IMF FAS; may be partial)",
    "sme_share_of_corp_loan_accts": "SME loan accounts as % of nonfinancial corporation loan accounts (IMF FAS)",
    "gender_ratio_borrowers": "Female / male borrowers per 1,000 adults at commercial banks (IMF FAS, households)",
    "dq_flags": "Data-quality flags (extreme values, implausible counts, probable partial reporting)", "n_fas_features": "Number of FAS indicators available for the economy",
    "typology": "K-means country typology (access, connectivity, infrastructure), tiers ordered by account ownership",
    "digital_first_index": "Proxy (0-100): mean percentile rank of digital payments, internet use, mobile money accounts. Not environmental performance",
    "target": "Outcome modelled (has_account or digital_payment)", "dimension": "Breakdown dimension", "group": "Group within the dimension",
    "n": "Respondents in the group", "weighted_rate_pct": "Survey-weighted rate (%)", "ci95_low": "Lower 95% bootstrap bound (%)", "ci95_high": "Upper 95% bootstrap bound (%)",
    "actual_rate": "Unweighted observed rate in the sample", "mean_predicted": "Mean out-of-fold predicted probability", "tpr": "True-positive rate at threshold 0.5",
    "fpr": "False-positive rate at threshold 0.5", "selection_rate": "Share predicted positive at 0.5", "tpr_gap_in_dimension": "Max minus min TPR across groups of the dimension",
    "flag_tpr_gap_gt_0.10": "True when the TPR gap exceeds 0.10 (expected where base rates differ)",
    "sme_id": "Synthetic SME identifier (SYN-xxxx)", "sector": "agro_processing, light_manufacturing or cold_chain_retail", "monthly_revenue": "Monthly revenue, USD (synthetic)",
    "material_spend": "Monthly inputs incl. wasted share, USD", "fuel_spend": "Monthly diesel/petrol spend, USD", "grid_energy_spend": "Monthly grid electricity spend, USD",
    "other_opex": "Monthly labour, rent and other costs, USD", "waste_value": "Monthly value of inputs lost to scrap or spoilage (part of material_spend), USD",
    "circular_input_share": "Share (0-1) of inputs recycled or reused", "existing_debt_service": "Existing monthly debt service, USD", "ledger_months": "Months of ledger history",
    "digital_payment_share": "Share (0-1) of sales received digitally", "country": "Country label", "synthetic": "Always True: profile is synthetic",
}
RULES = [(r"_year$", "Year of the FAS value used (latest in 2019-2025)"), (r"^p_laggard_", "Out-of-fold probability the economy is a laggard on this outcome"),
         (r"^expected_", "Out-of-fold predicted level (%) from supply and connectivity, clipped to 0-100"), (r"^gap_", "Actual minus expected level (percentage points)")]
RAW_MICRO = [("wgt", "Survey weight (always used for population rates)"), ("account", "Has an account (0/1); weighted 63% reproduces the report"),
             ("anydigpayment", "Made or received a digital payment (0/1); weighted 54% reproduces the report"),
             ("female", "Gender code; 1 = female, 2 = male (inferred, confirm in codebook)"), ("age", "Age in years"), ("educ", "1 primary or less, 2 secondary, 3 tertiary"),
             ("inc_q", "Within-economy income quintile, 1 poorest to 5 richest"), ("emp_in", "1 in workforce, 2 outside workforce"), ("urbanicity", "1 rural, 2 urban"),
             ("con1", "Owns a mobile phone (1 = yes); weighted 84% reproduces the report"), ("internet_use", "Used the internet (0/1); weighted 38% reproduces the report"),
             ("fin11a-fin11f", "Reasons for not having an account; labels need the Findex codebook, exported unlabelled")]


def describe(col):
    if col in DESC:
        return DESC[col]
    for pat, d in RULES:
        if re.search(pat, col):
            return d + (f" ({col})" if pat.endswith("_year$") else "")
    return "(see the script that creates this table)"


def table_md(path, title, note=""):
    if not path.exists():
        return f"### {title}\n\n`{path.relative_to(C.ROOT)}` not found; run the pipeline first.\n\n"
    df = pd.read_csv(path)
    rows = []
    for c in df.columns:
        ex = df[c].dropna().astype(str).head(1).tolist()
        rows.append(f"| `{c}` | {describe(c)} | {df[c].dtype} | {100 * df[c].isna().mean():.0f}% | {str(ex[0])[:28] if ex else ''} |")
    return (f"### {title}\n\n`{path.relative_to(C.ROOT)}`, {len(df)} rows. {note}\n\n| Column | Meaning | Type | Missing | Example |\n|---|---|---|---|---|\n"
            + "\n".join(rows) + "\n\n")


def data_dictionary():
    specs = "\n".join(f"| `{k}` | {v[0]} | {v[1]} | {v[2] or 'any'} | {v[3] or 'any'} |" for k, v in C.FAS_SPECS.items())
    targets = ", ".join(f"{k} below {v:g}%" for k, v in C.TARGETS.items())
    md = f"""# Data dictionary

## Sources
| Source | What we use | Licence / terms |
|---|---|---|
| Global Findex Database 2025 report (Klapper, Singer, Starita, Norris; World Bank), Appendix B Table B.1 | 6 economy-level indicators for 141 economies (adults %, 2024) | CC BY 3.0 IGO, doi:10.1596/978-1-4648-2204-9 |
| Global Findex 2025 Nigeria microdata | 1,000 adults, variables listed below | World Bank Microdata Library terms; raw file not redistributed |
| IMF Financial Access Survey (IMF.STA:FAS 9.0.0) | Supply-side indicators for 195 countries, 2004-2025 | IMF terms of use; raw file not redistributed |
| AfDB (via press, June 2026) | 70.7% of Nigerian firms own or share generators; outage losses about 3% of sales | Published reference figures |

## Raw Nigeria microdata variables used
| Variable | Meaning and coding |
|---|---|
""" + "\n".join(f"| `{a}` | {b} |" for a, b in RAW_MICRO) + f"""

## How the FAS series are selected (`src/config.py`)
The most recent non-missing value in {C.FAS_MIN_YEAR}-{C.FAS_MAX_YEAR} is taken per country. Filters on the FAS columns INDICATOR, TYPE_OF_TRANSFORMATION, SECTOR, COUNTERPARTY_SECTOR (SEX = Total):

| Feature | INDICATOR | TYPE_OF_TRANSFORMATION | SECTOR | COUNTERPARTY_SECTOR |
|---|---|---|---|---|
{specs}

`gender_ratio_borrowers` = female / male borrowers per 1,000 adults (commercial banks, households).

## Derived labels
- Laggard flags (classification targets): {targets} (editable in `src/config.py`).
- Expected level and gap: out-of-fold regression predictions (clipped to 0-100) and actual minus expected.

## Processed tables

""" + table_md(C.PROCESSED / "findex2025_economy.csv", "Findex economy table", "Parsed from Table B.1 by script 01.") \
        + table_md(C.PROCESSED / "macro_table.csv", "Macro table", "Findex joined to FAS by script 02 (name-matched; Taiwan has no FAS data).") \
        + table_md(C.TABLES / "macro_country_table.csv", "Macro country table (app input)", "Adds model outputs and typologies (scripts 03-04).") \
        + table_md(C.TABLES / "nga_access_gaps.csv", "Nigeria weighted gap table", "Survey-weighted rates with bootstrap intervals (script 06).") \
        + table_md(C.TABLES / "nga_model_fairness.csv", "Nigeria model fairness table", "Out-of-fold calibration and error rates by group (script 06).") \
        + table_md(C.PROCESSED / "synthetic_smes.csv", "Synthetic SME profiles", "ALL SYNTHETIC (script 05); only the generator-ownership share is a published figure.")
    (C.DOCS / "data_dictionary.md").write_text(md, encoding="utf-8")
    unknown = [c for p in [C.PROCESSED / "macro_table.csv", C.TABLES / "macro_country_table.csv"] if p.exists()
               for c in pd.read_csv(p, nrows=1).columns if describe(c).startswith("(see")]
    print("data_dictionary.md written; undocumented columns:", unknown or "none")


def proposal():
    lo, hi = min(x["newly_approved"] for x in SENS), max(x["newly_approved"] for x in SENS)
    ok = P["n_smes"] - P["n_referred_short_ledger"]
    md = f"""# Project proposal: CircularCredit OS

**Team PrimeQuest:** {TEAM}  |  **Competition:** 10Alytics Global Hackathon 2026  |  **Track:** Finance, UN SDG 12

## 1. Problem statement
How can financial technology providers expand access to financial services and support business growth while encouraging responsible consumption,
resource-efficient production and environmentally sustainable investment? In Nigeria, climate-finance capital for MSMEs is now available
(the Development Bank of Nigeria launched a US$275M programme in November 2026), yet thin-file producers are hard to underwrite: manual energy
and ESG audits are slow and costly, and 70.7% of firms run on their own generators (AfDB). Conventional credit scoring sees neither a firm's energy
dependence nor its material waste, although both affect repayment capacity and environmental impact.

## 2. Objectives
1. Show where financial access lags and what drives it, across economies and inside Nigeria, with validated models and honest uncertainty.
2. Turn those insights into a product that lets a lender underwrite a thin-file SME on cash flow plus resource efficiency, and price a financed green upgrade.
3. Make every decision auditable, so a risk or compliance team can inspect and challenge it.

## 3. Proposed solution
A three-part workbench. **Macro Explorer:** {A['n_economies']} economies from Findex 2025 and the IMF Financial Access Survey; {A['n_below_80_account']} sit below 80% account ownership.
**Nigeria Individuals:** survey-weighted gaps (women {A['women']}% vs. men {A['men']}% with an account) and an outreach scorer with a fairness table.
**Underwriting Lab:** DSCR and policy rules, a transparent 0-100 resource-efficiency score, a financed-upgrade what-if that can unlock a tiered rate step-down after
verification, and a Decision Receipt for every case.

## 4. Users and value
Fintech lenders and development-finance partners gain faster, auditable underwriting of green MSME credit. SMEs gain access to working capital and cheaper
credit if they cut fuel and waste. Policy teams gain a map of where access lags and who is excluded.

## 5. Data and method
Real data: Findex 2025 (report table and Nigeria microdata, n = 1,000) and IMF FAS. Country models (LightGBM with logistic and ridge baselines) use repeated
cross-validation, bootstrap intervals and SHAP. The SME engine is deterministic, uses synthetic profiles because no firm-level energy or default data was available,
and labels every assumption as published, policy or illustrative. Details: `README.md`, `docs/DATA_NOTES.md`, `docs/data_dictionary.md`.

## 6. Innovation
- Resource efficiency enters underwriting as measurable unit economics (energy cost share, fuel dependence, waste ratio, circular inputs), not an ESG badge.
- A verification-gated rate step-down links price to confirmed physical improvement.
- A Decision Receipt and an assumptions register make the logic inspectable; we state plainly what is not a trained model.

## 7. Expected impact (see `docs/impact_assessment.md`)
Real data: Nigerian women trail men by {abs(A['gender_gap_pts'])} points in account ownership, and {A.get('unbanked_with_phone', 'n/a')}% of adults without an account already own a phone,
so phone-based channels can reach them. Synthetic portfolio: {lo} to {hi} of {ok} assessed SMEs are newly approved versus the same ask without the upgrade across a sensitivity
grid. These are simulated results with illustrative assumptions, not field outcomes.

## 8. Risks and mitigations
| Risk | Mitigation |
|---|---|
| Illustrative assumptions drive results | Registry with status, sensitivity grid, receipts list unverified assumptions |
| No real repayment data | No trained default model is claimed; rules plus DSCR; roadmap to validate on partner data |
| Small samples, association not causation | Intervals reported; wording limited to associations |
| Fairness | No protected attributes in credit logic; outreach model never used for decisions; fairness table published |
| Data-quality issues in FAS | Flagged in the app and documented |

## 9. Roadmap
Lender pilot with real ledgers and tariffs; calibrate the score on firm-level surveys; validate repayment on historical SME loans; multi-country microdata; a lender API.

## 10. Team
{TEAM}.
"""
    (C.DOCS / "proposal.md").write_text(md, encoding="utf-8")


def video_script():
    md = f"""# Demo video script (target 2 minutes 30 seconds, 10 MB or less)

Record the screen with the app running (`streamlit run app/streamlit_app.py`) plus your voice. Export MP4, MOV or MKV.

| Time | On screen | Say |
|---|---|---|
| 0:00 | Slide 1 or app title | "We are PrimeQuest. CircularCredit OS helps lenders finance green upgrades for small producers, with decisions anyone can audit." |
| 0:15 | Macro Explorer, Nigeria selected | "Across {A['n_economies']} economies, Nigeria's account ownership matches what its infrastructure predicts. Formal borrowing does not: {A['nigeria_borrowed']:.0f} percent against {A['nigeria_borrowed_expected']:.0f} expected." |
| 0:35 | Scroll to drivers and the data-quality warning | "Mobile and internet use drive access. We show data problems, such as implausible mobile-money counts, instead of hiding them." |
| 0:50 | Nigeria Individuals, gender then income breakdown | "Inside Nigeria, women are {abs(A['gender_gap_pts']):.0f} points behind men. Most unbanked adults own a phone but few use the internet, so we design for USSD and agents." |
| 1:10 | Outreach scorer | "This scorer prioritises who to reach. It is never used in a credit decision." |
| 1:25 | Underwriting Lab, SYN-0030 | "This synthetic SME is declined. It spends heavily on fuel and loses inputs to waste." |
| 1:45 | Slider at full funding, comparison table | "With a financed solar and cold-storage upgrade, the engine approves part of the ask and offers a rate step-down that locks only after verification." |
| 2:05 | Decision Receipt expander | "Every case produces a receipt: rules, metrics, assumptions and their status, and no protected attributes." |
| 2:20 | Slide 11 or the limits footer | "SMEs are synthetic and assumptions are labelled. Our next step is a lender pilot. Thank you." |

## Keep it under 10 MB
Size in megabits is about 76 divided by the video length in seconds, which gives the total bitrate. For 150 seconds that is 0.5 Mbit/s, so:
```
ffmpeg -i demo.mp4 -vf "scale=1280:-2" -r 15 -c:v libx264 -b:v 380k -c:a aac -b:a 64k demo_small.mp4
```
Check the file size afterwards; if it is above 10 MB, lower `-b:v` or shorten the video.
"""
    (C.DOCS / "demo_video_script.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    C.ensure_dirs()
    data_dictionary()
    proposal()
    video_script()
    print("proposal.md and demo_video_script.md written")
