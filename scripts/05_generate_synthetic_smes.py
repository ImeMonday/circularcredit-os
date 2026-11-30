"""Step 5: generate labelled-synthetic SME profiles, run the baseline underwriting, and export the assumptions register.

Outputs: data/processed/synthetic_smes.csv, outputs/tables/synthetic_baseline_decisions.csv, docs/assumptions.json
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402
from src.sme_engine import (DEFAULT_ASSUMPTIONS, SECTOR_PARAMS, UPGRADES, generate_synthetic_smes, smes_to_frame,  # noqa: E402
                            underwrite)


def main(n_per_sector=60):
    C.ensure_dirs()
    smes = generate_synthetic_smes(n_per_sector, seed=C.SEED)
    frame = smes_to_frame(smes)
    frame.to_csv(C.PROCESSED / "synthetic_smes.csv", index=False)

    rows = []
    for s in smes:
        request = round(s.monthly_revenue * 2.0, -2)  # illustrative ask: two months of revenue
        r = underwrite(s, request)
        rows.append({"sme_id": s.sme_id, "sector": s.sector, "requested_usd": request, "decision": r["decision"],
                     "approved_usd": r["approved_usd"], "dscr_at_request": r["dscr_at_request"],
                     "resource_score": r["resource_score"], "green_programme_eligible": r["green_programme_eligible"],
                     "rules_failed": ",".join(r["rules_failed"])})
    res = pd.DataFrame(rows)
    res.to_csv(C.TABLES / "synthetic_baseline_decisions.csv", index=False)
    (C.DOCS / "assumptions.json").write_text(json.dumps(
        {"assumptions": DEFAULT_ASSUMPTIONS, "upgrades": UPGRADES, "sector_params": SECTOR_PARAMS,
         "note": "All SME profiles are synthetic. ILLUSTRATIVE entries must be replaced with cited values."}, indent=2))
    print(f"{len(frame)} synthetic SMEs written")
    print(res.decision.value_counts().to_string())
    print("\nResource score by sector:\n", res.groupby("sector").resource_score.describe().round(1).to_string())
    print("\nUnverified (ILLUSTRATIVE) assumptions to cite or replace:",
          sorted(k for k, x in DEFAULT_ASSUMPTIONS.items() if x["status"] == "ILLUSTRATIVE"))


if __name__ == "__main__":
    main()
