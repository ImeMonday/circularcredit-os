# Project proposal: CircularCredit OS

**Team PrimeQuest:** Imeobong Monday, Josephine, Nsikakabasi  |  **Competition:** 10Alytics Global Hackathon 2026  |  **Track:** Finance, UN SDG 12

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
A three-part workbench. **Macro Explorer:** 141 economies from Findex 2025 and the IMF Financial Access Survey; 81 sit below 80% account ownership.
**Nigeria Individuals:** survey-weighted gaps (women 52.2% vs. men 74.3% with an account) and an outreach scorer with a fairness table.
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
Real data: Nigerian women trail men by 22.1 points in account ownership, and 62.6% of adults without an account already own a phone,
so phone-based channels can reach them. Synthetic portfolio: 20 to 30 of 164 assessed SMEs are newly approved versus the same ask without the upgrade across a sensitivity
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
Imeobong Monday, Josephine, Nsikakabasi.
