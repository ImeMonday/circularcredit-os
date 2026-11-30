import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.sme_engine import (SME, annuity, decision_receipt, generate_synthetic_smes, green_scenario,  # noqa: E402
                            principal_from_payment, underwrite)


def sample(**kw):
    base = dict(sme_id="T-1", sector="agro_processing", monthly_revenue=8000, material_spend=3400, fuel_spend=1600,
                grid_energy_spend=250, other_opex=1100, waste_value=520, circular_input_share=0.05,
                existing_debt_service=0, ledger_months=18, digital_payment_share=0.4)
    base.update(kw)
    return SME(**base)


def test_annuity_roundtrip():
    pmt = annuity(10000, 0.2, 24)
    assert abs(principal_from_payment(pmt, 0.2, 24) - 10000) < 1e-6


def test_approved_amount_respects_dscr_policy():
    r = underwrite(sample(), 6000)
    if r["decision"] in ("APPROVE", "APPROVE_REDUCED"):
        assert r["dscr_at_approved"] >= 1.2


def test_negative_income_is_declined():
    r = underwrite(sample(material_spend=7000, fuel_spend=1500), 3000)
    assert r["decision"] == "DECLINE" and r["approved_usd"] == 0


def test_short_ledger_is_referred():
    assert underwrite(sample(ledger_months=3), 3000)["decision"] == "REFER"


def test_green_upgrade_improves_score_and_income():
    res = green_scenario(sample(), 4000, "solar_cold_storage", 12000)
    assert res["after_verified"]["resource_score"] > res["baseline"]["resource_score"]
    assert res["monthly_operating_saving_usd"] > 0
    assert res["co2e_avoided_tonnes_per_year"] > 0
    assert res["stepdown_bps"] >= 0 and res["new_rate_annual"] <= res["baseline"]["rate_annual"]


def test_receipt_is_deterministic_and_flags_unverified_assumptions():
    s = sample()
    r = underwrite(s, 5000)
    a, b = decision_receipt(s, r), decision_receipt(s, r)
    assert a["receipt_id"] == b["receipt_id"]
    assert a["protected_attributes_used"] == []
    assert "diesel_price_usd_per_litre" in a["unverified_assumptions"]
    assert a["synthetic_input"] is True


def test_synthetic_generator_is_seeded_and_labelled():
    x, y = generate_synthetic_smes(5, seed=1), generate_synthetic_smes(5, seed=1)
    assert [s.monthly_revenue for s in x] == [s.monthly_revenue for s in y]
    assert all(s.synthetic for s in x) and len(x) == 15
    assert replace(x[0], synthetic=False).synthetic is False
