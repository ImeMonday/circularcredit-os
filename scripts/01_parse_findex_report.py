"""Step 1: parse Table B.1 (economy-level Findex 2025 indicators) out of the Findex report PDF.

Why: the PDF is the report, not the microdata. Appendix B, Table B.1 lists, for ~140 economies
(adults %, 2024): has an account, made/received a digital payment, saved formally, borrowed formally,
owns a mobile phone, used the internet in the past 3 months. Blank cells (mostly high-income
economies) become NaN.

Usage:  python scripts/01_parse_findex_report.py [path/to/report.pdf]
Output: data/processed/findex2025_economy.csv
Needs:  pip install pdfplumber
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
COLS = ["has_account", "digital_payment", "saved_formally", "borrowed_formally", "mobile_phone", "internet_use"]
NUM = re.compile(r"^\d{1,3}$")
TITLE = "Financial account and mobile phone ownership and use"


def table_pages(pdf):
    """Pages holding Table B.1 (searched from the back of the book, where Appendix B sits)."""
    hits = []
    for i in range(len(pdf.pages) - 1, len(pdf.pages) // 2, -1):
        t = pdf.pages[i].extract_text() or ""
        if TITLE in t and "Economy" in t:
            hits.append(i)
    return sorted(hits)


def parse_page(page, size_cut=6.5):
    # drop footnote superscripts (tiny font) so "Australiaa" -> "Australia"
    page = page.filter(lambda o: o.get("object_type") != "char" or o.get("size", 10) > size_cut)
    words = page.extract_words(keep_blank_chars=False)
    header = [w for w in words if w["text"] == "Economy"]
    if not header:
        return []
    top0 = header[0]["bottom"] + 2
    stop = [w["top"] for w in words
            if w["top"] > top0 and re.search(r"continued|reproducib|Note|Source", w["text"], re.I)]
    top1 = min(stop) if stop else 1e9
    body = [w for w in words if top0 <= w["top"] < top1]
    nums = [w for w in body if NUM.match(w["text"]) and w["x1"] > 150]
    if not nums:
        return []

    # column centres from the right edges of numeric tokens (the columns are right-aligned)
    xs = sorted(w["x1"] for w in nums)
    groups, cur = [], [xs[0]]
    for x in xs[1:]:
        if x - cur[-1] > 20:
            groups.append(cur)
            cur = [x]
        else:
            cur.append(x)
    groups.append(cur)
    centres = [float(np.mean(g)) for g in groups]
    if len(centres) != 6:
        raise RuntimeError(f"Expected 6 numeric columns, found {len(centres)} (centres={centres})")

    # group words into visual rows
    rows, cur_row, last_top = [], [], None
    for w in sorted(body, key=lambda w: (round(w["top"]), w["x0"])):
        if last_top is None or abs(w["top"] - last_top) <= 3:
            cur_row.append(w)
        else:
            rows.append(cur_row)
            cur_row = [w]
        last_top = w["top"]
    if cur_row:
        rows.append(cur_row)

    out = []
    for r in rows:
        name = " ".join(w["text"] for w in sorted(r, key=lambda w: w["x0"]) if w["x1"] <= 150).strip()
        vals = {c: np.nan for c in COLS}
        n_num = 0
        for w in r:
            if NUM.match(w["text"]) and w["x1"] > 150:
                j = int(np.argmin([abs(w["x1"] - c) for c in centres]))
                vals[COLS[j]] = float(w["text"])
                n_num += 1
        if n_num == 0 and name and out:
            out[-1]["economy"] += " " + name  # wrapped name, e.g. "Bosnia and" + "Herzegovina"
        elif n_num > 0 and name:
            out.append({"economy": name, **vals})
    return out


def main(pdf_path):
    if pdf_path is None:
        raise SystemExit("Pass the Findex report PDF path, or put it in data/raw/findex/")
    with pdfplumber.open(pdf_path) as pdf:
        pages = table_pages(pdf)
        if not pages:
            raise SystemExit("Could not find Table B.1; check this is the Findex 2025 report PDF.")
        rows = []
        for i in pages:
            rows += parse_page(pdf.pages[i])
    df = pd.DataFrame(rows).drop_duplicates("economy").reset_index(drop=True)
    df["limited_indicators"] = df["digital_payment"].isna()
    vals = df[COLS].to_numpy(dtype=float)
    vals = vals[~np.isnan(vals)]
    assert ((vals >= 0) & (vals <= 100)).all(), "Found values outside 0-100"
    out = ROOT / "data/processed/findex2025_economy.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"{len(df)} economies parsed from PDF pages {pages} -> {out}")
    print(df[df.economy.str.contains("Nigeria|Kenya|Ghana", regex=True)].to_string(index=False))


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    if arg is None:
        found = sorted((ROOT / "data/raw/findex").glob("*.pdf"))
        arg = str(found[0]) if found else None
    main(arg)
