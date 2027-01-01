# Verified Benchmark Summary Tables

## 1. Full 50-PDF Corpus (`147` Pages, `3,173` Ground-Truth Transactions)

| Engine | Exact Rows (`Date + Amount`) | Sign Inverted | Dropped | Phantom | Penny-Reconciled PDFs | Silent Corruptions | Flagged Review | Runtime |
| :--- | --: | --: | --: | --: | --: | --: | --: | --: |
| `pypdf_7.4` | **1730/3173 (54.52%)** | 1269 | 174 | 27 | **20/50** | **26/50** | 0/50 | 1.19s |
| `pdfplumber_0.11` | **1730/3173 (54.52%)** | 1296 | 147 | 0 | **20/50** | **26/50** | 0/50 | 11.64s |
| `pymupdf_2.3` | **1730/3173 (54.52%)** | 1296 | 147 | 0 | **20/50** | **26/50** | 0/50 | 106.43s |
| `offlinestatements_v1.0.2` | **3163/3173 (99.68%)** | 0 | 10 | 1 | **47/50** | **0/50** | 3/50 | 14.16s |

## 2. Stratified 16-PDF Head-to-Head Across All 8 Families (`1029` Transactions, Apples-to-Apples Including Local LLMs)

| Engine | Exact Rows (`Date + Amount`) | Sign Inverted | Dropped | Phantom | Penny-Reconciled PDFs | Silent Corruptions | JSON Failures | Avg Speed / PDF |
| :--- | --: | --: | --: | --: | --: | --: | --: | --: |
| `pypdf_7.4` | **506/1029 (49.17%)** | 435 | 88 | 5 | **5/16** | **9/16** | 0 | 0.02s |
| `pdfplumber_0.11` | **506/1029 (49.17%)** | 440 | 83 | 0 | **5/16** | **9/16** | 0 | 0.23s |
| `pymupdf_2.3` | **506/1029 (49.17%)** | 440 | 83 | 0 | **5/16** | **9/16** | 0 | 2.13s |
| `gemma3:4b` | **456/1029 (44.31%)** | 144 | 429 | 77 | **0/16** | **12/16** | 2 | 129.67s |
| `llama3.2:3b` | **676/1029 (65.69%)** | 141 | 212 | 216 | **0/16** | **12/16** | 1 | 97.44s |
| `qwen2.5:7b` | **566/1029 (55.0%)** | 105 | 358 | 115 | **1/16** | **11/16** | 2 | 180.91s |
| `offlinestatements_v1.0.2` | **1028/1029 (99.9%)** | 0 | 1 | 0 | **15/16** | **0/16** | 0 | 0.35s |

## 3. Penny-Reconciled PDFs by Bank Layout Family (16-PDF Stratified Set)

| Layout Family | `pypdf_7.4` | `pdfplumber_0.11` | `pymupdf_2.3` | `gemma3:4b` | `llama3.2:3b` | `qwen2.5:7b` | `offlinestatements_v1.0.2` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| de_giro_sh | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) | 0/2 (65%) | 0/2 (85%) | 0/2 (86%) | 2/2 (100%) |
| fr_releve_eur | 0/2 (25%) | 0/2 (25%) | 0/2 (25%) | 0/2 (95%) | 0/2 (86%) | 0/2 (81%) | 2/2 (100%) |
| scanned_150dpi | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 1/2 (99%) |
| uk_current_gbp | 0/2 (26%) | 0/2 (26%) | 0/2 (26%) | 0/2 (75%) | 0/2 (48%) | 0/2 (89%) | 2/2 (100%) |
| us_checking | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) | 0/2 (86%) | 0/2 (95%) | 0/2 (97%) | 2/2 (100%) |
| us_credit_card | 0/2 (0%) | 0/2 (0%) | 0/2 (0%) | 0/2 (1%) | 0/2 (0%) | 0/2 (36%) | 2/2 (100%) |
| us_dual_col | 0/2 (25%) | 0/2 (25%) | 0/2 (25%) | 0/2 (79%) | 0/2 (79%) | 1/2 (98%) | 2/2 (100%) |
| us_high_density | 1/2 (67%) | 1/2 (67%) | 1/2 (67%) | 0/2 (0%) | 0/2 (87%) | 0/2 (0%) | 2/2 (100%) |
