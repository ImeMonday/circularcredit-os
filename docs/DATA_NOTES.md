# Data notes and limitations

## Sources
- **Global Findex Database 2025** (Klapper, Singer, Starita, Norris; World Bank). The PDF report, not the microdata.
  Appendix B, Table B.1 gives adults (%) for 141 economies in 2024. 43 mostly high-income economies have blanks for
  digital payment, saved formally and borrowed formally (flag `limited_indicators`). Check the report's licence page.
- **IMF Financial Access Survey** (IMF.STA:FAS 9.0.0), wide CSV, 195 countries, 2004-2025, exported 27 Nov 2026.
  The loader takes the latest value in 2019-2025 per series (`src/config.py`). Check IMF terms of use.

## Known data issues (all surfaced in `dq_flags`, keep them visible in the app)
- Nigeria mobile money agent outlets jump from about 146k (2019) to about 22.9M (2022); the 2022 value used here is
  17,666 per 100,000 adults, which is not plausible. Treat as a definition change, not a trend.
- Nigeria registered mobile money accounts: 1,167 per 1,000 adults, so accounts rather than unique users.
- Nigeria SME loans: 0.04% of GDP against 11.2% for total bank loans. Probably partial reporting of the SME category.
  Say "reported SME lending" on slides, not "SME lending".
- Mobile money series cover only about 36-41% of economies; missing means not reported. LightGBM handles NaN
  natively; the linear baseline uses median imputation.
- FAS year and Findex year differ (FAS up to 5 years older). This is a cross-sectional association, not a causal model.

## Modelling caveats
- n is 98-141 economies, so confidence intervals are wide. Report them.
- Connectivity (mobile phone, internet use) dominates the drivers; this matches the report's theme but is not causal.
- Laggard thresholds (80% account, 60% digital payment, 20% formal borrowing) are choices in `src/config.py`.
- No individual-level fairness audit is possible without microdata. The SME engine takes no protected attributes.

## SME layer
All SME profiles are synthetic. Only the 70.7% generator-ownership share and the two outage-loss figures are
published references. Everything marked ILLUSTRATIVE in `docs/assumptions.json` needs a citation or a visible label.

## Nigeria microdata (script 06)
- File: Findex 2025 Nigeria, 1,000 adults, 199 variables. Weighted account (63%), digital payment (54%), internet (38%) and
  phone (84%) reproduce the report's Table B.1; formal saving and borrowing do not reproduce from derived variables, so they are not modelled.
- `female` coding is inferred (1 = female) because code 1 has lower account, internet, phone, workforce and digital-payment rates.
  Confirm in the codebook. Survey weights matter: unweighted sample rates differ from population rates.
- Barrier variables `fin11a`-`fin11f` are exported unlabelled (`nga_unbanked_barriers_raw.csv`); interpret them only with the codebook.
- n = 1,000, so the intervals are wide and small groups (e.g. tertiary education) have about 30 respondents.
- The outreach scorer prioritises who to reach; it is never an input to the credit decision.
