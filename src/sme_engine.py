"""CircularCredit OS - deterministic SME underwriting and green-tranche scenario engine.

Nothing in this module is a trained model:
  * repayment capacity  = DSCR formula + lender policy rules
  * resource efficiency = transparent weighted index of ledger-derived indicators
  * green upgrade       = scenario with editable assumptions (NOT a learned causal effect)

Every parameter in DEFAULT_ASSUMPTIONS has a status:
  PUBLISHED    -> backed by a source (cite it in the README)
  POLICY       -> a lender-editable underwriting rule
  ILLUSTRATIVE -> placeholder; replace with a cited value before submission (receipts list these)
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ENGINE_VERSION = "0.1.0"


def _a(value, unit, status, source, note=""):
    return {"value": value, "unit": unit, "status": status, "source": source, "note": note}


DEFAULT_ASSUMPTIONS = {
    # ---- published (reference values; cite in README) ----
    "generator_ownership_share": _a(0.707, "share of firms", "PUBLISHED",
                                    "AfDB, reported Jun 2026: 70.7% of Nigerian firms own or share generators"),
    "outage_loss_share_low": _a(0.03, "share of annual sales", "PUBLISHED",
                                "AfDB, reported Jun 2026: outages cost about 3% of annual sales", "reference only"),
    "outage_loss_share_high": _a(0.156, "share of annual sales", "PUBLISHED",
                                 "Energy for Growth Hub table based on older World Bank Enterprise Surveys; check survey year",
                                 "reference only; sources disagree, show as a range"),
    # ---- lender policy (editable) ----
    "min_dscr": _a(1.20, "x", "POLICY", "Lender policy"),
    "target_dscr": _a(1.35, "x", "POLICY", "Lender policy: payment capacity is sized to this DSCR"),
    "max_revenue_multiple": _a(3.0, "x monthly revenue", "POLICY", "Lender policy"),
    "min_ledger_months": _a(6, "months", "POLICY", "Below this the case is referred to manual review"),
    "thin_file_months": _a(12, "months", "POLICY", "Below this the thin-file haircut applies"),
    "thin_file_haircut": _a(0.75, "x limit", "POLICY", "Limit multiplier for thin files"),
    "green_floor_score": _a(40, "score 0-100", "POLICY", "Minimum resource score to join the green step-down programme"),
    "stepdown_tiers": _a([[10, 100], [20, 175], [30, 250]], "score gain -> bps", "POLICY",
                         "Verified score improvement unlocks a rate step-down"),
    "rate_floor_annual": _a(0.10, "per year", "POLICY", "Rate cannot fall below this floor"),
    # ---- illustrative placeholders: replace + cite ----
    "base_rate_annual": _a(0.22, "per year", "ILLUSTRATIVE", "TODO cite a current SME lending rate"),
    "tenor_months": _a(24, "months", "ILLUSTRATIVE", "TODO cite typical working-capital tenor"),
    "diesel_price_usd_per_litre": _a(1.0, "USD/litre", "ILLUSTRATIVE", "TODO cite current pump price"),
    "diesel_co2e_kg_per_litre": _a(2.68, "kgCO2e/litre", "ILLUSTRATIVE", "TODO cite an emission-factor source"),
    "score_weights": _a({"energy_cost_share": 0.35, "fuel_share_of_energy": 0.25, "waste_ratio": 0.25,
                         "circular_input_share": 0.15}, "weights", "ILLUSTRATIVE", "Index design; justify in README"),
    "score_thresholds": _a({"energy_cost_share": [0.05, 0.30], "fuel_share_of_energy": [0.10, 0.80],
                            "waste_ratio": [0.02, 0.15], "circular_input_share": [0.30, 0.0]},
                           "[good, poor]", "ILLUSTRATIVE", "Sector benchmarks; replace with cited ranges"),
}

# capex and effects at 100% funding; effects scale linearly with funding share (stated simplification)
UPGRADES = {
    "solar_cold_storage": {"label": "Solar + cold storage", "capex_usd": 12000.0, "fuel_savings_pct": 0.55,
                           "waste_reduction_pct": 0.25, "circular_share_gain": 0.0, "status": "ILLUSTRATIVE"},
    "waste_recovery": {"label": "Waste recovery line", "capex_usd": 6000.0, "fuel_savings_pct": 0.0,
                       "waste_reduction_pct": 0.40, "circular_share_gain": 0.10, "status": "ILLUSTRATIVE"},
    "circular_packaging": {"label": "Reusable / bulk packaging", "capex_usd": 4000.0, "fuel_savings_pct": 0.0,
                           "waste_reduction_pct": 0.15, "circular_share_gain": 0.15, "status": "ILLUSTRATIVE"},
}

MILESTONES = [
    "Verify installation of the financed asset (lender staff or third party)",
    "Collect 3 consecutive months of fuel/energy receipts or meter reads after installation",
    "Recompute the resource score from verified data; the rate step-down locks only if the score gain holds",
]


@dataclass
class SME:
    sme_id: str
    sector: str
    monthly_revenue: float
    material_spend: float          # monthly inputs, including the wasted share
    fuel_spend: float              # diesel/petrol (generators, vehicles)
    grid_energy_spend: float
    other_opex: float              # labour, rent, etc.
    waste_value: float             # monthly value of inputs lost to scrap/spoilage (part of material_spend)
    circular_input_share: float    # 0-1 share of inputs that are recycled/reused
    existing_debt_service: float   # monthly
    ledger_months: int
    digital_payment_share: float   # 0-1 share of sales received digitally (a ledger-verifiability signal)
    country: str = "Nigeria"
    synthetic: bool = True


# ---------------------------------------------------------------- finance helpers
def operating_income(s: SME) -> float:
    return s.monthly_revenue - s.material_spend - s.fuel_spend - s.grid_energy_spend - s.other_opex


def annuity(principal: float, annual_rate: float, months: int) -> float:
    if principal <= 0 or months <= 0:
        return 0.0
    r = annual_rate / 12
    return principal / months if r == 0 else principal * r / (1 - (1 + r) ** -months)


def principal_from_payment(pmt: float, annual_rate: float, months: int) -> float:
    if pmt <= 0 or months <= 0:
        return 0.0
    r = annual_rate / 12
    return pmt * months if r == 0 else pmt * (1 - (1 + r) ** -months) / r


def safe_dscr(income: float, debt_service: float) -> float:
    if debt_service <= 1e-9:
        return 99.0
    return float(max(-99.0, min(99.0, income / debt_service)))


# ---------------------------------------------------------------- resource-efficiency index
def resource_metrics(s: SME) -> dict:
    energy = s.fuel_spend + s.grid_energy_spend
    rev = s.monthly_revenue
    return {
        "energy_cost_share": energy / rev if rev > 0 else 1.0,
        "fuel_share_of_energy": s.fuel_spend / energy if energy > 0 else 0.0,
        "waste_ratio": s.waste_value / s.material_spend if s.material_spend > 0 else 0.0,
        "circular_input_share": s.circular_input_share,
        "energy_cost_per_1k_revenue_usd": 1000 * energy / rev if rev > 0 else None,
    }


def _lin_score(x, good, poor):
    v = (poor - x) / (poor - good) if poor > good else (x - poor) / (good - poor)
    return float(min(1.0, max(0.0, v)))


def resource_score(metrics: dict, a: dict) -> tuple[float, dict]:
    w, t = a["score_weights"]["value"], a["score_thresholds"]["value"]
    comps = {k: {"value": metrics[k], "score": _lin_score(metrics[k], *t[k]), "weight": w[k]} for k in w}
    total = 100 * sum(c["score"] * c["weight"] for c in comps.values()) / sum(w.values())
    return round(total, 1), comps


# ---------------------------------------------------------------- underwriting
def _rule(rule_id, passed, threshold, observed):
    return {"id": rule_id, "passed": bool(passed), "threshold": threshold, "observed": observed}


def underwrite(s: SME, request_usd: float, a: dict | None = None) -> dict:
    a = a or DEFAULT_ASSUMPTIONS
    v = lambda k: a[k]["value"]  # noqa: E731
    rate, tenor = float(v("base_rate_annual")), int(v("tenor_months"))
    score, comps = resource_score(resource_metrics(s), a)
    income = operating_income(s)
    pmt_req = annuity(request_usd, rate, tenor)
    dscr_req = safe_dscr(income, s.existing_debt_service + pmt_req)
    cap_pmt = max(0.0, income / v("target_dscr") - s.existing_debt_service)
    cap_principal = principal_from_payment(cap_pmt, rate, tenor)
    rev_cap = v("max_revenue_multiple") * s.monthly_revenue
    thin = s.ledger_months < v("thin_file_months")
    limit = max(0.0, min(cap_principal, rev_cap) * (v("thin_file_haircut") if thin else 1.0))
    approved = min(request_usd, limit)

    rules = [
        _rule("R1_ledger_history", s.ledger_months >= v("min_ledger_months"), f">= {v('min_ledger_months')} months", s.ledger_months),
        _rule("R2_positive_operating_income", income > 0, "> 0 per month", round(income, 2)),
        _rule("R3_dscr_at_request", dscr_req >= v("min_dscr"), f">= {v('min_dscr')}", round(dscr_req, 2)),
        _rule("R4_revenue_multiple_cap", request_usd <= rev_cap, f"<= {v('max_revenue_multiple')}x monthly revenue",
              round(request_usd / s.monthly_revenue, 2) if s.monthly_revenue > 0 else None),
    ]
    if not rules[0]["passed"]:
        decision = "REFER"
    elif income <= 0 or approved <= 0:
        decision = "DECLINE"
    elif approved >= request_usd - 1e-6:
        decision = "APPROVE"
    elif approved >= 0.4 * request_usd:
        decision = "APPROVE_REDUCED"
    else:
        decision = "DECLINE"
    final = approved if decision in ("APPROVE", "APPROVE_REDUCED") else 0.0
    return {
        "decision": decision, "requested_usd": round(request_usd, 2), "approved_usd": round(final, 2),
        "indicative_limit_usd": round(limit, 2), "monthly_payment_usd": round(annuity(final, rate, tenor), 2),
        "rate_annual": rate, "tenor_months": tenor, "operating_income_monthly": round(income, 2),
        "dscr_at_request": round(dscr_req, 2),
        "dscr_at_approved": round(safe_dscr(income, s.existing_debt_service + annuity(final, rate, tenor)), 2),
        "thin_file": bool(thin), "resource_score": score, "resource_components": comps,
        "green_programme_eligible": bool(score >= v("green_floor_score")), "rules": rules,
        "rules_failed": [r["id"] for r in rules if not r["passed"]],
    }


def green_scenario(s: SME, request_usd: float, upgrade_key: str, allocation_usd: float,
                   a: dict | None = None, upgrades: dict | None = None) -> dict:
    a = a or DEFAULT_ASSUMPTIONS
    up = (upgrades or UPGRADES)[upgrade_key]
    v = lambda k: a[k]["value"]  # noqa: E731
    frac = float(min(1.0, max(0.0, allocation_usd / up["capex_usd"]))) if up["capex_usd"] > 0 else 0.0

    new_fuel = s.fuel_spend * (1 - up["fuel_savings_pct"] * frac)
    new_waste = s.waste_value * (1 - up["waste_reduction_pct"] * frac)
    s2 = replace(s, fuel_spend=new_fuel, waste_value=new_waste,
                 material_spend=max(0.0, s.material_spend - (s.waste_value - new_waste)),
                 circular_input_share=min(1.0, s.circular_input_share + up["circular_share_gain"] * frac))

    baseline = underwrite(s, request_usd, a)
    score_after, comps_after = resource_score(resource_metrics(s2), a)
    gain = score_after - baseline["resource_score"]
    bps = 0
    for pts, b in v("stepdown_tiers"):
        if gain >= pts:
            bps = b
    new_rate = max(float(v("rate_floor_annual")), float(v("base_rate_annual")) - bps / 10000)
    a2 = copy.deepcopy(a)
    a2["base_rate_annual"]["value"] = new_rate
    total = request_usd + allocation_usd
    after = underwrite(s2, total, a2)                 # after verification: improved ledger + stepped-down rate
    same_total_no_upgrade = underwrite(s, total, a)   # like-for-like control: same total ask, no upgrade

    saving = operating_income(s2) - operating_income(s)
    litres = (s.fuel_spend - new_fuel) * 12 / v("diesel_price_usd_per_litre")
    return {
        "upgrade": up["label"], "allocation_usd": allocation_usd, "funded_share": round(frac, 3),
        "baseline": baseline, "same_total_no_upgrade": same_total_no_upgrade, "after_verified": after,
        "score_gain": round(gain, 1), "stepdown_bps": bps, "new_rate_annual": round(new_rate, 4),
        "monthly_operating_saving_usd": round(saving, 2),
        "payback_months": round(allocation_usd / saving, 1) if saving > 1e-9 else None,
        "diesel_litres_avoided_per_year": round(litres, 1),
        "co2e_avoided_tonnes_per_year": round(litres * v("diesel_co2e_kg_per_litre") / 1000, 3),
        "waste_value_avoided_per_month_usd": round(s.waste_value - new_waste, 2),
        "resource_components_after": comps_after, "milestones": MILESTONES,
        "note": "Scenario with stated assumptions, not a learned causal effect.",
    }


def decision_receipt(s: SME, result: dict, a: dict | None = None, scenario: dict | None = None) -> dict:
    a = a or DEFAULT_ASSUMPTIONS
    core = {"sme": asdict(s), "requested_usd": result["requested_usd"], "engine": ENGINE_VERSION}
    rid = hashlib.sha256(json.dumps(core, sort_keys=True, default=str).encode()).hexdigest()[:16]
    return {
        "receipt_id": rid, "engine_version": ENGINE_VERSION,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "decision": result["decision"], "approved_usd": result["approved_usd"],
        "rules": result["rules"], "rules_failed": result["rules_failed"],
        "key_metrics": {"dscr_at_request": result["dscr_at_request"], "dscr_at_approved": result["dscr_at_approved"],
                        "resource_score": result["resource_score"], "thin_file": result["thin_file"]},
        "protected_attributes_used": [],
        "fairness_note": "Decision uses ledger-derived financial and operating variables only; no gender, age, "
                         "ethnicity or location attributes are inputs.",
        "assumptions": {k: {"value": x["value"], "status": x["status"], "source": x["source"]} for k, x in a.items()},
        "unverified_assumptions": sorted(k for k, x in a.items() if x["status"] == "ILLUSTRATIVE"),
        "synthetic_input": bool(s.synthetic),
        "milestones_before_rate_rebate": MILESTONES if scenario else [],
        "scenario": None if scenario is None else {k: scenario[k] for k in
                    ("upgrade", "allocation_usd", "score_gain", "stepdown_bps", "new_rate_annual", "payback_months",
                     "co2e_avoided_tonnes_per_year")},
    }


# ---------------------------------------------------------------- synthetic SMEs (labelled synthetic everywhere)
SECTOR_PARAMS = {
    "agro_processing": dict(rev_median=7000, rev_sigma=0.55, material=(0.38, 0.52), other=(0.10, 0.20),
                            waste=(2, 18), gen_fuel=(0.06, 0.26)),
    "light_manufacturing": dict(rev_median=9000, rev_sigma=0.55, material=(0.40, 0.55), other=(0.10, 0.18),
                                waste=(2, 24), gen_fuel=(0.05, 0.20)),
    "cold_chain_retail": dict(rev_median=5000, rev_sigma=0.50, material=(0.50, 0.62), other=(0.08, 0.15),
                              waste=(2, 12), gen_fuel=(0.04, 0.16)),
}


def generate_synthetic_smes(n_per_sector: int = 60, seed: int = 42, a: dict | None = None) -> list[SME]:
    """Synthetic profiles. Only the generator-ownership share is a published figure; the ranges are illustrative."""
    a = a or DEFAULT_ASSUMPTIONS
    rng = np.random.default_rng(seed)
    p_gen = a["generator_ownership_share"]["value"]
    out, i = [], 0
    for sector, P in SECTOR_PARAMS.items():
        for _ in range(n_per_sector):
            rev = float(rng.lognormal(np.log(P["rev_median"]), P["rev_sigma"]))
            has_gen = rng.random() < p_gen
            fuel = (rng.uniform(*P["gen_fuel"]) if has_gen else rng.uniform(0.0, 0.03)) * rev
            material = rng.uniform(*P["material"]) * rev
            months = int(rng.choice([4, 6, 9, 12, 18, 24, 36], p=[.08, .14, .16, .20, .18, .14, .10]))
            out.append(SME(
                sme_id=f"SYN-{i:04d}", sector=sector, monthly_revenue=round(rev, 2),
                material_spend=round(material, 2), fuel_spend=round(fuel, 2),
                grid_energy_spend=round(rng.uniform(0.01, 0.05) * rev, 2),
                other_opex=round(rng.uniform(*P["other"]) * rev, 2),
                waste_value=round(float(rng.beta(*P["waste"])) * material, 2),
                circular_input_share=round(float(rng.beta(1.5, 5)), 3),
                existing_debt_service=round(rev * rng.uniform(0.02, 0.08) if rng.random() < 0.4 else 0.0, 2),
                ledger_months=months, digital_payment_share=round(float(rng.beta(2, 3)), 3)))
            i += 1
    return out


def smes_to_frame(smes: list[SME]) -> pd.DataFrame:
    return pd.DataFrame([asdict(s) for s in smes])
