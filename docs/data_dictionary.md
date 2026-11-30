# Data dictionary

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
| `wgt` | Survey weight (always used for population rates) |
| `account` | Has an account (0/1); weighted 63% reproduces the report |
| `anydigpayment` | Made or received a digital payment (0/1); weighted 54% reproduces the report |
| `female` | Gender code; 1 = female, 2 = male (inferred, confirm in codebook) |
| `age` | Age in years |
| `educ` | 1 primary or less, 2 secondary, 3 tertiary |
| `inc_q` | Within-economy income quintile, 1 poorest to 5 richest |
| `emp_in` | 1 in workforce, 2 outside workforce |
| `urbanicity` | 1 rural, 2 urban |
| `con1` | Owns a mobile phone (1 = yes); weighted 84% reproduces the report |
| `internet_use` | Used the internet (0/1); weighted 38% reproduces the report |
| `fin11a-fin11f` | Reasons for not having an account; labels need the Findex codebook, exported unlabelled |

## How the FAS series are selected (`src/config.py`)
The most recent non-missing value in 2019-2025 is taken per country. Filters on the FAS columns INDICATOR, TYPE_OF_TRANSFORMATION, SECTOR, COUNTERPARTY_SECTOR (SEX = Total):

| Feature | INDICATOR | TYPE_OF_TRANSFORMATION | SECTOR | COUNTERPARTY_SECTOR |
|---|---|---|---|---|
| `branches_per_100k` | Branches excluding headquarters | Per 100,000 adults | Deposit-taking corporations, except the central bank | Not applicable |
| `atms_per_100k` | Automated teller machines (ATMs) | Per 100,000 adults | any | any |
| `deposit_accts_per_1000` | Deposit accounts | Per 1,000 adults | Deposit-taking corporations, except the central bank | Not applicable |
| `loan_accts_per_1000` | Loan accounts | Per 1,000 adults | Deposit-taking corporations, except the central bank | Not applicable |
| `mm_accounts_per_1000` | Registered mobile money accounts | Per 1,000 adults | any | any |
| `mm_agents_per_100k` | Registered mobile money agent outlets | Per 100,000 adults | any | any |
| `mm_value_pct_gdp` | Value of mobile money transactions (during the reference year) | Percent of GDP | any | any |
| `total_loans_pct_gdp` | Outstanding loans | Percent of GDP | Deposit-taking corporations, except the central bank | Not applicable |
| `total_deposits_pct_gdp` | Outstanding deposits | Percent of GDP | Deposit-taking corporations, except the central bank | Not applicable |
| `sme_loans_pct_gdp` | Outstanding loans | Percent of GDP | Deposit-taking corporations, except the central bank | Small and medium enterprises (SMEs) |
| `sme_share_of_corp_loan_accts` | Loan accounts | Percent of nonfinancial corporation loan accounts with commercial banks | Deposit-taking corporations, except the central bank | Small and medium enterprises (SMEs) |

`gender_ratio_borrowers` = female / male borrowers per 1,000 adults (commercial banks, households).

## Derived labels
- Laggard flags (classification targets): has_account below 80%, digital_payment below 60%, borrowed_formally below 20% (editable in `src/config.py`).
- Expected level and gap: out-of-fold regression predictions (clipped to 0-100) and actual minus expected.

## Processed tables

### Findex economy table

`data\processed\findex2025_economy.csv`, 141 rows. Parsed from Table B.1 by script 01.

| Column | Meaning | Type | Missing | Example |
|---|---|---|---|---|
| `economy` | Economy name as printed in the Findex report | str | 0% | Albania |
| `has_account` | Adults (%) with a financial-institution or mobile money account, 2024 (Findex) | float64 | 0% | 46.0 |
| `digital_payment` | Adults (%) who made or received a digital payment (blank for 43 mostly high-income economies) | float64 | 30% | 35.0 |
| `saved_formally` | Adults (%) who saved formally, using an account at a bank or similar institution or a mobile money account, per the report (blank for limited-indicator economies) | float64 | 30% | 15.0 |
| `borrowed_formally` | Adults (%) who borrowed formally in the past year as defined in the Findex 2025 report, which includes credit card use (blank for limited-indicator economies) | float64 | 30% | 11.0 |
| `mobile_phone` | Adults (%) who own a mobile phone | float64 | 0% | 93.0 |
| `internet_use` | Adults (%) who used the internet in the past 3 months | float64 | 0% | 83.0 |
| `limited_indicators` | True when digital payment, saving and borrowing are not reported for the economy | bool | 0% | False |

### Macro table

`data\processed\macro_table.csv`, 141 rows. Findex joined to FAS by script 02 (name-matched; Taiwan has no FAS data).

| Column | Meaning | Type | Missing | Example |
|---|---|---|---|---|
| `economy` | Economy name as printed in the Findex report | str | 0% | Albania |
| `has_account` | Adults (%) with a financial-institution or mobile money account, 2024 (Findex) | float64 | 0% | 46.0 |
| `digital_payment` | Adults (%) who made or received a digital payment (blank for 43 mostly high-income economies) | float64 | 30% | 35.0 |
| `saved_formally` | Adults (%) who saved formally, using an account at a bank or similar institution or a mobile money account, per the report (blank for limited-indicator economies) | float64 | 30% | 15.0 |
| `borrowed_formally` | Adults (%) who borrowed formally in the past year as defined in the Findex 2025 report, which includes credit card use (blank for limited-indicator economies) | float64 | 30% | 11.0 |
| `mobile_phone` | Adults (%) who own a mobile phone | float64 | 0% | 93.0 |
| `internet_use` | Adults (%) who used the internet in the past 3 months | float64 | 0% | 83.0 |
| `limited_indicators` | True when digital payment, saving and borrowing are not reported for the economy | bool | 0% | False |
| `fas_country` | Matching country name in the IMF FAS file | str | 1% | Albania |
| `branches_per_100k` | Commercial bank branches per 100,000 adults (IMF FAS) | float64 | 4% | 21.38405351831475 |
| `branches_per_100k_year` | Year of the FAS value used (latest in 2019-2025) (branches_per_100k_year) | float64 | 4% | 2025.0 |
| `atms_per_100k` | ATMs per 100,000 adults (IMF FAS) | float64 | 4% | 55.68019663122051 |
| `atms_per_100k_year` | Year of the FAS value used (latest in 2019-2025) (atms_per_100k_year) | float64 | 4% | 2025.0 |
| `deposit_accts_per_1000` | Commercial bank deposit accounts per 1,000 adults (IMF FAS) | float64 | 26% | 2331.884593478425 |
| `deposit_accts_per_1000_year` | Year of the FAS value used (latest in 2019-2025) (deposit_accts_per_1000_year) | float64 | 26% | 2025.0 |
| `loan_accts_per_1000` | Commercial bank loan accounts per 1,000 adults (IMF FAS) | float64 | 35% | 234.7417888296645 |
| `loan_accts_per_1000_year` | Year of the FAS value used (latest in 2019-2025) (loan_accts_per_1000_year) | float64 | 35% | 2025.0 |
| `mm_accounts_per_1000` | Registered mobile money accounts per 1,000 adults (IMF FAS; accounts, not unique users) | float64 | 60% | 166.5690179258591 |
| `mm_accounts_per_1000_year` | Year of the FAS value used (latest in 2019-2025) (mm_accounts_per_1000_year) | float64 | 60% | 2025.0 |
| `mm_agents_per_100k` | Registered mobile money agent outlets per 100,000 adults (IMF FAS; definitions vary) | float64 | 64% | 2083.69483781803 |
| `mm_agents_per_100k_year` | Year of the FAS value used (latest in 2019-2025) (mm_agents_per_100k_year) | float64 | 64% | 2025.0 |
| `mm_value_pct_gdp` | Value of mobile money transactions, % of GDP (IMF FAS) | float64 | 59% | 3.577221704069473 |
| `mm_value_pct_gdp_year` | Year of the FAS value used (latest in 2019-2025) (mm_value_pct_gdp_year) | float64 | 59% | 2025.0 |
| `total_loans_pct_gdp` | Outstanding commercial bank loans, % of GDP (IMF FAS) | float64 | 4% | 34.08025124864389 |
| `total_loans_pct_gdp_year` | Year of the FAS value used (latest in 2019-2025) (total_loans_pct_gdp_year) | float64 | 4% | 2025.0 |
| `total_deposits_pct_gdp` | Outstanding commercial bank deposits, % of GDP (IMF FAS) | float64 | 4% | 66.09008821368585 |
| `total_deposits_pct_gdp_year` | Year of the FAS value used (latest in 2019-2025) (total_deposits_pct_gdp_year) | float64 | 4% | 2025.0 |
| `sme_loans_pct_gdp` | Reported outstanding commercial bank loans to SMEs, % of GDP (IMF FAS; may be partial) | float64 | 47% | 9.07933593769303 |
| `sme_loans_pct_gdp_year` | Year of the FAS value used (latest in 2019-2025) (sme_loans_pct_gdp_year) | float64 | 47% | 2025.0 |
| `sme_share_of_corp_loan_accts` | SME loan accounts as % of nonfinancial corporation loan accounts (IMF FAS) | float64 | 65% | 79.57041681179612 |
| `sme_share_of_corp_loan_accts_year` | Year of the FAS value used (latest in 2019-2025) (sme_share_of_corp_loan_accts_year) | float64 | 65% | 2025.0 |
| `gender_ratio_borrowers` | Female / male borrowers per 1,000 adults at commercial banks (IMF FAS, households) | float64 | 64% | 0.7761929380492946 |
| `dq_flags` | Data-quality flags (extreme values, implausible counts, probable partial reporting) | str | 72% | mm_accounts_per_1000=1034: m |
| `n_fas_features` | Number of FAS indicators available for the economy | int64 | 0% | 12 |

### Macro country table (app input)

`outputs\tables\macro_country_table.csv`, 141 rows. Adds model outputs and typologies (scripts 03-04).

| Column | Meaning | Type | Missing | Example |
|---|---|---|---|---|
| `economy` | Economy name as printed in the Findex report | str | 0% | Albania |
| `has_account` | Adults (%) with a financial-institution or mobile money account, 2024 (Findex) | float64 | 0% | 46.0 |
| `digital_payment` | Adults (%) who made or received a digital payment (blank for 43 mostly high-income economies) | float64 | 30% | 35.0 |
| `saved_formally` | Adults (%) who saved formally, using an account at a bank or similar institution or a mobile money account, per the report (blank for limited-indicator economies) | float64 | 30% | 15.0 |
| `borrowed_formally` | Adults (%) who borrowed formally in the past year as defined in the Findex 2025 report, which includes credit card use (blank for limited-indicator economies) | float64 | 30% | 11.0 |
| `mobile_phone` | Adults (%) who own a mobile phone | float64 | 0% | 93.0 |
| `internet_use` | Adults (%) who used the internet in the past 3 months | float64 | 0% | 83.0 |
| `limited_indicators` | True when digital payment, saving and borrowing are not reported for the economy | bool | 0% | False |
| `fas_country` | Matching country name in the IMF FAS file | str | 1% | Albania |
| `branches_per_100k` | Commercial bank branches per 100,000 adults (IMF FAS) | float64 | 4% | 21.38405351831475 |
| `branches_per_100k_year` | Year of the FAS value used (latest in 2019-2025) (branches_per_100k_year) | float64 | 4% | 2025.0 |
| `atms_per_100k` | ATMs per 100,000 adults (IMF FAS) | float64 | 4% | 55.68019663122051 |
| `atms_per_100k_year` | Year of the FAS value used (latest in 2019-2025) (atms_per_100k_year) | float64 | 4% | 2025.0 |
| `deposit_accts_per_1000` | Commercial bank deposit accounts per 1,000 adults (IMF FAS) | float64 | 26% | 2331.884593478425 |
| `deposit_accts_per_1000_year` | Year of the FAS value used (latest in 2019-2025) (deposit_accts_per_1000_year) | float64 | 26% | 2025.0 |
| `loan_accts_per_1000` | Commercial bank loan accounts per 1,000 adults (IMF FAS) | float64 | 35% | 234.7417888296645 |
| `loan_accts_per_1000_year` | Year of the FAS value used (latest in 2019-2025) (loan_accts_per_1000_year) | float64 | 35% | 2025.0 |
| `mm_accounts_per_1000` | Registered mobile money accounts per 1,000 adults (IMF FAS; accounts, not unique users) | float64 | 60% | 166.5690179258591 |
| `mm_accounts_per_1000_year` | Year of the FAS value used (latest in 2019-2025) (mm_accounts_per_1000_year) | float64 | 60% | 2025.0 |
| `mm_agents_per_100k` | Registered mobile money agent outlets per 100,000 adults (IMF FAS; definitions vary) | float64 | 64% | 2083.69483781803 |
| `mm_agents_per_100k_year` | Year of the FAS value used (latest in 2019-2025) (mm_agents_per_100k_year) | float64 | 64% | 2025.0 |
| `mm_value_pct_gdp` | Value of mobile money transactions, % of GDP (IMF FAS) | float64 | 59% | 3.577221704069473 |
| `mm_value_pct_gdp_year` | Year of the FAS value used (latest in 2019-2025) (mm_value_pct_gdp_year) | float64 | 59% | 2025.0 |
| `total_loans_pct_gdp` | Outstanding commercial bank loans, % of GDP (IMF FAS) | float64 | 4% | 34.08025124864389 |
| `total_loans_pct_gdp_year` | Year of the FAS value used (latest in 2019-2025) (total_loans_pct_gdp_year) | float64 | 4% | 2025.0 |
| `total_deposits_pct_gdp` | Outstanding commercial bank deposits, % of GDP (IMF FAS) | float64 | 4% | 66.09008821368585 |
| `total_deposits_pct_gdp_year` | Year of the FAS value used (latest in 2019-2025) (total_deposits_pct_gdp_year) | float64 | 4% | 2025.0 |
| `sme_loans_pct_gdp` | Reported outstanding commercial bank loans to SMEs, % of GDP (IMF FAS; may be partial) | float64 | 47% | 9.07933593769303 |
| `sme_loans_pct_gdp_year` | Year of the FAS value used (latest in 2019-2025) (sme_loans_pct_gdp_year) | float64 | 47% | 2025.0 |
| `sme_share_of_corp_loan_accts` | SME loan accounts as % of nonfinancial corporation loan accounts (IMF FAS) | float64 | 65% | 79.57041681179612 |
| `sme_share_of_corp_loan_accts_year` | Year of the FAS value used (latest in 2019-2025) (sme_share_of_corp_loan_accts_year) | float64 | 65% | 2025.0 |
| `gender_ratio_borrowers` | Female / male borrowers per 1,000 adults at commercial banks (IMF FAS, households) | float64 | 64% | 0.7761929380492946 |
| `dq_flags` | Data-quality flags (extreme values, implausible counts, probable partial reporting) | str | 72% | mm_accounts_per_1000=1034: m |
| `n_fas_features` | Number of FAS indicators available for the economy | int64 | 0% | 12 |
| `p_laggard_has_account` | Out-of-fold probability the economy is a laggard on this outcome | float64 | 0% | 0.7450982133864814 |
| `expected_has_account` | Out-of-fold predicted level (%) from supply and connectivity, clipped to 0-100 | float64 | 0% | 68.8750314782616 |
| `gap_has_account` | Actual minus expected level (percentage points) | float64 | 0% | -22.875031478261604 |
| `p_laggard_digital_payment` | Out-of-fold probability the economy is a laggard on this outcome | float64 | 30% | 0.5070231010695453 |
| `expected_digital_payment` | Out-of-fold predicted level (%) from supply and connectivity, clipped to 0-100 | float64 | 30% | 55.42707304796586 |
| `gap_digital_payment` | Actual minus expected level (percentage points) | float64 | 30% | -20.427073047965862 |
| `p_laggard_borrowed_formally` | Out-of-fold probability the economy is a laggard on this outcome | float64 | 30% | 0.9836106988266808 |
| `expected_borrowed_formally` | Out-of-fold predicted level (%) from supply and connectivity, clipped to 0-100 | float64 | 30% | 16.830370382200094 |
| `gap_borrowed_formally` | Actual minus expected level (percentage points) | float64 | 30% | -5.830370382200094 |
| `typology` | K-means country typology (access, connectivity, infrastructure), tiers ordered by account ownership | str | 0% | Tier 3: strongest on bank br |
| `digital_first_index` | Proxy (0-100): mean percentile rank of digital payments, internet use, mobile money accounts. Not environmental performance | float64 | 30% | 29.8 |

### Nigeria weighted gap table

`outputs\tables\nga_access_gaps.csv`, 36 rows. Survey-weighted rates with bootstrap intervals (script 06).

| Column | Meaning | Type | Missing | Example |
|---|---|---|---|---|
| `target` | Outcome modelled (has_account or digital_payment) | str | 0% | has_account |
| `dimension` | Breakdown dimension | str | 0% | gender |
| `group` | Group within the dimension | str | 0% | Male |
| `n` | Respondents in the group | int64 | 0% | 553 |
| `weighted_rate_pct` | Survey-weighted rate (%) | float64 | 0% | 74.3 |
| `ci95_low` | Lower 95% bootstrap bound (%) | float64 | 0% | 68.6 |
| `ci95_high` | Upper 95% bootstrap bound (%) | float64 | 0% | 80.1 |

### Nigeria model fairness table

`outputs\tables\nga_model_fairness.csv`, 36 rows. Out-of-fold calibration and error rates by group (script 06).

| Column | Meaning | Type | Missing | Example |
|---|---|---|---|---|
| `target` | Outcome modelled (has_account or digital_payment) | str | 0% | has_account |
| `dimension` | Breakdown dimension | str | 0% | gender |
| `group` | Group within the dimension | str | 0% | Male |
| `n` | Respondents in the group | int64 | 0% | 553 |
| `actual_rate` | Unweighted observed rate in the sample | float64 | 0% | 0.843 |
| `mean_predicted` | Mean out-of-fold predicted probability | float64 | 0% | 0.837 |
| `tpr` | True-positive rate at threshold 0.5 | float64 | 0% | 0.97 |
| `fpr` | False-positive rate at threshold 0.5 | float64 | 0% | 0.471 |
| `selection_rate` | Share predicted positive at 0.5 | float64 | 0% | 0.892 |
| `tpr_gap_in_dimension` | Max minus min TPR across groups of the dimension | float64 | 0% | 0.067 |
| `flag_tpr_gap_gt_0.10` | True when the TPR gap exceeds 0.10 (expected where base rates differ) | bool | 0% | False |

### Synthetic SME profiles

`data\processed\synthetic_smes.csv`, 180 rows. ALL SYNTHETIC (script 05); only the generator-ownership share is a published figure.

| Column | Meaning | Type | Missing | Example |
|---|---|---|---|---|
| `sme_id` | Synthetic SME identifier (SYN-xxxx) | str | 0% | SYN-0000 |
| `sector` | agro_processing, light_manufacturing or cold_chain_retail | str | 0% | agro_processing |
| `monthly_revenue` | Monthly revenue, USD (synthetic) | float64 | 0% | 8277.2 |
| `material_spend` | Monthly inputs incl. wasted share, USD | float64 | 0% | 3953.45 |
| `fuel_spend` | Monthly diesel/petrol spend, USD | float64 | 0% | 1917.99 |
| `grid_energy_spend` | Monthly grid electricity spend, USD | float64 | 0% | 405.79 |
| `other_opex` | Monthly labour, rent and other costs, USD | float64 | 0% | 1457.73 |
| `waste_value` | Monthly value of inputs lost to scrap or spoilage (part of material_spend), USD | float64 | 0% | 326.94 |
| `circular_input_share` | Share (0-1) of inputs recycled or reused | float64 | 0% | 0.228 |
| `existing_debt_service` | Existing monthly debt service, USD | float64 | 0% | 440.97 |
| `ledger_months` | Months of ledger history | int64 | 0% | 6 |
| `digital_payment_share` | Share (0-1) of sales received digitally | float64 | 0% | 0.215 |
| `country` | Country label | str | 0% | Nigeria |
| `synthetic` | Always True: profile is synthetic | bool | 0% | True |

