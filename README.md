# Open Bank Statement PDF Accuracy Benchmark (2027)

**Reproducible 50-PDF, 3,173-transaction test suite comparing Python PDF libraries (`pypdf`, `pdfplumber`, `PyMuPDF`), local open-weights LLMs (`Qwen 2.5 7B`, `Gemma 3 4B`, `Llama 3.2 3B` via Ollama), and deterministic balance-verified extraction (`OfflineStatements v1.0.2`).**

- **Full Interactive Report & Charts:** [offlinestatements.app/research/bank-statement-pdf-benchmark/](https://offlinestatements.app/research/bank-statement-pdf-benchmark/)
- **Corpus License:** CC0 1.0 Public Domain (`50` 100% synthetic multi-page PDFs, fictional banks/merchants, zero PII)
- **Code License:** MIT

---

## Key Findings

1. **High row accuracy still fails financial reconciliation:** Across **48 local LLM runs** (`3` quantized open-weights models on Apple Silicon GPU across `16` stratified statements = `3,087` evaluated transactions, `109` minutes of compute), **only `1 / 48` (`2.1%`) statements reconciled to the penny**, while **`35 / 48` (`72.9%`) silently produced corrupted balances** (valid JSON, zero errors raised, totals off by `$97.55` to `£23,681.52`).
2. **Standard Python PDF libraries hit a `54.5%` structural ceiling on multi-bank statements:** `pypdf 7.4`, `pdfplumber 0.11`, and `PyMuPDF 2.3` achieved `100%` (`20/20`) on explicitly signed single-column digital statements, but silently inverted `1,269` to `1,296` rows on borderless unsigned dual-column layouts (`Withdrawals` / `Deposits`, `Paid Out` / `Paid In`, `Debit` / `Credit`) and credit-card liability statements, and extracted `0%` on image-only scans.
3. **Mathematical reconciliation turns extraction errors from silent bugs into explicit review flags:** The untouched `OfflineStatements v1.0.2` deterministic engine reconciled **`46 / 46` (`100%`) digital statements** and **`47 / 50` (`94.0%`) overall** in `14.16s` (`0.28s/PDF`). On the `3` slightly skewed 150-DPI scanned PDFs where OCR dropped or misread rows, opening-to-closing balance verification (`opening + in - out == closing`) explicitly flagged **all `3 / 3`** to the exact cent (`-$55.98`, `-€541.32`, `+€374.07`), leaving **`0 / 50` silent corruptions**.

---

## 1. Full 50-PDF Corpus (`147` Pages, `3,173` Ground-Truth Transactions)

| Engine | Exact Rows (`Date + Amount`) | Sign Inverted | Dropped | Phantom | Penny-Reconciled PDFs | Silent Corruptions | Flagged Review | Runtime |
| :--- | --: | --: | --: | --: | --: | --: | --: | --: |
| `pypdf 7.4` | 1,730 / 3,173 (54.52%) | 1,269 | 174 | 27 | 20 / 50 | 26 / 50 | 0 / 50 | 1.19s |
| `pdfplumber 0.11` | 1,730 / 3,173 (54.52%) | 1,296 | 147 | 0 | 20 / 50 | 26 / 50 | 0 / 50 | 11.64s |
| `PyMuPDF 2.3` | 1,730 / 3,173 (54.52%) | 1,296 | 147 | 0 | 20 / 50 | 26 / 50 | 0 / 50 | 106.43s |
| `OfflineStatements v1.0.2` | **3,163 / 3,173 (99.68%)** | **0** | **10** | **1** | **47 / 50** | **0 / 50** | **3 / 50** | **14.16s** |

*Note: On the full 50-PDF corpus, `OfflineStatements v1.0.2` matched `3,164 / 3,173` (`99.72%`) exact date + cent amount and `3,163 / 3,173` (`99.68%`) including `>=90%` description similarity. All `10` dropped rows and `1` extra row occurred inside `3` of the `4` skewed 150-DPI image-only scans (`B48`, `B49`, `B50`), each explicitly flagged by balance verification.*

---

## 2. Stratified 16-PDF Head-to-Head (`2` PDFs x `8` Layouts = `1,029` Transactions)

All 7 engines evaluated on the exact same 16 statements (`2` per layout family across US Checking, US Credit Card, US Dual-Column, German `S/H`, UK GBP, French `EUR`, 5-Page Quarter-End, and 150-DPI Scans). Local LLMs ran via Ollama (`temperature=0`, `num_ctx=12288`, `num_predict=6144`, `300s` per-PDF cap) on a 16 GB Apple Silicon Mac (100% GPU offload).

| Engine | Exact Rows (`Date + Amount`) | Sign Inverted | Dropped | Phantom | Penny-Reconciled PDFs | Silent Corruptions | JSON / Timeout Fails | Avg Speed / PDF |
| :--- | --: | --: | --: | --: | --: | --: | --: | --: |
| `pypdf 7.4` | 506 / 1,029 (49.17%) | 435 | 88 | 5 | 5 / 16 | 9 / 16 | 0 | 0.02s |
| `pdfplumber 0.11` | 506 / 1,029 (49.17%) | 440 | 83 | 0 | 5 / 16 | 9 / 16 | 0 | 0.23s |
| `PyMuPDF 2.3` | 506 / 1,029 (49.17%) | 440 | 83 | 0 | 5 / 16 | 9 / 16 | 0 | 2.13s |
| `Gemma 3 4B` (Ollama Q4) | 456 / 1,029 (44.31%) | 144 | 429 | 77 | 0 / 16 | 12 / 16 | 2 | 129.67s |
| `Llama 3.2 3B` (Ollama Q4) | 676 / 1,029 (65.69%) | 141 | 212 | 216 | 0 / 16 | 12 / 16 | 1 | 97.44s |
| `Qwen 2.5 7B` (Ollama Q4) | 566 / 1,029 (55.00%) | 105 | 358 | 115 | 1 / 16 | 11 / 16 | 2 | 180.91s |
| `OfflineStatements v1.0.2` | **1,028 / 1,029 (99.90%)** | **0** | **1** | **0** | **15 / 16** | **0 / 16** | **0** | **0.35s** |

### Breakdown by Bank Layout Family (Penny-Reconciled PDFs & Row Exact %)

| Layout Family | `pypdf` | `pdfplumber` | `PyMuPDF` | `Gemma 3 4B` | `Llama 3.2 3B` | `Qwen 2.5 7B` | `OfflineStatements` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| US Checking (signed) | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) | 0/2 (86%) | 0/2 (95%) | 0/2 (97%) | 2/2 (100%) |
| US Credit Card (liability) | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 0/2 (1%) | 0/2 (0%) | 0/2 (36%) | 2/2 (100%) |
| US Dual-Column (unsigned) | 0/2 (25%) | 0/2 (25%) | 0/2 (25%) | 0/2 (79%) | 0/2 (79%) | 1/2 (98%) | 2/2 (100%) |
| German Girokonto (`1.234,56 S/H`) | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) | 0/2 (65%) | 0/2 (85%) | 0/2 (86%) | 2/2 (100%) |
| UK Current Account (`GBP` + B/F) | 0/2 (26%) | 0/2 (26%) | 0/2 (26%) | 0/2 (75%) | 0/2 (48%) | 0/2 (89%) | 2/2 (100%) |
| French Releve (`1 234,56`) | 0/2 (25%) | 0/2 (25%) | 0/2 (25%) | 0/2 (95%) | 0/2 (86%) | 0/2 (81%) | 2/2 (100%) |
| US 5-Page Quarter-End (`120-134` rows) | 1/2 (67%) | 1/2 (67%) | 1/2 (67%) | 0/2 (0%) | 0/2 (87%) | 0/2 (0%) | 2/2 (100%) |
| 150-DPI Skewed Scans (`0` text layer) | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 1/2 (99%) |

---

## 3. Verbatim Auditable Failure Receipts (Saved in `results/`)

Every failure below can be verified directly inside `results/raw_<model>/`:

1. **Silent `+$900.00` Digit Swap (`Llama 3.2 3B` on `B01-us-checking-01.pdf`):**
   - Ground truth: `2025-01-02 | WIRE TRANSFER CLIENT RETAINER | +4,544.95`
   - Model JSON: `{"date": "2025-01-02", "description": "WIRE TRANSFER CLIENT RETAINER", "amount": 5444.95}`
   - Valid JSON, zero warning; total statement off by `+$916.46`.
2. **Dropped Payout & Cascading Date Shift (`Qwen 2.5 7B` on `B01-us-checking-01.pdf`):**
   - Dropped `2025-01-26 | ACH CREDIT SHOPIFY PAYOUT | +1,347.13` and shifted the following 3 rows up by one date slot (`-$1,347.13` discrepancy).
3. **100% Real Rows + 1 Hallucinated Phantom Row (`Qwen 2.5 7B` on `B02-us-checking-02.pdf`):**
   - Extracted all `78 / 78` real transactions accurately, then hallucinated `2025-02-27 | NORTHWIND SYSTEMS INC | -97.55` from a wrapped memo subline (`-$97.55` discrepancy).
4. **German `S/H` (Soll/Haben) Sign Inversion (`Qwen 2.5 7B` on `B25-de-giro-sh-01.pdf`):**
   - Despite explicit prompt rules (`S = negative, H = positive`), flipped `9` real German `S` debits into positive income (including two office-rent outflows `1.406,57 S` and `1.586,83 S`), creating a `+€12,326.78` silent balance error.
5. **Wrapped-Subline Phantom Explosion (`Qwen 2.5 7B` on `B33-uk-current-gbp-01.pdf`):**
   - On a 55-row UK statement, emitted `112` rows (`57` phantom rows from wrapped memo lines like `RAIL TICKET REF 9912`), creating a `+£23,681.52` silent balance error.
6. **5-Page Long-Context Collapse (`B43` & `B44`, `120-134` rows):**
   - Both `Gemma 3 4B` (truncated invalid JSON after `238s-255s`) and `Qwen 2.5 7B` (hit `300s` timeout per PDF) produced `0 / 254` rows. `Llama 3.2 3B` extracted `133 / 134` rows on `B43` in `199.7s` and still failed closing balance due to 1 dropped/mismatched row.
7. **Honest Deterministic OCR Limit (`OfflineStatements v1.0.2` on `B48`, `B49`, `B50`):**
   - On `3 / 4` slightly skewed (`+/-0.5 deg`) 150-DPI JPEG scans, on-device OCR missed `1` US row (`B48: -$55.98`) and `4-5` German rows (`B49: -€541.32`, `B50: +€374.07`). In all `3 / 3` cases, balance reconciliation flagged the exact cent discrepancy (`needsReview`) instead of silently exporting corrupted numbers.

---

## 4. Methodology, Scope & Honest Limitations

- **Why local LLMs instead of cloud ChatGPT / Claude APIs?** Many bookkeepers, CPAs, and privacy-conscious developers cannot upload client or personal bank statements to third-party cloud LLM APIs. Local quantized 3B-7B models via Ollama (`Qwen 2.5 7B`, `Gemma 3 4B`, `Llama 3.2 3B`) are the standard self-hosted baseline on a 16 GB laptop. Larger cloud frontier models may achieve higher raw row accuracy, though they still require post-extraction mathematical reconciliation (`opening + in - out == closing`) and involve uploading sensitive financial PDFs.
- **Why did `pdfplumber` and `PyMuPDF` score `54.5%`?** Both `pdfplumber.extract_tables()` and `pymupdf.find_tables()` return empty tables on borderless zebra-shaded statements, falling back to layout-text parsing. If you only parse statements from **one fixed bank**, writing a custom bank-specific X-coordinate script in `pdfplumber` plus an `assert opening + sum(rows) == closing` check can reach `100%` on digital PDFs. The failure appears when applying one generic script across multiple banks, unsigned dual-column layouts, credit cards, and scans.
- **No overfitting:** `OfflineStatements v1.0.2` was compiled and run untouched against this freshly generated 50-PDF synthetic corpus (`results_offlinestatements_raw.md`).
- **Two Ollama GBNF retries documented transparently:** `Llama 3.2 3B` on `B11` and `Gemma 3 4B` on `B26` initially returned Ollama `HTTP 500` under `format="json"` GBNF constraints; both were retried without `format="json"` so zero infrastructure errors penalized either model (raw files tagged `retried_without_gbnf_format_json_after_http_500`).

---

## 5. Reproduce Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1. Regenerate all 50 synthetic PDFs + ground-truth JSON/CSV (seeded: 20270101)
python generate_corpus.py

# 2. Run pypdf, pdfplumber, and PyMuPDF across all 50 PDFs
python run_python_parsers.py

# 3. Run local LLMs via Ollama (requires ollama serve + pulled models)
ollama pull llama3.2:3b gemma3:4b qwen2.5:7b
python run_ollama_llms.py --models llama3.2:3b gemma3:4b qwen2.5:7b --stratified 16

# 4. Recompile summary tables
python compile_results.py
```

---

*Published by [Offline Mac Tools](https://offlinemactools.com) · [OfflineStatements](https://offlinestatements.app)*
