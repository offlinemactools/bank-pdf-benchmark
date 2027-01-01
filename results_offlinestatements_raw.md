# OfflineStatements Phase 1 Extraction Benchmark

Engine: on-device PDF text layout + on-device text recognition for scans (no network).
Corpus: 50 synthetic documents in `fixtures/` (50 statements, 0 receipts/invoices).
Run time: 15.3 s total on this Mac.

## Headline

| Metric | Result |
|---|---|
| Statement transactions (date + amount exact, description >= 90% similar) | **3163 / 3173 = 99.68%** |
| Date + amount exact (to the cent) | 3164 / 3173 = 99.72% |
| Description exact match | 3162 / 3173 = 99.65% |
| Extra (phantom) rows | 1 |
| Statements auto-verified (opening + in - out = closing, every running balance, page and printed totals) | **47 / 50** |
| Opening and closing balances read exactly | 50 / 50 |
| Balance direction (bank vs card) detected | 50 / 50 |
| Receipt / invoice fields (vendor, date, total, tax, subtotal, currency, kind) | **0 / 0 = 0.00%** |
| Receipts / invoices verified (subtotal + tax = total) | 0 / 0 |

## Per document

| File | Source | Truth rows | Correct | Accuracy | Extra | Verification | Time |
|---|---|---:|---:|---:|---:|---|---:|
| `B01-us-checking-01.pdf` | vector | 67 | 67 | 100.0% | 0 | Verified, 0 dropped rows | 480 ms |
| `B02-us-checking-02.pdf` | vector | 78 | 78 | 100.0% | 0 | Verified, 0 dropped rows | 274 ms |
| `B03-us-checking-03.pdf` | vector | 80 | 80 | 100.0% | 0 | Verified, 0 dropped rows | 155 ms |
| `B04-us-checking-04.pdf` | vector | 58 | 58 | 100.0% | 0 | Verified, 0 dropped rows | 123 ms |
| `B05-us-checking-05.pdf` | vector | 70 | 70 | 100.0% | 0 | Verified, 0 dropped rows | 104 ms |
| `B06-us-checking-06.pdf` | vector | 81 | 81 | 100.0% | 0 | Verified, 0 dropped rows | 133 ms |
| `B07-us-checking-07.pdf` | vector | 77 | 77 | 100.0% | 0 | Verified, 0 dropped rows | 98 ms |
| `B08-us-checking-08.pdf` | vector | 72 | 72 | 100.0% | 0 | Verified, 0 dropped rows | 94 ms |
| `B09-us-checking-09.pdf` | vector | 76 | 76 | 100.0% | 0 | Verified, 0 dropped rows | 151 ms |
| `B10-us-checking-10.pdf` | vector | 59 | 59 | 100.0% | 0 | Verified, 0 dropped rows | 161 ms |
| `B11-us-credit-card-01.pdf` | vector | 57 | 57 | 100.0% | 0 | Verified, 0 dropped rows | 207 ms |
| `B12-us-credit-card-02.pdf` | vector | 63 | 63 | 100.0% | 0 | Verified, 0 dropped rows | 116 ms |
| `B13-us-credit-card-03.pdf` | vector | 47 | 47 | 100.0% | 0 | Verified, 0 dropped rows | 81 ms |
| `B14-us-credit-card-04.pdf` | vector | 68 | 68 | 100.0% | 0 | Verified, 0 dropped rows | 88 ms |
| `B15-us-credit-card-05.pdf` | vector | 48 | 48 | 100.0% | 0 | Verified, 0 dropped rows | 121 ms |
| `B16-us-credit-card-06.pdf` | vector | 61 | 61 | 100.0% | 0 | Verified, 0 dropped rows | 217 ms |
| `B17-us-credit-card-07.pdf` | vector | 53 | 53 | 100.0% | 0 | Verified, 0 dropped rows | 115 ms |
| `B18-us-credit-card-08.pdf` | vector | 49 | 49 | 100.0% | 0 | Verified, 0 dropped rows | 31 ms |
| `B19-us-dualcol-01.pdf` | vector | 73 | 73 | 100.0% | 0 | Verified, 0 dropped rows | 71 ms |
| `B20-us-dualcol-02.pdf` | vector | 57 | 57 | 100.0% | 0 | Verified, 0 dropped rows | 175 ms |
| `B21-us-dualcol-03.pdf` | vector | 71 | 71 | 100.0% | 0 | Verified, 0 dropped rows | 102 ms |
| `B22-us-dualcol-04.pdf` | vector | 73 | 73 | 100.0% | 0 | Verified, 0 dropped rows | 161 ms |
| `B23-us-dualcol-05.pdf` | vector | 74 | 74 | 100.0% | 0 | Verified, 0 dropped rows | 94 ms |
| `B24-us-dualcol-06.pdf` | vector | 67 | 67 | 100.0% | 0 | Verified, 0 dropped rows | 91 ms |
| `B25-de-giro-sh-01.pdf` | vector | 51 | 51 | 100.0% | 0 | Verified, 0 dropped rows | 132 ms |
| `B26-de-giro-sh-02.pdf` | vector | 60 | 60 | 100.0% | 0 | Verified, 0 dropped rows | 114 ms |
| `B27-de-giro-sh-03.pdf` | vector | 55 | 55 | 100.0% | 0 | Verified, 0 dropped rows | 116 ms |
| `B28-de-giro-sh-04.pdf` | vector | 50 | 50 | 100.0% | 0 | Verified, 0 dropped rows | 131 ms |
| `B29-de-giro-sh-05.pdf` | vector | 59 | 59 | 100.0% | 0 | Verified, 0 dropped rows | 116 ms |
| `B30-de-giro-sh-06.pdf` | vector | 54 | 54 | 100.0% | 0 | Verified, 0 dropped rows | 193 ms |
| `B31-de-giro-sh-07.pdf` | vector | 51 | 51 | 100.0% | 0 | Verified, 0 dropped rows | 299 ms |
| `B32-de-giro-sh-08.pdf` | vector | 58 | 58 | 100.0% | 0 | Verified, 0 dropped rows | 110 ms |
| `B33-uk-current-gbp-01.pdf` | vector | 55 | 55 | 100.0% | 0 | Verified, 0 dropped rows | 230 ms |
| `B34-uk-current-gbp-02.pdf` | vector | 47 | 47 | 100.0% | 0 | Verified, 0 dropped rows | 153 ms |
| `B35-uk-current-gbp-03.pdf` | vector | 48 | 48 | 100.0% | 0 | Verified, 0 dropped rows | 84 ms |
| `B36-uk-current-gbp-04.pdf` | vector | 59 | 59 | 100.0% | 0 | Verified, 0 dropped rows | 264 ms |
| `B37-uk-current-gbp-05.pdf` | vector | 53 | 53 | 100.0% | 0 | Verified, 0 dropped rows | 402 ms |
| `B38-uk-current-gbp-06.pdf` | vector | 61 | 61 | 100.0% | 0 | Verified, 0 dropped rows | 147 ms |
| `B39-fr-releve-eur-01.pdf` | vector | 43 | 43 | 100.0% | 0 | Verified, 0 dropped rows | 84 ms |
| `B40-fr-releve-eur-02.pdf` | vector | 41 | 41 | 100.0% | 0 | Verified, 0 dropped rows | 131 ms |
| `B41-fr-releve-eur-03.pdf` | vector | 45 | 45 | 100.0% | 0 | Verified, 0 dropped rows | 114 ms |
| `B42-fr-releve-eur-04.pdf` | vector | 42 | 42 | 100.0% | 0 | Verified, 0 dropped rows | 74 ms |
| `B43-us-quarterly-5pg-01.pdf` | vector | 134 | 134 | 100.0% | 0 | Verified, 0 dropped rows | 274 ms |
| `B44-us-quarterly-5pg-02.pdf` | vector | 120 | 120 | 100.0% | 0 | Verified, 0 dropped rows | 278 ms |
| `B45-us-quarterly-5pg-03.pdf` | vector | 129 | 129 | 100.0% | 0 | Verified, 0 dropped rows | 373 ms |
| `B46-us-quarterly-5pg-04.pdf` | vector | 132 | 132 | 100.0% | 0 | Verified, 0 dropped rows | 145 ms |
| `B47-scan-us-01.pdf` | scan | 42 | 42 | 100.0% | 0 | Verified, 0 dropped rows | 1931 ms |
| `B48-scan-us-02.pdf` | scan | 41 | 40 | 97.6% | 0 | needsReview | 1015 ms |
| `B49-scan-de-01.pdf` | scan | 30 | 26 | 86.7% | 1 | needsReview | 1677 ms |
| `B50-scan-de-02.pdf` | scan | 34 | 29 | 85.3% | 0 | needsReview | 2131 ms |

## Discrepancies

- B48-scan-us-02.pdf: verification needsReview diff=-5598 opening=2748163/2748163 closing=4734097/4734097 issues=["Printed balance $30,603.19 but the rows add up to $30,659.17. A row of $55.98 may be missing above, or this amount was misread."]
- B49-scan-de-01.pdf: verification needsReview diff=-54132 opening=1147545/1147545 closing=1307611/1307611 issues=["The statement closes at €13,076.11 but the rows add up to €13,617.43. A row of €541.32 may be missing or misread."]
- B50-scan-de-02.pdf: verification needsReview diff=37407 opening=681793/681793 closing=1829505/1829505 issues=["The statement closes at €18,295.05 but the rows add up to €17,920.98. A row of €374.07 may be missing or misread."]
