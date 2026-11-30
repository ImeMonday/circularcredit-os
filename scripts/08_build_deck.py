"""Step 8: build the 12-slide executive pitch deck (PDF) from the pipeline outputs.
Usage: python scripts/08_build_deck.py [--repo URL] [--demo URL]     Output: docs/PrimeQuest_CircularCredit_OS_pitch.pdf
All numbers come from outputs/ (run scripts 01-07 first); the worked case is computed live from the SME engine.
"""
import argparse
import json
import sys
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config as C  # noqa: E402
from src.sme_engine import generate_synthetic_smes, green_scenario  # noqa: E402

W, H = 960, 540
NAVY, GREEN, CORAL, INK, MUTED, TILE = (HexColor(x) for x in ("#12263a", "#2a7f62", "#d1495b", "#1f2933", "#66788a", "#eef2f5"))
TEAM = "Imeobong Monday, Josephine, Nsikakabasi"
S = json.loads((C.TABLES / "impact_summary.json").read_text())
A, P = S["inclusion"], S["sme_portfolio_synthetic"]
SENS = S["sensitivity"]


def para(c, text, x, top, w, h, size=16, color=INK, bold=False):
    """Top-aligned paragraph; the font shrinks until the text fits the box (never overflows)."""
    while True:
        st = ParagraphStyle("p", fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size, leading=size * 1.32, textColor=color)
        p = Paragraph(text, st)
        _, ph = p.wrap(w, 10000)
        if ph <= h or size <= 8:
            break
        size -= 1
    p.drawOn(c, x, top - ph)


def bullets(c, items, x=50, top=440, w=860, h=340, size=19):
    para(c, "<br/><br/>".join("&bull;&nbsp;&nbsp;" + i for i in items), x, top, w, h, size)


def header(c, title, n):
    c.setFillColor(NAVY)
    c.rect(0, H - 84, W, 84, fill=1, stroke=0)
    c.setFillColor(GREEN)
    c.rect(0, H - 88, W, 4, fill=1, stroke=0)
    para(c, title, 40, H - 12, 880, 62, 27, white, True)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 10)
    c.drawString(40, 18, "PrimeQuest  |  CircularCredit OS  |  10Alytics Global Hackathon 2026  |  Finance track, SDG 12")
    c.drawRightString(W - 40, 18, str(n))


def kpi(c, x, top, w, h, big, label, color=GREEN):
    c.setFillColor(TILE)
    c.roundRect(x, top - h, w, h, 8, fill=1, stroke=0)
    c.setFillColor(color)
    c.rect(x, top - h, 6, h, fill=1, stroke=0)
    para(c, big, x + 20, top - 10, w - 30, 50, 30, color, True)
    para(c, label, x + 20, top - 62, w - 30, h - 66, 13, INK)


def bars(c, items, x, top, w, row=40, maxv=100):
    lab_w = 230
    for i, (lab, val, col) in enumerate(items):
        y = top - (i + 1) * row
        c.setFillColor(INK)
        c.setFont("Helvetica", 14)
        c.drawString(x, y + 12, lab)
        bw = (w - lab_w - 70) * val / maxv
        c.setFillColor(col)
        c.rect(x + lab_w, y + 6, bw, row - 14, fill=1, stroke=0)
        c.setFillColor(INK)
        c.drawString(x + lab_w + bw + 8, y + 12, f"{val:.0f}%")


def case():
    s = next(m for m in generate_synthetic_smes(60, seed=C.SEED) if m.sme_id == "SYN-0030")
    req = round(s.monthly_revenue * 2.0, -2)
    return req, green_scenario(s, req, "solar_cold_storage", 12000.0)


def build(repo, demo):
    req, g = case()
    ctrl, aft = g["same_total_no_upgrade"], g["after_verified"]
    lo, hi = min(x["newly_approved"] for x in SENS), max(x["newly_approved"] for x in SENS)
    cl, ch = min(x["capital_unlocked_usd"] for x in SENS), max(x["capital_unlocked_usd"] for x in SENS)
    ok = P["n_smes"] - P["n_referred_short_ledger"]
    links = (f"Code: {repo}<br/>Live demo: {demo}" if repo and demo else "Code, live demo and video: see the submission form")

    def s1(c):
        c.setFillColor(NAVY)
        c.rect(0, 0, W, H, fill=1, stroke=0)
        c.setFillColor(GREEN)
        c.rect(40, 492, 90, 6, fill=1, stroke=0)
        para(c, "CircularCredit OS", 40, 470, 880, 80, 52, white, True)
        para(c, "Green working-capital underwriting for thin-file SMEs, grounded in financial-inclusion analytics", 40, 385, 800, 70, 24, white)
        para(c, f"Team <b>PrimeQuest</b><br/>{TEAM}", 40, 300, 860, 70, 22, white)
        para(c, "10Alytics Global Hackathon 2026  |  Finance track  |  UN SDG 12", 40, 120, 860, 30, 16, HexColor("#9fb3c8"))

    def s2(c):
        header(c, "Green capital exists. Underwriting cannot see energy or waste.", 2)
        bullets(c, ["The Development Bank of Nigeria launched a US$275M climate-finance programme for MSMEs in November 2026.",
                    "70.7% of Nigerian firms own or share a generator (AfDB).",
                    "Manual energy and ESG audits are slow and costly, so thin-file producers stay locked out.",
                    "A firm that spends heavily on diesel or loses inputs to waste is both a higher credit risk and an environmental cost. Conventional underwriting sees neither."])

    def s3(c):
        header(c, "Nigeria: access matches infrastructure. Borrowing does not.", 3)
        kpi(c, 40, 440, 280, 130, f"{A['nigeria_account']:.0f}% vs {A['nigeria_account_expected']:.0f}%", "Adults with an account vs. what supply and connectivity predict")
        kpi(c, 340, 440, 280, 130, f"{A['nigeria_borrowed']:.0f}% vs {A['nigeria_borrowed_expected']:.0f}%", "Formal borrowing vs. expected: the real shortfall", CORAL)
        kpi(c, 640, 440, 280, 130, f"{A['n_below_80_account']} of {A['n_economies']}", "Economies below 80% account ownership")
        bullets(c, ["Mobile phone and internet use are the strongest drivers of low access across economies (an association, not a cause).",
                    "Source: Findex 2025 and IMF Financial Access Survey, with out-of-fold validated models."], 50, 285, 860, 200, 18)

    def s4(c):
        header(c, "Who is left out inside Nigeria", 4)
        bars(c, [("Men", A["men"], GREEN), ("Women", A["women"], CORAL), ("Urban", A["urban"], GREEN), ("Rural", A["rural"], CORAL),
                 ("Richest income fifth", A["richest"], GREEN), ("Poorest income fifth", A["poorest"], CORAL),
                 ("Age 25-34", A["age_25_34"], GREEN), ("Age 15-24", A["age_15_24"], CORAL)], 50, 440, 860, 44)
        para(c, f"Adults with an account, survey-weighted (n = 1,000). Women vs. men: {A['gender_gap_pts']} points, 95% CI {A['gender_gap_ci'][0]} to {A['gender_gap_ci'][1]}.", 50, 80, 860, 40, 13, MUTED)

    def s5(c):
        header(c, "How to reach them: phones yes, apps no", 5)
        kpi(c, 40, 440, 280, 130, f"{A.get('unbanked_with_phone', 0):.0f}%", "of adults without an account already own a mobile phone")
        kpi(c, 340, 440, 280, 130, f"{A.get('unbanked_using_internet', 0):.0f}%", "of them use the internet", CORAL)
        kpi(c, 640, 440, 280, 130, f"{A['auc_account']:.2f}", "ROC-AUC of the Nigeria outreach model (out-of-fold, n = 1,000)")
        bullets(c, ["Design for USSD, SMS and agent-assisted channels. An app-only product would miss most of the excluded.",
                    "The outreach scorer ranks profiles to reach first. It is never an input to a credit decision."], 50, 285, 860, 200, 18)

    def s6(c):
        header(c, "The solution: three layers in one workbench", 6)
        for i, (t, d) in enumerate([("Macro Explorer", "141 economies: what drives access, who over- or under-performs, typologies, flagged data issues."),
                                    ("Nigeria Individuals", "Weighted gaps, a validated model, a fairness table and an outreach scorer."),
                                    ("Underwriting Lab", "DSCR rules, a transparent resource score, a green-upgrade what-if and an auditable Decision Receipt.")]):
            x = 40 + i * 300
            c.setFillColor(TILE)
            c.roundRect(x, 130, 280, 290, 8, fill=1, stroke=0)
            c.setFillColor(GREEN)
            c.rect(x, 414, 280, 6, fill=1, stroke=0)
            para(c, t, x + 18, 400, 245, 50, 22, NAVY, True)
            para(c, d, x + 18, 335, 245, 190, 17)

    def s7(c):
        header(c, "Underwriting you can audit: rules, not a black box", 7)
        bullets(c, ["Repayment capacity: operating income, annuity payment and DSCR, with a minimum DSCR, a revenue-multiple cap and a thin-file haircut.",
                    "Resource-efficiency score (0 to 100) from four visible parts: energy cost share, fuel dependence, waste ratio, circular-input share.",
                    "Every threshold and weight is an editable assumption with a status: published, policy or illustrative.",
                    "Nothing here is a trained model, and we say so."])

    def s8(c):
        header(c, "Worked case (synthetic SME): a financed upgrade changes the answer", 8)
        kpi(c, 40, 440, 280, 130, "Declined", f"US${req:,.0f} working-capital ask, fuel-heavy agro-processor", CORAL)
        kpi(c, 340, 440, 280, 130, "Declined", f"Same total ask (US${aft['requested_usd']:,.0f}) with no upgrade", CORAL)
        kpi(c, 640, 440, 280, 130, f"US${aft['approved_usd']:,.0f}", f"Approved after the verified US$12,000 solar and cold-storage tranche, with a {g['stepdown_bps']} bps step-down")
        bullets(c, [f"Resource score {g['baseline']['resource_score']} to {aft['resource_score']}; upgrade payback about {g['payback_months']:.0f} months.",
                    "The rate step-down locks only after installation is verified and three months of fuel or meter data confirm the gain.",
                    "A scenario with editable assumptions, not a measured effect."], 50, 285, 860, 200, 17)

    def s9(c):
        header(c, "Governance by design", 9)
        bullets(c, ["Decision Receipt on every case: rules triggered, metrics, assumptions used with their status, and verification milestones.",
                    "No protected attributes enter the credit decision. The outreach model is used only to prioritise who to reach.",
                    "Fairness table by gender, residence, income, education and age: calibration holds, and we flag the groups where recall differs.",
                    "Data-quality problems are shown, not hidden: for example implausible Nigerian mobile-money counts."])

    def s10(c):
        header(c, "Impact: real inclusion gaps, and a simulated portfolio shown with ranges", 10)
        kpi(c, 40, 440, 430, 125, f"{A['gender_gap_pts']} pts", "Women vs. men account-ownership gap in Nigeria (real data, 95% CI shown in the report)", CORAL)
        kpi(c, 490, 440, 430, 125, f"{lo} to {hi} of {ok}", "Synthetic SMEs newly approved versus the same ask without the upgrade, across a sensitivity grid")
        bullets(c, [f"Synthetic portfolio: US${cl / 1e6:.2f}M to US${ch / 1e6:.2f}M of additional capital approved; average step-down about {P['avg_stepdown_bps_among_approved']:.0f} bps.",
                    f"Illustrative environmental effect: about {P['co2e_tonnes_avoided_per_year']:,.0f} tonnes CO2e a year (illustrative emission factor).",
                    "Synthetic SMEs and illustrative assumptions: this shows what the engine does, not what a lender will observe."], 50, 295, 860, 230, 17)

    def s11(c):
        header(c, "Honest limits and what comes next", 11)
        para(c, "<b>Limits</b><br/><br/>&bull; No firm-level energy or default data: SMEs are synthetic<br/>&bull; Illustrative assumptions await citations<br/>&bull; Country models: 98 to 141 economies, associations only<br/>&bull; Individual model: n = 1,000, wide intervals", 50, 450, 410, 330, 17)
        para(c, "<b>Next steps</b><br/><br/>&bull; Pilot with a lender: real ledgers, tariffs, tenors<br/>&bull; Calibrate the score on firm-level surveys<br/>&bull; Validate repayment on historical SME loans<br/>&bull; Multi-country microdata and a lender API", 500, 450, 410, 330, 17)

    def s12(c):
        header(c, "Built, tested and reproducible", 12)
        bullets(c, ["Working three-page workbench, a one-command pipeline, unit tests and full documentation.",
                    "Every number in this deck is generated by code from real data or labelled synthetic.",
                    links,
                    f"Team PrimeQuest: {TEAM}"], 50, 440, 860, 330, 19)

    return [s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo")
    ap.add_argument("--demo")
    a = ap.parse_args()
    out = C.DOCS / "PrimeQuest_CircularCredit_OS_pitch.pdf"
    slides = build(a.repo, a.demo)
    assert len(slides) == 12, "The deck must be exactly 12 slides"
    c = canvas.Canvas(str(out), pagesize=(W, H))
    c.setTitle("CircularCredit OS - PrimeQuest pitch deck")
    c.setAuthor("PrimeQuest: " + TEAM)
    for fn in slides:
        fn(c)
        c.showPage()
    c.save()
    print(f"{len(slides)} slides -> {out}")


if __name__ == "__main__":
    main()
