#!/usr/bin/env python3
"""
Local LLM Bank Statement Extraction Benchmark (Ollama on Apple Silicon).

Tests real local open-weights LLMs (qwen2.5:7b, gemma3:4b, llama3.2:3b) on the exact
50-PDF synthetic multi-page bank statement corpus.

Fairness & Reproducibility Rules:
  - Uses layout-preserved PyMuPDF text extraction (get_text("text", sort=True)), matching
    the exact workflow developers/accountants use when piping bank PDFs into a local LLM.
  - Feeds each page (or full statement when <= 2 pages) cleanly with temperature=0 and
    explicit JSON schema instructions for signed cashflow amounts (negative=outflow, positive=inflow).
  - Saves every single raw model response under results/raw_<model>/<stem>.json for auditability.
  - Resumable (--resume) and supports exact subset or full 50-PDF runs.
"""

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

import pymupdf

from run_python_parsers import score_statement


SYSTEM_PROMPT = (
    "You are a financial data extraction engine. Extract every bank or credit card transaction "
    "from the statement text into strict JSON. Do not omit any transaction. Do not include "
    "opening/closing balances, balance brought/carried forward lines, or section totals as transactions."
)

USER_TEMPLATE = """Extract ALL transactions from this bank statement text as a JSON object with a single key "transactions".
Each item must have:
- "date": ISO date "YYYY-MM-DD" (use statement period {period_start} to {period_end} to resolve missing years or DD/MM vs MM/DD)
- "description": merchant/payee text
- "amount": signed decimal number where money leaving the account / card purchases are NEGATIVE (e.g. -42.50) and deposits / credits / card payments or refunds are POSITIVE (e.g. 1250.00). Convert European comma decimals (1.234,56) to standard JSON numbers (1234.56). German 'S' (Soll) = negative, 'H' (Haben) = positive.

Return ONLY valid JSON: {{"transactions": [{{"date": "YYYY-MM-DD", "description": "...", "amount": -12.34}}]}}

STATEMENT TEXT:
{text}
"""


def call_ollama(model: str, prompt: str, timeout: int = 300) -> tuple[str, float, str | None]:
    payload = {
        "model": model,
        "system": SYSTEM_PROMPT,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.0,
            "num_ctx": 12288,
            "num_predict": 6144,
        },
    }
    last_err = None
    for attempt in range(2):
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data.get("response", ""), time.perf_counter() - t0, None
        except Exception as e:
            last_err = str(e)
            if "500" in last_err and attempt == 0:
                time.sleep(3)
                continue
            return "", time.perf_counter() - t0, last_err
    return "", 0.0, last_err


def parse_llm_json(raw_text: str) -> tuple[list[dict], bool]:
    """Parse LLM JSON output cleanly; return (transactions, json_valid)."""
    if not raw_text:
        return [], False
    s = raw_text.strip()
    # Strip markdown fences if any
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.I).strip()
    try:
        obj = json.loads(s)
    except Exception:
        # Try salvaging outer {...}
        m = re.search(r"\{.*\}", s, re.S)
        if not m:
            return [], False
        try:
            obj = json.loads(m.group(0))
        except Exception:
            return [], False

    txs = obj.get("transactions", []) if isinstance(obj, dict) else (obj if isinstance(obj, list) else [])
    out = []
    for item in txs:
        if not isinstance(item, dict):
            continue
        d = str(item.get("date", "")).strip()
        desc = str(item.get("description", "")).strip()
        amt_raw = item.get("amount")
        if amt_raw is None:
            continue
        if isinstance(amt_raw, str):
            a = amt_raw.replace("$", "").replace("£", "").replace("€", "").replace(" ", "").strip()
            if re.search(r",\d{2}$", a):
                a = a.replace(".", "").replace(",", ".")
            else:
                a = a.replace(",", "")
            try:
                val = float(a)
            except ValueError:
                continue
        else:
            try:
                val = float(amt_raw)
            except (TypeError, ValueError):
                continue
        out.append({"date": d, "description": desc, "amount": round(val * 100)})
    return out, True


def run_model(model: str, truths: list[dict], pdf_dir: Path, out_dir: Path, resume: bool = True) -> dict:
    slug = model.replace(":", "_").replace("/", "_")
    raw_dir = out_dir / f"raw_{slug}"
    raw_dir.mkdir(parents=True, exist_ok=True)

    docs = []
    total_sec = 0.0
    json_errors = 0
    api_errors = 0

    for idx, tr in enumerate(truths, start=1):
        stem = Path(tr["file"]).stem
        cache_file = raw_dir / f"{stem}.json"
        pdf_path = pdf_dir / tr["file"]

        if resume and cache_file.exists():
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if not (cached.get("error") and "500" in str(cached.get("error"))):
                docs.append(cached["score"])
                total_sec += cached["elapsed_sec"]
                if not cached["json_valid"]:
                    json_errors += 1
                if cached.get("error"):
                    api_errors += 1
                continue

        # Extract text cleanly via PyMuPDF (skip empty image-only scans fairly!)
        doc = pymupdf.open(str(pdf_path))
        page_texts = [p.get_text("text", sort=True).strip() for p in doc]
        text = "\n\n--- PAGE BREAK ---\n\n".join(pt for pt in page_texts if pt).strip()
        doc.close()

        if not text:
            # Scanned PDF with 0 text layer -> text-only LLM pipeline gets 0 rows
            raw_resp, elapsed, err, json_ok, extracted = "", 0.0, "empty_text_layer_scan", True, []
        else:
            prompt = USER_TEMPLATE.format(
                period_start=tr["periodStart"],
                period_end=tr["periodEnd"],
                text=text,
            )
            raw_resp, elapsed, err = call_ollama(model, prompt)
            extracted, json_ok = parse_llm_json(raw_resp)

        sc = score_statement(extracted, tr)
        sc["json_valid"] = json_ok
        sc["elapsed_sec"] = round(elapsed, 2)
        if err:
            sc["error"] = err

        cache_file.write_text(
            json.dumps({
                "model": model,
                "file": tr["file"],
                "elapsed_sec": round(elapsed, 2),
                "error": err,
                "json_valid": json_ok,
                "extracted_count": len(extracted),
                "score": sc,
                "raw_response": raw_resp[:25000],
            }, indent=2),
            encoding="utf-8",
        )
        docs.append(sc)
        total_sec += elapsed
        if not json_ok:
            json_errors += 1
        if err and err != "empty_text_layer_scan":
            api_errors += 1

        print(
            f"  [{model}] {idx:02d}/{len(truths)} {tr['file']:32s} | "
            f"exact={sc['exact_date_amt']:3d}/{sc['truth_rows']:3d} inv={sc['sign_inverted']:2d} "
            f"drop={sc['dropped_rows']:3d} phant={sc['phantom_rows']:2d} rec={int(sc['reconciles_exact'])} "
            f"json={int(json_ok)} ({elapsed:.1f}s)",
            flush=True,
        )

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

    res = {
        "engine": model,
        "elapsed_sec": round(total_sec, 1),
        "sec_per_pdf": round(total_sec / max(1, len(docs)), 1),
        "total_pdfs": len(docs),
        "total_truth_rows": tot_truth,
        "exact_date_amt_rows": tot_exact,
        "exact_row_pct": round(tot_exact / max(1, tot_truth) * 100, 2),
        "sign_inverted_rows": tot_inv,
        "dropped_rows": tot_drop,
        "phantom_rows": tot_phant,
        "perfect_reconciled_pdfs": rec_docs,
        "sum_reconciled_pdfs": sum_rec,
        "silent_corruption_pdfs": silent_docs,
        "zero_output_pdfs": zero_docs,
        "json_parse_failures": json_errors,
        "api_errors": api_errors,
        "by_family": by_fam,
        "per_doc": docs,
    }
    (out_dir / f"llm_{slug}.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(
        f"SUMMARY {model:15s} | exact={tot_exact}/{tot_truth} ({res['exact_row_pct']}%) | "
        f"inv={tot_inv} drop={tot_drop} phant={tot_phant} | perfect={rec_docs}/{len(docs)} | "
        f"silent_corrupt={silent_docs}/{len(docs)} | json_fail={json_errors} | {total_sec:.1f}s",
        flush=True,
    )
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["qwen2.5:7b", "gemma3:4b", "llama3.2:3b"])
    ap.add_argument("--stratified", type=int, default=0, help="If >0, run N PDFs evenly across families (0 = all 50)")
    ap.add_argument("--no-resume", action="store_true")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent
    pdf_dir = root / "corpus" / "pdfs"
    truth_dir = pdf_dir / "truth"
    out_dir = root / "results"
    out_dir.mkdir(exist_ok=True)

    truths = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(truth_dir.glob("*.json"))]
    if args.stratified > 0:
        # Pick evenly across all 8 families deterministically
        by_f = {}
        for tr in truths:
            by_f.setdefault(tr["family"], []).append(tr)
        picked = []
        round_i = 0
        while len(picked) < args.stratified:
            added = False
            for fam in sorted(by_f.keys()):
                if round_i < len(by_f[fam]) and len(picked) < args.stratified:
                    picked.append(by_f[fam][round_i])
                    added = True
            if not added:
                break
            round_i += 1
        truths = sorted(picked, key=lambda x: x["file"])

    for m in args.models:
        run_model(m, truths, pdf_dir, out_dir, resume=not args.no_resume)


if __name__ == "__main__":
    main()
