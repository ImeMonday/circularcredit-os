"""Run the whole pipeline and report PASS / FAIL / SKIP for every step.   Usage:  python run_all.py"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
has_pdf = any((RAW / "findex").glob("*.pdf"))
has_micro = any((RAW / "findex").glob("*.csv")) or any((RAW / "findex").glob("*.zip"))
has_fas = any((RAW / "fas").glob("*.csv"))


def ready(*files):
    return lambda: all((ROOT / f).exists() for f in files)


NEEDS_ALL = ready("outputs/tables/macro_country_table.csv", "outputs/tables/nga_access_gaps.csv", "outputs/metrics/nga_individual_metrics.json")
STEPS = [  # (label, command, runs-if, expected output)
    ("01 parse Findex report table", ["scripts/01_parse_findex_report.py"], has_pdf, "data/processed/findex2025_economy.csv"),
    ("02 build macro table (Findex + FAS)", ["scripts/02_build_macro_table.py"], has_fas, "data/processed/macro_table.csv"),
    ("03 train country models", ["scripts/03_train_country_models.py"], has_fas, "outputs/metrics/summary.csv"),
    ("04 typologies and Nigeria snapshot", ["scripts/04_cluster_and_gaps.py"], has_fas, "outputs/tables/macro_country_table.csv"),
    ("05 synthetic SMEs + assumptions", ["scripts/05_generate_synthetic_smes.py"], True, "data/processed/synthetic_smes.csv"),
    ("06 Nigeria individual models", ["scripts/06_nigeria_individual_model.py"], has_micro, "outputs/metrics/nga_individual_metrics.json"),
    ("07 impact assessment", ["scripts/07_impact_assessment.py"], NEEDS_ALL, "outputs/tables/impact_summary.json"),
    ("08 pitch deck (12-slide PDF)", ["scripts/08_build_deck.py"], ready("outputs/tables/impact_summary.json"), "docs/PrimeQuest_CircularCredit_OS_pitch.pdf"),
    ("09 proposal, data dictionary, video script", ["scripts/09_build_docs.py"], ready("outputs/tables/impact_summary.json"), "docs/proposal.md"),
    ("tests (SME engine)", ["-m", "pytest", "-q", "tests"], True, None),
]
results = []
for label, cmd, ok_to_run, expected in STEPS:
    if not (ok_to_run() if callable(ok_to_run) else ok_to_run):
        results.append((label, "SKIP", "input or earlier output missing")); continue
    t0 = time.time()
    r = subprocess.run([sys.executable, *cmd], cwd=ROOT, capture_output=True, text=True)
    out_ok = expected is None or (ROOT / expected).exists()
    if r.returncode == 0 and out_ok:
        results.append((label, "PASS", f"{time.time() - t0:.0f}s"))
    else:
        tail = "\n".join((r.stderr or r.stdout).strip().splitlines()[-8:])
        results.append((label, "FAIL", ""))
        print(f"--- {label} FAILED ---\n{tail}\n")
print("\n=== SUMMARY ===")
for label, status, note in results:
    print(f"{status:5} {label:44} {note}")
bad = [r for r in results if r[1] == "FAIL"]
print("\nAll good. Next:  streamlit run app/streamlit_app.py" if not bad else
      f"\n{len(bad)} step(s) failed. Copy the error text above and send it to me.")
sys.exit(1 if bad else 0)
