"""Step 2: build the economy-level table (Findex 2025 outcomes + IMF FAS supply indicators).

Inputs : data/processed/findex2025_economy.csv  (from script 01)
         data/raw/fas/<IMF FAS export>.csv       (wide format, one column per year)
Outputs: data/processed/macro_table.csv
         outputs/tables/unmatched_economies.csv, outputs/tables/fas_coverage.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402
from src.names import match_to_fas  # noqa: E402


def latest_in_window(sub, year_cols, name):
    """For each country keep the most recent non-missing value inside [FAS_MIN_YEAR, FAS_MAX_YEAR]."""
    yrs = [y for y in year_cols if C.FAS_MIN_YEAR <= int(y) <= C.FAS_MAX_YEAR]
    rows = []
    for country, g in sub.groupby("COUNTRY"):
        best = None
        for y in reversed(yrs):
            vals = g[y].dropna()
            if not vals.empty:
                best = (float(vals.iloc[0]), int(y))
                break
        if best:
            rows.append({"fas_country": country, name: best[0], f"{name}_year": best[1]})
    return pd.DataFrame(rows, columns=["fas_country", name, f"{name}_year"])


def select(df, ind, trans, sector, cpty, sex="Total"):
    m = (df.INDICATOR == ind) & (df.TYPE_OF_TRANSFORMATION == trans) & (df.SEX == sex)
    if sector:
        m &= df.SECTOR == sector
    if cpty:
        m &= df.COUNTERPARTY_SECTOR == cpty
    return df[m]


def main():
    C.ensure_dirs()
    fx_path = C.PROCESSED / "findex2025_economy.csv"
    if not fx_path.exists():
        raise SystemExit("Run scripts/01_parse_findex_report.py first.")
    fx = pd.read_csv(fx_path)
    fas = pd.read_csv(C.find_fas_csv(), low_memory=False)
    year_cols = [c for c in fas.columns if str(c).isdigit()]
    need = {"COUNTRY", "INDICATOR", "SECTOR", "COUNTERPARTY_SECTOR", "SEX", "TYPE_OF_TRANSFORMATION"}
    if not need.issubset(fas.columns):
        raise SystemExit(f"FAS file is missing columns: {sorted(need - set(fas.columns))}")

    # 1) one value per country per FAS series
    snap = None
    for name, (ind, trans, sector, cpty) in C.FAS_SPECS.items():
        part = latest_in_window(select(fas, ind, trans, sector, cpty), year_cols, name)
        snap = part if snap is None else snap.merge(part, on="fas_country", how="outer")

    # 2) gender ratio: female / male borrowers per 1,000 adults (commercial banks, households)
    f = latest_in_window(select(fas, "Borrowers", "Per 1,000 adults", C.CB, "Households", "Female"), year_cols, "b_f")
    m = latest_in_window(select(fas, "Borrowers", "Per 1,000 adults", C.CB, "Households", "Male"), year_cols, "b_m")
    g = f.merge(m, on="fas_country")
    g["gender_ratio_borrowers"] = g["b_f"] / g["b_m"].replace(0, np.nan)
    snap = snap.merge(g[["fas_country", "gender_ratio_borrowers"]], on="fas_country", how="left")

    # 3) attach to Findex economies
    mapping = match_to_fas(fx.economy, fas.COUNTRY.unique())
    fx["fas_country"] = fx.economy.map(mapping)
    fx[fx.fas_country.isna()][["economy"]].to_csv(C.TABLES / "unmatched_economies.csv", index=False)
    table = fx.merge(snap, on="fas_country", how="left")

    # 4) data-quality flags: robust z-score on log1p values (median/MAD) -> flag extreme outliers
    flags = [[] for _ in range(len(table))]
    for col in C.HEAVY_TAILED:
        x = np.log1p(table[col].clip(lower=0))
        med = x.median()
        mad = (x - med).abs().median() or np.nan
        z = 0.6745 * (x - med) / mad
        for i in np.where(z.abs() > 4)[0]:
            flags[i].append(f"{col}={table[col].iloc[i]:.4g} (extreme vs peers; check definition/units)")
    # plausibility rules (counts per adult that look like definition changes or double counting)
    rules = {"mm_agents_per_100k": (">", 5000, "implausibly many agent outlets per adult; likely a definition change"),
             "mm_accounts_per_1000": (">", 1000, "more mobile money accounts than adults; accounts, not unique users"),
             "sme_loans_pct_gdp": ("<", 0.1, "very low SME loan share; probably partial reporting of the SME category")}
    for col, (op, lim, msg) in rules.items():
        hit = table[col] > lim if op == ">" else table[col] < lim
        for i in np.where(hit.fillna(False).to_numpy())[0]:
            flags[i].append(f"{col}={table[col].iloc[i]:.4g}: {msg}")
    table["dq_flags"] = ["; ".join(f) for f in flags]
    table["n_fas_features"] = table[C.FAS_FEATURES].notna().sum(axis=1)

    table.to_csv(C.PROCESSED / "macro_table.csv", index=False)
    cov = table[C.FAS_FEATURES].notna().sum().rename("n_economies_with_value").to_frame()
    cov["share"] = (cov.n_economies_with_value / len(table)).round(2)
    cov.to_csv(C.TABLES / "fas_coverage.csv")

    print(f"macro_table.csv: {len(table)} economies; unmatched to FAS: {int(fx.fas_country.isna().sum())}")
    print(cov.to_string())
    ng = table[table.economy == C.NIGERIA]
    if not ng.empty:
        print("\nNigeria row:\n", ng.T.to_string())


if __name__ == "__main__":
    main()
