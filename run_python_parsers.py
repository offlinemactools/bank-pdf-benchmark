#!/usr/bin/env python3
"""
Fair Open-Source Python PDF Parser Benchmark on 50 Synthetic Multi-Page Bank Statements.

Evaluates 3 widely used Python libraries (using standard table-first + layout-text fallback):
  1. pypdf (text extraction + multi-locale regex baseline)
  2. pdfplumber (extract_tables() + layout-text fallback)
  3. PyMuPDF / pymupdf (find_tables() + sorted layout-text fallback)

Scoring matches exact penny-accurate ground truth:
  - date_amt_exact: exact ISO date + exact signed cent amount
  - sign_inverted: exact ISO date + exact abs(amount), opposite sign
  - dropped_rows: ground-truth rows not matched
  - phantom_rows: extra extracted rows (e.g. BALANCE BROUGHT FORWARD, summary totals)
  - reconciled_exact: statement sum matches opening/closing truth to $0.00
  - silent_corruption: extracted >=1 row without raising an error, yet fails balance reconciliation
"""

import json
import re
import time
from datetime import datetime
from pathlib import Path

import pdfplumber
import pymupdf
from pypdf import PdfReader


MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

# Match common date formats at line start
RE_DATE_US = re.compile(r"^(\d{2})/(\d{2})/(\d{4})\b")
RE_DATE_DE = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4})\b")
RE_DATE_UK = re.compile(r"^(\d{2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{4})\b", re.I)
RE_DATE_MD = re.compile(r"^(\d{2})/(\d{2})\b")

# Match amounts: US/UK (1,234.56), EU DE (1.234,56 S/H), FR (1 234,56), parens ((123.45)), signed (-123.45)
RE_AMT = re.compile(
    r"(?<!\d)"
    r"(\(?[+-]?[$£€]?\s*(?:\d{1,3}(?:[,\. ]\d{3})+|\d+)(?:[.,]\d{2})\)?(?:\s*[SH])?)"
    r"(?!\d)"
)


def parse_date_token(line: str, default_year: int, period_start: str, period_end: str) -> tuple[str | None, str]:
    s = line.strip()
    m = RE_DATE_US.match(s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # Disambiguate MM/DD vs DD/MM using statement period
        ps = datetime.fromisoformat(period_start).date()
        pe = datetime.fromisoformat(period_end).date()
        cand_us = cand_eu = None
        try:
            cand_us = datetime(y, a, b).date()
        except ValueError:
            pass
        try:
            cand_eu = datetime(y, b, a).date()
        except ValueError:
            pass
        if cand_us and ps <= cand_us <= pe and not (cand_eu and ps <= cand_eu <= pe):
            return cand_us.isoformat(), s[m.end():].strip()
        if cand_eu and ps <= cand_eu <= pe and not (cand_us and ps <= cand_us <= pe):
            return cand_eu.isoformat(), s[m.end():].strip()
        if cand_us:
            return cand_us.isoformat(), s[m.end():].strip()
        if cand_eu:
            return cand_eu.isoformat(), s[m.end():].strip()
    m = RE_DATE_DE.match(s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return datetime(y, mo, d).date().isoformat(), s[m.end():].strip()
        except ValueError:
            pass
    m = RE_DATE_UK.match(s)
    if m:
        d, mon, y = int(m.group(1)), MONTHS[m.group(2).lower()], int(m.group(3))
        try:
            return datetime(y, mon, d).date().isoformat(), s[m.end():].strip()
        except ValueError:
            pass
    m = RE_DATE_MD.match(s)
    if m:
        mo, d = int(m.group(1)), int(m.group(2))
        try:
            return datetime(default_year, mo, d).date().isoformat(), s[m.end():].strip()
        except ValueError:
            pass
    return None, s


def parse_amount_cents(tok: str) -> int | None:
    t = tok.strip()
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg = True
        t = t[1:-1].strip()
    sh = None
    if t.endswith(" S"):
        sh = "S"
        t = t[:-2].strip()
    elif t.endswith(" H"):
        sh = "H"
        t = t[:-2].strip()
    t = t.replace("$", "").replace("£", "").replace("€", "").strip()
    if t.startswith("-"):
        neg = True
        t = t[1:].strip()
    elif t.startswith("+"):
        t = t[1:].strip()
    # Must have decimal separator with 2 digits
    if re.search(r",\d{2}$", t):
        t = t.replace(".", "").replace(" ", "").replace(",", ".")
    elif re.search(r"\.\d{2}$", t):
        t = t.replace(",", "").replace(" ", "")
    else:
        return None
    try:
        cents = round(float(t) * 100)
    except ValueError:
        return None
    if sh == "S":
        return -abs(cents)
    if sh == "H":
        return abs(cents)
    return -abs(cents) if neg else abs(cents)


def extract_lines_generic(text: str, period_start: str, period_end: str) -> list[dict]:
    """Generic multi-locale line-based parser (typical developer Python script)."""
    default_year = int(period_start[:4])
    rows = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        if any(skip in low for skip in [
            "beginning balance", "ending balance", "previous balance", "new balance",
            "opening balance", "closing balance", "alter kontostand", "neuer kontostand",
            "solde precedent", "nouveau solde", "statement period", "zeitraum",
            "deposits & credits", "withdrawals & debits", "payments & credits", "purchases & charges",
        ]):
            continue
        iso, rest = parse_date_token(line, default_year, period_start, period_end)
        if not iso:
            continue
        # Strip optional second date (post date / value date)
        _, rest2 = parse_date_token(rest, default_year, period_start, period_end)
        if rest2 != rest:
            rest = rest2
        amts = [m.group(1) for m in RE_AMT.finditer(rest)]
        parsed = [parse_amount_cents(a) for a in amts]
        parsed = [a for a in parsed if a is not None]
        if not parsed:
            continue
        # Typical heuristic: if 2+ numbers at end of line, first is amount, last is running balance
        amt = parsed[-2] if len(parsed) >= 2 else parsed[-1]
        desc = RE_AMT.sub("", rest).strip()
        rows.append({"date": iso, "description": desc, "amount": amt})
    return rows


def extract_pypdf(pdf_path: Path, truth: dict) -> list[dict]:
    reader = PdfReader(str(pdf_path))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    return extract_lines_generic(text, truth["periodStart"], truth["periodEnd"])


def extract_pdfplumber(pdf_path: Path, truth: dict) -> list[dict]:
    rows = []
    default_year = int(truth["periodStart"][:4])
    with pdfplumber.open(str(pdf_path)) as pdf:
        # First try pdfplumber's standard extract_tables()
        table_rows = []
        for page in pdf.pages:
            for tbl in (page.extract_tables() or []):
                for r in tbl:
                    cells = [(c or "").strip() for c in r]
                    if not cells or not cells[0]:
                        continue
                    iso, _ = parse_date_token(cells[0], default_year, truth["periodStart"], truth["periodEnd"])
                    if not iso:
                        continue
                    nums = [parse_amount_cents(c) for c in cells[1:] if c]
                    nums = [n for n in nums if n is not None]
                    if nums:
                        table_rows.append({"date": iso, "description": " ".join(cells[1:-1]), "amount": nums[0]})
        if table_rows:
            return table_rows
        # Fallback to pdfplumber layout-preserved text
        text = "\n".join((p.extract_text(layout=True) or "") for p in pdf.pages)
        rows = extract_lines_generic(text, truth["periodStart"], truth["periodEnd"])
    return rows


def extract_pymupdf(pdf_path: Path, truth: dict) -> list[dict]:
    default_year = int(truth["periodStart"][:4])
    doc = pymupdf.open(str(pdf_path))
    table_rows = []
    for page in doc:
        try:
            tabs = page.find_tables()
            for tab in tabs.tables:
                for r in tab.extract():
                    cells = [(c or "").strip() for c in r]
                    if not cells or not cells[0]:
                        continue
                    iso, _ = parse_date_token(cells[0], default_year, truth["periodStart"], truth["periodEnd"])
                    if not iso:
                        continue
                    nums = [parse_amount_cents(c) for c in cells[1:] if c]
                    nums = [n for n in nums if n is not None]
                    if nums:
                        table_rows.append({"date": iso, "description": " ".join(cells[1:-1]), "amount": nums[0]})
        except Exception:
            pass
    if table_rows:
        doc.close()
        return table_rows
    text = "\n".join(page.get_text("text", sort=True) for page in doc)
    doc.close()
    return extract_lines_generic(text, truth["periodStart"], truth["periodEnd"])


def score_statement(extracted: list[dict], truth: dict) -> dict:
    used = set()
    exact_date_amt = 0
    sign_inverted = 0

    for tt in truth["transactions"]:
        hit = None
        for i, ex in enumerate(extracted):
            if i in used:
                continue
            if ex.get("date") == tt["date"] and ex.get("amount") == tt["amount"]:
                hit = i
                break
        if hit is not None:
            used.add(hit)
            exact_date_amt += 1

    # Check remaining unmatched for sign inversions (same date, exact opposite sign)
    unmatched_truth = []
    used_copy = set(used)
    for tt in truth["transactions"]:
        # Re-run cleanly: track matched truth indices
        pass

    # Clean 2-pass matching
    matched_t = set()
    matched_e = set()
    for ti, tt in enumerate(truth["transactions"]):
        for ei, ex in enumerate(extracted):
            if ei in matched_e:
                continue
            if ex.get("date") == tt["date"] and ex.get("amount") == tt["amount"]:
                matched_t.add(ti)
                matched_e.add(ei)
                break

    inv_t = set()
    inv_e = set()
    for ti, tt in enumerate(truth["transactions"]):
        if ti in matched_t:
            continue
        for ei, ex in enumerate(extracted):
            if ei in matched_e or ei in inv_e:
                continue
            if ex.get("date") == tt["date"] and ex.get("amount") == -tt["amount"] and tt["amount"] != 0:
                inv_t.add(ti)
                inv_e.add(ei)
                break

    n_truth = len(truth["transactions"])
    exact = len(matched_t)
    inverted = len(inv_t)
    dropped = n_truth - exact - inverted
    phantom = len(extracted) - exact - inverted

    # Mathematical balance reconciliation
    ex_sum = sum(int(e.get("amount", 0)) for e in extracted)
    expected_sum = (truth["closing"] - truth["opening"]) if truth["balanceDirection"] == 1 else (truth["opening"] - truth["closing"])
    reconciles = (len(extracted) > 0) and (ex_sum == expected_sum) and (exact == n_truth) and (phantom == 0)
    sum_only_reconciles = (len(extracted) > 0) and (ex_sum == expected_sum)
    silent_corruption = (len(extracted) > 0) and (not sum_only_reconciles)

    return {
        "file": truth["file"],
        "family": truth["family"],
        "scanned": truth["scanned"],
        "truth_rows": n_truth,
        "extracted_rows": len(extracted),
        "exact_date_amt": exact,
        "sign_inverted": inverted,
        "dropped_rows": dropped,
        "phantom_rows": phantom,
        "reconciles_exact": reconciles,
        "sum_reconciles": sum_only_reconciles,
        "silent_corruption": silent_corruption,
        "balance_diff_cents": ex_sum - expected_sum,
    }


def main():
    root = Path(__file__).resolve().parent
    pdf_dir = root / "corpus" / "pdfs"
    truth_dir = pdf_dir / "truth"
    out_dir = root / "results"
    out_dir.mkdir(exist_ok=True)

    truth_files = sorted(truth_dir.glob("*.json"))
    truths = [json.loads(p.read_text(encoding="utf-8")) for p in truth_files]

    engines = [
        ("pypdf_7.4", extract_pypdf),
        ("pdfplumber_0.11", extract_pdfplumber),
        ("pymupdf_2.3", extract_pymupdf),
    ]

    summary = {}
    for name, fn in engines:
        t0 = time.perf_counter()
        docs = []
        for tr in truths:
            pdf_path = pdf_dir / tr["file"]
            ex = fn(pdf_path, tr)
            docs.append(score_statement(ex, tr))
        elapsed = time.perf_counter() - t0

        tot_truth = sum(d["truth_rows"] for d in docs)
        tot_exact = sum(d["exact_date_amt"] for d in docs)
        tot_inv = sum(d["sign_inverted"] for d in docs)
        tot_drop = sum(d["dropped_rows"] for d in docs)
        tot_phant = sum(d["phantom_rows"] for d in docs)
        rec_docs = sum(1 for d in docs if d["reconciles_exact"])
        sum_rec = sum(1 for d in docs if d["sum_reconciles"])
        silent_docs = sum(1 for d in docs if d["silent_corruption"])
        zero_docs = sum(1 for d in docs if d["extracted_rows"] == 0)

        by_fam = {}
        for d in docs:
            f = d["family"]
            by_fam.setdefault(f, {"pdfs": 0, "reconciled": 0, "truth": 0, "exact": 0, "inverted": 0, "dropped": 0, "phantom": 0})
            by_fam[f]["pdfs"] += 1
            by_fam[f]["reconciled"] += int(d["reconciles_exact"])
            by_fam[f]["truth"] += d["truth_rows"]
            by_fam[f]["exact"] += d["exact_date_amt"]
            by_fam[f]["inverted"] += d["sign_inverted"]
            by_fam[f]["dropped"] += d["dropped_rows"]
            by_fam[f]["phantom"] += d["phantom_rows"]

        summary[name] = {
            "engine": name,
            "elapsed_sec": round(elapsed, 2),
            "ms_per_pdf": round(elapsed * 1000 / len(docs), 1),
            "total_pdfs": len(docs),
            "total_truth_rows": tot_truth,
            "exact_date_amt_rows": tot_exact,
            "exact_row_pct": round(tot_exact / tot_truth * 100, 2),
            "sign_inverted_rows": tot_inv,
            "dropped_rows": tot_drop,
            "phantom_rows": tot_phant,
            "perfect_reconciled_pdfs": rec_docs,
            "sum_reconciled_pdfs": sum_rec,
            "silent_corruption_pdfs": silent_docs,
            "zero_output_pdfs": zero_docs,
            "by_family": by_fam,
            "per_doc": docs,
        }
        print(
            f"{name:18s} | exact={tot_exact:4d}/{tot_truth} ({tot_exact/tot_truth*100:5.1f}%) "
            f"| inv={tot_inv:4d} drop={tot_drop:4d} phant={tot_phant:3d} "
            f"| perfect_pdfs={rec_docs:2d}/50 silent_corrupt={silent_docs:2d}/50 zero={zero_docs:2d} | {elapsed:.2f}s"
        )

    (out_dir / "python_parsers.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
