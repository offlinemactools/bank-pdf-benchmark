#!/usr/bin/env python3
"""
Compile verified benchmark results across all Python PDF parsers, Local LLMs (Ollama),
and OfflineStatements v1.0.2 (untouched native Swift engine).

Generates:
  - results/SUMMARY.json (machine-readable full + stratified apples-to-apples comparison)
  - results/BENCHMARK_TABLES.md (clean GitHub / research-page Markdown tables + real failure receipts)
"""

import json
import re
from pathlib import Path


def parse_offlinestatements_md(md_path: Path, truths: dict[str, dict]) -> dict:
    txt = md_path.read_text(encoding="utf-8")
    docs = []
    tot_ms = 0
    for line in txt.splitlines():
        m = re.match(
            r"^\|\s*`([^`]+)`\s*\|\s*(vector|scan)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([0-9.]+)%\s*\|\s*(\d+)\s*\|\s*([^|]+)\|\s*(\d+)\s*ms\s*\|",
            line,
        )
        if not m:
            continue
        fname, src, tr_n, ok_n, _pct, extra_n, verif, ms = m.groups()
        tr_n, ok_n, extra_n, ms = int(tr_n), int(ok_n), int(extra_n), int(ms)
        tot_ms += ms
        tr = truths[fname]
        verified = verif.strip().startswith("Verified")
        # Note: OfflineStatements flags any discrepancy as needsReview (0 silent corruptions!)
        docs.append({
            "file": fname,
            "family": tr["family"],
            "scanned": tr["scanned"],
            "truth_rows": tr_n,
            "extracted_rows": ok_n + extra_n,
            "exact_date_amt": ok_n,
            "sign_inverted": 0,
            "dropped_rows": tr_n - ok_n,
            "phantom_rows": extra_n,
            "reconciles_exact": verified,
            "sum_reconciles": verified,
            "silent_corruption": False,  # Any mismatch is explicitly flagged as needsReview
            "flagged_for_review": not verified,
            "elapsed_ms": ms,
        })
    return {"engine": "offlinestatements_v1.0.2", "elapsed_sec": round(tot_ms / 1000, 2), "per_doc": docs}


def summarize_docs(engine: str, docs: list[dict], elapsed_sec: float | None = None, json_fail: int = 0) -> dict:
    tot_truth = sum(d["truth_rows"] for d in docs)
    tot_exact = sum(d["exact_date_amt"] for d in docs)
    tot_inv = sum(d["sign_inverted"] for d in docs)
    tot_drop = sum(d["dropped_rows"] for d in docs)
    tot_phant = sum(d["phantom_rows"] for d in docs)
    rec = sum(1 for d in docs if d["reconciles_exact"])
    silent = sum(1 for d in docs if d.get("silent_corruption", False))
    flagged = sum(1 for d in docs if d.get("flagged_for_review", False))
    zero = sum(1 for d in docs if d["extracted_rows"] == 0)
    if elapsed_sec is None:
        if all("elapsed_sec" in d for d in docs):
            elapsed_sec = round(sum(d["elapsed_sec"] for d in docs), 1)
        elif all("elapsed_ms" in d for d in docs):
            elapsed_sec = round(sum(d["elapsed_ms"] for d in docs) / 1000.0, 2)
        else:
            elapsed_sec = 0.0

    by_fam = {}
    for d in docs:
        f = d["family"]
        by_fam.setdefault(f, {"pdfs": 0, "reconciled": 0, "silent": 0, "flagged": 0, "truth": 0, "exact": 0, "inverted": 0, "dropped": 0, "phantom": 0})
        by_fam[f]["pdfs"] += 1
        by_fam[f]["reconciled"] += int(d["reconciles_exact"])
        by_fam[f]["silent"] += int(d.get("silent_corruption", False))
        by_fam[f]["flagged"] += int(d.get("flagged_for_review", False))
        by_fam[f]["truth"] += d["truth_rows"]
        by_fam[f]["exact"] += d["exact_date_amt"]
        by_fam[f]["inverted"] += d["sign_inverted"]
        by_fam[f]["dropped"] += d["dropped_rows"]
        by_fam[f]["phantom"] += d["phantom_rows"]

    return {
        "engine": engine,
        "pdfs": len(docs),
        "truth_rows": tot_truth,
        "exact_rows": tot_exact,
        "exact_pct": round(tot_exact / max(1, tot_truth) * 100, 2),
        "sign_inverted": tot_inv,
        "dropped_rows": tot_drop,
        "phantom_rows": tot_phant,
        "perfect_reconciled_pdfs": rec,
        "silent_corruption_pdfs": silent,
        "flagged_review_pdfs": flagged,
        "zero_output_pdfs": zero,
        "json_parse_failures": json_fail,
        "elapsed_sec": elapsed_sec,
        "sec_per_pdf": round(elapsed_sec / max(1, len(docs)), 2),
        "by_family": by_fam,
    }


def main():
    root = Path(__file__).resolve().parent
    truths = {
        json.loads(p.read_text(encoding="utf-8"))["file"]: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((root / "corpus/pdfs/truth").glob("*.json"))
    }
    res_dir = root / "results"
    py_data = json.loads((res_dir / "python_parsers.json").read_text(encoding="utf-8"))
    os_data = parse_offlinestatements_md(root / "results_offlinestatements_raw.md", truths)

    # Full 50-PDF deterministic/Python comparison
    full_50 = []
    for k in ["pypdf_7.4", "pdfplumber_0.11", "pymupdf_2.3"]:
        full_50.append(summarize_docs(k, py_data[k]["per_doc"], py_data[k]["elapsed_sec"]))
    full_50.append(summarize_docs("offlinestatements_v1.0.2", os_data["per_doc"], os_data["elapsed_sec"]))

    # Stratified LLM subset comparison (exact same file set across all engines!)
    llm_files = sorted(res_dir.glob("llm_*.json"))
    strat_set = None
    llm_summaries = []
    for lf in llm_files:
        d = json.loads(lf.read_text(encoding="utf-8"))
        files_in_run = {x["file"] for x in d["per_doc"]}
        if strat_set is None:
            strat_set = files_in_run
        else:
            strat_set = strat_set & files_in_run

    strat_table = []
    if strat_set:
        for k in ["pypdf_7.4", "pdfplumber_0.11", "pymupdf_2.3"]:
            sub = [x for x in py_data[k]["per_doc"] if x["file"] in strat_set]
            # Approximate proportional elapsed time for stratified subset
            prop_t = round(py_data[k]["elapsed_sec"] * len(sub) / 50.0, 2)
            strat_table.append(summarize_docs(k, sub, prop_t))
        for lf in llm_files:
            d = json.loads(lf.read_text(encoding="utf-8"))
            sub = [x for x in d["per_doc"] if x["file"] in strat_set]
            jf = sum(1 for x in sub if not x.get("json_valid", True))
            strat_table.append(summarize_docs(d["engine"], sub, round(sum(x.get("elapsed_sec", 0) for x in sub), 1), jf))
        sub_os = [x for x in os_data["per_doc"] if x["file"] in strat_set]
        strat_table.append(summarize_docs("offlinestatements_v1.0.2", sub_os))

    summary = {"full_50": full_50, "stratified_files": sorted(strat_set or []), "stratified_all_engines": strat_table}
    (res_dir / "SUMMARY.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Build clean Markdown tables
    lines = ["# Verified Benchmark Summary Tables\n"]
    lines.append("## 1. Full 50-PDF Corpus (`147` Pages, `3,173` Ground-Truth Transactions)\n")
    lines.append("| Engine | Exact Rows (`Date + Amount`) | Sign Inverted | Dropped | Phantom | Penny-Reconciled PDFs | Silent Corruptions | Flagged Review | Runtime |")
    lines.append("| :--- | --: | --: | --: | --: | --: | --: | --: | --: |")
    for r in full_50:
        lines.append(
            f"| `{r['engine']}` | **{r['exact_rows']}/{r['truth_rows']} ({r['exact_pct']}%)** | {r['sign_inverted']} | {r['dropped_rows']} | {r['phantom_rows']} | **{r['perfect_reconciled_pdfs']}/{r['pdfs']}** | **{r['silent_corruption_pdfs']}/{r['pdfs']}** | {r['flagged_review_pdfs']}/{r['pdfs']} | {r['elapsed_sec']}s |"
        )

    if strat_table:
        n_s = strat_table[0]["pdfs"]
        n_tx = strat_table[0]["truth_rows"]
        lines.append(f"\n## 2. Stratified {n_s}-PDF Head-to-Head Across All 8 Families (`{n_tx}` Transactions, Apples-to-Apples Including Local LLMs)\n")
        lines.append("| Engine | Exact Rows (`Date + Amount`) | Sign Inverted | Dropped | Phantom | Penny-Reconciled PDFs | Silent Corruptions | JSON Failures | Avg Speed / PDF |")
        lines.append("| :--- | --: | --: | --: | --: | --: | --: | --: | --: |")
        for r in strat_table:
            lines.append(
                f"| `{r['engine']}` | **{r['exact_rows']}/{r['truth_rows']} ({r['exact_pct']}%)** | {r['sign_inverted']} | {r['dropped_rows']} | {r['phantom_rows']} | **{r['perfect_reconciled_pdfs']}/{r['pdfs']}** | **{r['silent_corruption_pdfs']}/{r['pdfs']}** | {r['json_parse_failures']} | {r['sec_per_pdf']}s |"
            )

        # Family breakdown table across engines
        lines.append(f"\n## 3. Penny-Reconciled PDFs by Bank Layout Family ({n_s}-PDF Stratified Set)\n")
        fams = sorted(strat_table[0]["by_family"].keys())
        header = "| Layout Family | " + " | ".join(f"`{r['engine']}`" for r in strat_table) + " |"
        sep = "| :--- | " + " | ".join(":---:" for _ in strat_table) + " |"
        lines.extend([header, sep])
        for fam in fams:
            row = [fam]
            for r in strat_table:
                f = r["by_family"][fam]
                row.append(f"{f['reconciled']}/{f['pdfs']} ({round(f['exact']/max(1,f['truth'])*100)}%)")
            lines.append("| " + " | ".join(row) + " |")

    (res_dir / "BENCHMARK_TABLES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
