"""Central settings. Edit here, not inside the scripts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_FINDEX = ROOT / "data" / "raw" / "findex"
RAW_FAS = ROOT / "data" / "raw" / "fas"
PROCESSED = ROOT / "data" / "processed"
MODELS = ROOT / "models"
OUT = ROOT / "outputs"
TABLES = OUT / "tables"
METRICS = OUT / "metrics"
FIGURES = OUT / "figures"
DOCS = ROOT / "docs"

SEED = 42

# FAS values are taken from the most recent year inside this window (Findex outcomes are 2024).
FAS_MIN_YEAR = 2019
FAS_MAX_YEAR = 2025

CB = "Deposit-taking corporations, except the central bank"  # commercial banks
SME = "Small and medium enterprises (SMEs)"
NA = "Not applicable"

# name: (INDICATOR, TYPE_OF_TRANSFORMATION, SECTOR, COUNTERPARTY_SECTOR); None = do not filter on that column.
# SEX is always "Total" except for the gender-ratio series built in 02_build_macro_table.py.
FAS_SPECS = {
    "branches_per_100k": ("Branches excluding headquarters", "Per 100,000 adults", CB, NA),
    "atms_per_100k": ("Automated teller machines (ATMs)", "Per 100,000 adults", None, None),
    "deposit_accts_per_1000": ("Deposit accounts", "Per 1,000 adults", CB, NA),
    "loan_accts_per_1000": ("Loan accounts", "Per 1,000 adults", CB, NA),
    "mm_accounts_per_1000": ("Registered mobile money accounts", "Per 1,000 adults", None, None),
    "mm_agents_per_100k": ("Registered mobile money agent outlets", "Per 100,000 adults", None, None),
    "mm_value_pct_gdp": ("Value of mobile money transactions (during the reference year)", "Percent of GDP", None, None),
    "total_loans_pct_gdp": ("Outstanding loans", "Percent of GDP", CB, NA),
    "total_deposits_pct_gdp": ("Outstanding deposits", "Percent of GDP", CB, NA),
    "sme_loans_pct_gdp": ("Outstanding loans", "Percent of GDP", CB, SME),
    "sme_share_of_corp_loan_accts": (
        "Loan accounts",
        "Percent of nonfinancial corporation loan accounts with commercial banks",
        CB,
        SME,
    ),
}
FAS_FEATURES = list(FAS_SPECS) + ["gender_ratio_borrowers"]
FINDEX_FEATURES = ["mobile_phone", "internet_use"]
HEAVY_TAILED = [
    "branches_per_100k", "atms_per_100k", "deposit_accts_per_1000", "loan_accts_per_1000",
    "mm_accounts_per_1000", "mm_agents_per_100k", "mm_value_pct_gdp", "total_loans_pct_gdp",
    "total_deposits_pct_gdp", "sme_loans_pct_gdp",
]

# Laggard definition per outcome: value (adults %, 2024) below the threshold. Edit if you prefer other cut-offs.
TARGETS = {"has_account": 80.0, "digital_payment": 60.0, "borrowed_formally": 20.0}

NIGERIA = "Nigeria"
PEERS = ["Kenya", "Ghana", "South Africa", "Egypt, Arab Rep.", "Ethiopia", "Senegal", "Tanzania", "Uganda", "India"]


def ensure_dirs():
    for p in (RAW_FINDEX, RAW_FAS, PROCESSED, MODELS, TABLES, METRICS, FIGURES, DOCS):
        p.mkdir(parents=True, exist_ok=True)


def find_fas_csv():
    files = sorted(RAW_FAS.glob("*.csv"))
    if not files:
        raise SystemExit(f"Put the IMF FAS CSV in {RAW_FAS}")
    return files[0]
