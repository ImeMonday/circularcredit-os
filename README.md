# CircularCredit OS

**Green working-capital underwriting for thin-file SMEs, grounded in cross-country financial-inclusion analytics.**

| | |
|---|---|
| **Competition** | 10Alytics Global Hackathon 2026 |
| **Track** | Finance (UN SDG 12: Responsible Consumption and Production) |
| **Team** | PrimeQuest: Imeobong Monday, Josephine, Nsikakabasi |
| **Live demo** | https://circularcredit-os.streamlit.app/ |
| **Repository** | https://github.com/ImeMonday/circularcredit-os |
| **Submission deadline** | 30 November 2026, 10:59 PM GMT |

---

## 1. Overview

**The gap.** Lenders and development banks have capital earmarked for green MSME growth, yet small producers stay locked out because manual energy and ESG audits are slow and expensive. In Nigeria, the Development Bank of Nigeria launched a US$275M climate-finance programme for MSMEs in November 2026, and the AfDB reports that 70.7% of Nigerian firms own or share a generator. A small producer that spends heavily on diesel is both a higher credit risk and an environmental cost, but conventional underwriting sees neither.

**Our approach.** CircularCredit OS connects three layers in one workbench:

1. **Macro Explorer.** Which economies lag on financial access, what drives it, and which over- or under-perform their infrastructure (141 economies, Findex 2025 and IMF FAS).
2. **Nigeria Individuals.** Who is left out inside Nigeria, with survey-weighted gaps, a cross-validated model, and a fairness table (Findex 2025 microdata, n = 1,000).
3. **Underwriting Lab.** A deterministic underwriting and green-upgrade simulator for SMEs: DSCR-based eligibility, a transparent resource-efficiency score, a financed-upgrade what-if, and an auditable **Decision Receipt** for every case.

## 2. Key findings

All figures below are produced by the code in this repository (source file in the last column). Re-running the pipeline regenerates them.

| Finding | Value | Source |
|---|---|---|
| Nigeria account ownership vs. what supply and connectivity predict | 63% vs. 62% (on par) | `outputs/tables/nigeria_snapshot.json` |
| Nigeria formal borrowing vs. expected | 9% vs. 14% (below expected) | `outputs/tables/nigeria_snapshot.json` |
| Account ownership, women vs. men | 52% vs. 74% (gap of 22 pts, 95% CI 13 to 31) | `outputs/tables/nga_access_gaps.csv` |
| Account ownership, rural vs. urban | 56% vs. 72% | `outputs/tables/nga_access_gaps.csv` |
| Account ownership, poorest vs. richest income fifth | 36% vs. 78% | `outputs/tables/nga_access_gaps.csv` |
| Main driver of low access across economies | Connectivity (mobile phone, internet use) | `outputs/tables/shap_has_account.csv` |
| Country laggard classifiers (out-of-fold ROC-AUC) | about 0.8, with 95% intervals in the metrics files | `outputs/metrics/*_metrics.json` |
| Nigeria individual models (out-of-fold ROC-AUC) | 0.90 (account), 0.85 (digital payment) | `outputs/metrics/nga_individual_metrics.json` |

**Illustrative synthetic case.** A fuel-heavy agro-processor (SYN-0030) is declined on a US$11,100 working-capital request. Adding a financed US$12,000 solar and cold-storage tranche (total ask US$23,100) is declined without the upgrade. With the upgrade, once its verification milestones pass, the engine approves US$13,952 (a partial approval) and unlocks a 100 bps rate step-down. This is a scenario on synthetic data with editable assumptions, not a measured effect.

## 3. How it works

```mermaid
flowchart LR
  A["Findex 2025 report, Table B.1"] --> D["Economy table"]
  B["IMF Financial Access Survey"] --> D
  D --> E["Country models and SHAP"]
  C["Findex 2025 Nigeria microdata"] --> F["Individual models and fairness"]
  S["Synthetic SMEs and rule engine"] --> G["Streamlit workbench"]
  E --> G
  F --> G
```

## 4. Quick start

Requirements: Python 3.10 to 3.12.

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Place the input files (not redistributed; see section 6):

| File | Folder |
|---|---|
| Global Findex 2025 report PDF | `data/raw/findex/` |
| Findex 2025 Nigeria microdata (CSV or zip) | `data/raw/findex/` |
| IMF FAS export (CSV) | `data/raw/fas/` |

```bash
python run_all.py                      # runs every step (including docs and deck), prints PASS / FAIL / SKIP
streamlit run app/streamlit_app.py     # opens the workbench
```

## 5. Repository structure

```
app/streamlit_app.py            Macro Explorer, Nigeria Individuals, Underwriting Lab
scripts/01_parse_findex_report.py   Parse Table B.1 from the Findex report PDF
scripts/02_build_macro_table.py     Merge Findex with IMF FAS, flag data-quality issues
scripts/03_train_country_models.py  Country models: CV, bootstrap intervals, SHAP
scripts/04_cluster_and_gaps.py      Typologies, expected-vs-actual gaps, Nigeria snapshot
scripts/05_generate_synthetic_smes.py  Synthetic SMEs and the assumptions register
scripts/06_nigeria_individual_model.py Nigeria individual models, weighted gaps, fairness
scripts/07_impact_assessment.py     Impact figures and docs/impact_assessment.md
scripts/08_build_deck.py            12-slide pitch deck (PDF)
scripts/09_build_docs.py            Proposal, data dictionary, demo video script
src/sme_engine.py               Deterministic underwriting, scoring, scenarios, receipts
src/config.py, src/names.py     Settings and country-name matching
tests/                          Unit tests for the SME engine
docs/                           Data notes and assumptions register
run_all.py                      One-command pipeline runner
```

## 6. Data sources

| Source | Use | Licence and citation |
|---|---|---|
| Global Findex Database 2025 report, Appendix B Table B.1 | Economy-level access outcomes (141 economies, 2024) | CC BY 3.0 IGO. Klapper, Singer, Starita and Norris (2025), World Bank, doi:10.1596/978-1-4648-2204-9 |
| Global Findex 2025 Nigeria microdata | Individual-level models, weighted gaps (n = 1,000) | World Bank Microdata Library; check the terms before redistributing. Raw files are not committed |
| IMF Financial Access Survey (IMF.STA:FAS 9.0.0) | Supply-side indicators (195 countries, 2004 to 2025) | IMF terms of use apply. Raw file is not committed |
| Published reference figures | Generator ownership share and outage-loss ranges | AfDB, as reported in the press (see section 11) |

## 7. Methodology

**Country models (script 03).** For each outcome (account ownership, digital payments, formal borrowing), a LightGBM classifier predicts whether an economy is a laggard (below 80%, 60% and 20% of adults respectively; editable in `src/config.py`), and a regressor predicts the level. Features are IMF FAS supply indicators plus mobile phone and internet use. No outcome is a feature. Evaluation uses repeated stratified 5-fold cross-validation with out-of-fold predictions, bootstrap 95% intervals, ROC-AUC, PR-AUC, F1, Brier score and calibration. A regularised logistic or ridge baseline is reported alongside. SHAP gives global and per-economy drivers.

**Nigeria individual models (script 06).** Logistic and LightGBM models predict account ownership and digital-payment use from gender, age, education, income quintile, workforce status, residence, phone ownership and internet use. Population rates use the survey weights. The weighted account (63%), digital payment (54%), internet (38%) and phone (84%) estimates reproduce the report's published Nigeria figures. A fairness table reports calibration, true-positive rate and false-positive rate by group.

**SME engine (`src/sme_engine.py`).** Nothing here is a trained model.
- *Repayment capacity:* operating income, annuity payments and DSCR with policy rules (minimum ledger history, minimum DSCR, revenue-multiple cap, thin-file haircut).
- *Resource-efficiency score (0 to 100):* a weighted index of energy cost share, fuel dependence, waste ratio and circular-input share, with every component shown.
- *Green upgrade scenario:* a financed upgrade changes fuel use, waste and circular inputs; a verified score gain unlocks a tiered rate step-down. Effects scale linearly with funding and are editable assumptions.
- *Decision Receipt:* rules triggered, key metrics, assumptions used with their status, verification milestones before any rebate locks, and a note that no protected attributes are inputs.

## 8. Responsible use and limitations

- **No firm-level energy or default data was available.** SME profiles are synthetic and labelled so throughout. The resource score is a rule-based index and the green effects are scenario assumptions, not learned causal effects.
- **Assumption status.** Each parameter is PUBLISHED, POLICY or ILLUSTRATIVE (`docs/assumptions.json`). Illustrative values must be replaced with cited figures before any real use; the app lists those in use.
- **Country models are associations, not causal.** They cover 98 to 141 economies, so intervals are wide. FAS years can lag Findex 2024. Formal-borrowing models explain little (low R-squared); we report this as it is.
- **Data-quality flags are shown, not hidden.** For example, Nigeria's FAS mobile-money agent and account counts are implausible and its reported SME lending (0.04% of GDP) probably reflects partial reporting.
- **Individual model.** n = 1,000, so small groups have wide intervals. Gender coding in the microdata (code 1 = female) was inferred from consistent patterns and should be confirmed in the codebook. The model prioritises outreach and is never an input to a credit decision.
- **Fairness.** Recall differs by income, education and age because base rates differ. The credit engine takes no personal attributes.

## 9. Hackathon deliverables

| Requirement | Where |
|---|---|
| Project proposal | `docs/proposal.md` |
| Datasets, dictionary and sources | `docs/DATA_NOTES.md`, `docs/data_dictionary.md`, `data/processed/` |
| Reproducible scripts | `scripts/`, `run_all.py` |
| Trained models and validation metrics | `models/`, `outputs/metrics/` |
| Working prototype and dashboard | `app/streamlit_app.py` |
| Public repository with README | this repository |
| Impact assessment | `docs/impact_assessment.md` |
| Executive pitch deck (12 slides, PDF) | `docs/PrimeQuest_CircularCredit_OS_pitch.pdf` (built by `scripts/08_build_deck.py`) |
| Demo video (10 MB or less) | submitted via the portal; script in `docs/demo_video_script.md` |

## 10. Testing

```bash
python -m pytest -q tests
```

The tests cover annuity round-trips, DSCR policy compliance, declines and referrals, scenario effects, receipt determinism, and seeded synthetic data. `run_all.py` also checks that each step produces its expected outputs.

## 11. Sources

- Klapper, L., Singer, D., Starita, L., and Norris, A. (2025). *The Global Findex Database 2025: Connectivity and Financial Inclusion in the Digital Economy.* World Bank. doi:10.1596/978-1-4648-2204-9.
- International Monetary Fund. Financial Access Survey (FAS).
- Nairametrics (14 November 2026). DBN launches US$275 million climate finance programme for Nigerian MSMEs.
- ThisDay (2 June 2026). AfDB: 70.7% of Nigerian firms depend on generators to run businesses.

## 12. Roadmap

1. Replace illustrative assumptions with lender-supplied cost, tariff and tenor data.
2. Calibrate the resource score on firm-level surveys (for example World Bank Enterprise Surveys, once access is approved).
3. Validate the repayment engine on a partner lender's historical SME loan outcomes.
4. Extend the individual model to multiple countries using the global Findex microdata.
5. Expose underwriting and receipts as an API for fintech lenders.

## 13. Team and licence

**PrimeQuest:** Imeobong Monday, Josephine, Nsikakabasi.

Code is released under the MIT licence (see `LICENSE`). Data remain under their original licences and terms.
