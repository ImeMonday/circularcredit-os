"""Step 4: country typologies, over/under-performers and the Nigeria snapshot (feeds the Macro Explorer).

Outputs: outputs/tables/macro_country_table.csv, outputs/tables/nigeria_snapshot.json,
         outputs/tables/cluster_profiles.csv
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.impute import SimpleImputer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402

K = 4
CLUSTER_COLS = ["has_account", "mobile_phone", "internet_use", "branches_per_100k", "atms_per_100k", "total_loans_pct_gdp"]
LOG_COLS = ["branches_per_100k", "atms_per_100k", "total_loans_pct_gdp"]
PRETTY = {"has_account": "account ownership", "mobile_phone": "mobile phones", "internet_use": "internet use",
          "branches_per_100k": "bank branches", "atms_per_100k": "ATMs", "total_loans_pct_gdp": "bank lending"}


def pct_rank(s):
    return s.rank(pct=True) * 100


def main():
    C.ensure_dirs()
    df = pd.read_csv(C.PROCESSED / "macro_table.csv")
    oof_path = C.TABLES / "oof_predictions.csv"
    if oof_path.exists():
        df = df.merge(pd.read_csv(oof_path), on="economy", how="left")

    # --- typologies (k-means on standardised access, connectivity and infrastructure indicators)
    Z = df[CLUSTER_COLS].astype(float).copy()
    Z[LOG_COLS] = np.log1p(Z[LOG_COLS])
    Zs = StandardScaler().fit_transform(SimpleImputer(strategy="median").fit_transform(Z))
    km = KMeans(n_clusters=K, n_init=20, random_state=C.SEED).fit(Zs)
    sil = float(silhouette_score(Zs, km.labels_))
    cent = pd.DataFrame(km.cluster_centers_, columns=CLUSTER_COLS)
    order = df.assign(c=km.labels_).groupby("c").has_account.mean().sort_values(ascending=False).index.tolist()
    names = {}
    for rank, c in enumerate(order, start=1):
        z = cent.loc[c].sort_values()
        hi = [PRETTY[k] for k in z.index[::-1][:2]]
        lo = [PRETTY[k] for k in z.index[:1]]
        names[c] = f"Tier {rank}: strongest on {' & '.join(hi)}; weakest on {lo[0]}"
    df["typology"] = [names[c] for c in km.labels_]
    prof = df.groupby("typology")[["has_account", "digital_payment", "borrowed_formally", "mobile_phone", "internet_use"]].mean().round(1)
    prof.insert(0, "n_economies", df.groupby("typology").size())
    prof.to_csv(C.TABLES / "cluster_profiles.csv")

    # --- digital-first access index: PROXY for resource-light delivery, not environmental performance
    comps = pd.DataFrame({"digital_payment": pct_rank(df.digital_payment), "internet_use": pct_rank(df.internet_use),
                          "mm_accounts": pct_rank(df.mm_accounts_per_1000)})
    df["digital_first_index"] = comps.mean(axis=1).where(comps.notna().sum(axis=1) >= 2).round(1)

    df.to_csv(C.TABLES / "macro_country_table.csv", index=False)

    # --- Nigeria snapshot with global percentiles and peers
    ng = df[df.economy == C.NIGERIA]
    if ng.empty:
        print("Nigeria not found in the table")
        return
    ng = ng.iloc[0]
    inds = ["has_account", "digital_payment", "saved_formally", "borrowed_formally", "mobile_phone", "internet_use",
            "branches_per_100k", "atms_per_100k", "total_loans_pct_gdp", "sme_loans_pct_gdp", "digital_first_index"]
    snap = {"typology": ng.typology, "dq_flags": ng.dq_flags if isinstance(ng.dq_flags, str) else "", "indicators": {}}
    for c in inds:
        col = df[c].dropna()
        if pd.notna(ng[c]) and len(col):
            snap["indicators"][c] = {"value": round(float(ng[c]), 2), "global_percentile": round(float((col < ng[c]).mean() * 100), 0),
                                     "n_economies": int(len(col))}
    for t in C.TARGETS:
        if f"expected_{t}" in df and pd.notna(ng.get(f"expected_{t}")):
            snap[f"{t}_expected_from_supply_and_connectivity"] = round(float(ng[f"expected_{t}"]), 1)
            snap[f"{t}_gap_vs_expected_pts"] = round(float(ng[f"gap_{t}"]), 1)
    peers = df[df.economy.isin(C.PEERS + [C.NIGERIA])][["economy", "has_account", "digital_payment", "borrowed_formally",
                                                         "mobile_phone", "internet_use", "typology"]]
    snap["peers"] = peers.to_dict(orient="records")
    (C.TABLES / "nigeria_snapshot.json").write_text(json.dumps(snap, indent=2, default=str))

    print(f"silhouette={sil:.2f}; typologies:\n{prof.to_string()}")
    print("\nLargest under-performers vs expected account ownership (negative gap):")
    if "gap_has_account" in df:
        print(df.nsmallest(8, "gap_has_account")[["economy", "has_account", "expected_has_account", "gap_has_account"]]
              .round(1).to_string(index=False))
    print("\nNigeria:", json.dumps({k: v for k, v in snap.items() if k != "peers"}, indent=1, default=str)[:1400])


if __name__ == "__main__":
    main()
