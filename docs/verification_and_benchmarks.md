# Verification, Benchmarks & Indexing Results

This document consolidates the live-verified **MySQL Community Server 8.0.46 (InnoDB)** outcomes reported in Appendix B of the Week 10 Capstone Report, covering automated ETL data cleaning, non-destructive integrity constraint proofs, dental domain benchmarks, and `EXPLAIN` / `EXPLAIN ANALYZE` query indexing gains.

## 1. Automated Pre-Load ETL & 270-Row Balanced Synthetic Dataset

Modeled on reproducible clinical pre-load validation workflows such as *EHRchitect* (Botnar et al., 2025), five intentionally messy synthetic CSV source files (`279` raw rows) were cleaned through an automated PowerShell preprocessing pipeline before generating a single portable, all-or-nothing transactional SQL import script (bypassing local `secure_file_priv` path locks while keeping bulk-load commands documented for server environments):

- **Raw Rows Processed:** `279` → **Validated Rows Loaded:** `270` (`0` remaining validation errors)
- **Automated Field Fixes (`154` total):** `37` whitespace/casing normalizations, `39` currency/`%` strips, `9` date standardizations (`YYYY-MM-DD`), `68` boolean/`N/A` → `NULL` normalizations, and `1` status typo fix (`"Aproved"` → `"Approved"` on Claim `5008`)
- **Duplicates Dropped (`5`):** Duplicate keys across `Plan 1`, `D1110`, `(1, D0120)`, `Member 101`, and `Claim 5005`
- **Invalid / Orphan Rows Rejected (`4`):** Nonexistent `Plan_ID = 99` references in `Plan_Procedure` and `Member`, orphan `Member_ID = 999` in `Claim 5998`, and negative billed charge (`-$120.00`) in `Claim 5999`

### Balanced Dataset Composition (Zero Real PHI)

| Table | Row Count | Composition & Edge-Case Coverage |
| :--- | :---: | :--- |
| `Plan` | `6` | Plan 1 Basic Preferred (`$1,000` / `$50` ded), Plan 2 Comprehensive Value (`$1,500` / `$50`), Plan 3 Premium High Option (`$2,500` / `$25`), Plan 4 Executive Complete (`$3,000` / `$0`), Plan 5 Senior Care Choice (`$1,200` / `$75`), Plan 6 Student Essential (`$750` / `$100`) |
| `Procedure_Code` | `20` | Across all 6 ADA categories: `Preventive` (3), `Diagnostic` (4), `Restorative` (5), `Endodontics` (2), `Periodontics` (2), `Prosthodontics` (4) |
| `Plan_Procedure` | `120` | 100% complete `6 × 20` matrix (`0` missing pairs); includes `0.00%` surgical implant (`D6010`) exclusions on Plans 1 & 5 and `0.00%` exclusions on all 4 prosthodontic codes for Plan 6 |
| `Member` | `24` | Synthetic IDs `101`–`124` with **exact `4` enrolled members per plan** across all 6 tiers |
| `Claim` | `100` | Synthetic IDs `5001`–`5100`: **78 `Approved`**, **9 `Pending`**, **13 `Denied`** across 6 denial codes (`FREQ_LIMIT_EXCEEDED`: 3, `MISSING_PREOP_XRAY`: 3, `PLAN_EXCLUSION`: 3, `MISSING_PERIO_CHART`: 2, `DUPLICATE_SUBMISSION`: 1, `WAITING_PERIOD_ACTIVE`: 1); `0` members exceed `Annual_Maximum` |
| **Total** | **`270`** | Deliberately includes restrictive tiers, exclusions, pending claims, and denials to avoid skewed synthetic evaluations (Nisevic et al., 2025) |

---

## 2. Non-Destructive Integrity Constraint Proofs (`C1`–`C5`)

Executed inside stored procedure `sp_run_constraint_tests` with exit error handlers so every rejected write leaves the 270-row database untouched across repeated idempotent runs:

| Test ID | Invalid Action Attempted | Enforced Rule | Live MySQL 8.0.46 Result |
| :--- | :--- | :--- | :--- |
| **`C1`** | Insert invalid `Claim_Status = 'Aproved'` | `CHECK chk_claim_status` | **PASS** — Blocked (`MySQL Error 3819`) |
| **`C2`** | Insert negative `Billed_Amount = -$75.00` | `CHECK chk_claim_billed` | **PASS** — Blocked (`MySQL Error 3819`) |
| **`C3`** | Insert `Denied` claim with `Plan_Paid_Amount = $50.00` and `NULL` reason | `CHECK chk_claim_status_logic` | **PASS** — Blocked (`MySQL Error 3819`) |
| **`C4`** | Insert orphan claim referencing nonexistent `Member_ID = 999` | `FK fk_claim_member` | **PASS** — Blocked (`MySQL Error 1452`) |
| **`C5`** | Attempt `DELETE FROM Plan WHERE Plan_ID = 1` | `ON DELETE RESTRICT` | **PASS** — Blocked (`MySQL Error 1451`); `FINAL_VERIFY_TOTAL_ROWS = 270` |

---

## 3. Domain Benchmark Query Verification (`B1a`–`B4`)

| Benchmark | Target Synthetic Scenario | Verified Live Output |
| :--- | :--- | :--- |
| **`B1a` / `B1b`** | **Alex Morgan (`Member 101`, Plan 1)** — Remaining preventive visits & `D2750` crown eligibility | `D0120` 1/2 used (1 left), `D1110` 1/2 used (1 left), `D1206` 0/1 used (1 left); `$1,000.00` annual max, `$180.00` paid YTD, **`$820.00` remaining**, `$50.00` deductible, `50.00%` `D2750` insurer coinsurance (`Deductible_Applies = 1`) |
| **`B2a` / `B2b`** | **Casey Davis (`Member 104`, Plan 1)** — Denied claims & overall denial code totals | `Claim 5005` (`D0210`, `FREQ_LIMIT_EXCEEDED`, `$185.00`) and `Claim 5011` (`D6010`, `PLAN_EXCLUSION`, `$2,200.00`); 13 total denials distributed across all 6 codes |
| **`B3`** | **Prosthodontics across Plans 1, 3, and 6** | Confirms Plan 1 excludes `D6010` (`0.00%`), Plan 3 covers all 4 prosthodontic codes, and Plan 6 excludes all 4 prosthodontic codes (`0.00%`) |
| **`B4`** | **Late-Year Pending Timing Alert & Annual Cap Check** | **Taylor Smith (`Member 103`, Plan 3)** shows `$1,660.00` remaining max **plus `1` open pending crown (`Claim 5044`, `$1,250.00`)**; **Logan Wright (`Member 121`, Plan 6)** hit exact `$750.00 / $750.00` annual cap (`$0.00` remaining) |

---

## 4. `EXPLAIN` / `EXPLAIN ANALYZE` Index Profiling (`P1`–`P3`)

Informed by MySQL vs. PostgreSQL filtered-read benchmarks showing latency sensitivity under filtered queries and concurrent writes (Salunke & Ouda, 2024), four indexes were verified live on MySQL 8.0.46:

1. **Foreign-Key Stability Index (`idx_claim_member_fk (Member_ID)`):** Explicitly declared on `Claim` to resolve **InnoDB Error 1553** (which blocks dropping a secondary composite index if InnoDB implicitly relies on it to enforce `fk_claim_member`).
2. **Composite Denial Index (`P1` — `idx_claim_status_date (Claim_Status, Date_Of_Service)`):**
   - *Query:* H2 2026 Denied Claim Audit (`Claim_Status = 'Denied' AND Date_Of_Service >= '2026-07-01'`)
   - *Result:* Full table scan `ALL` (`100` rows, `0.0453 ms`) → `range` scan (`10` rows, `100%` filtered, `0.0267 ms`) — **90% fewer rows examined, 41% faster**
3. **Service Category Index (`P2` — `idx_procedure_service_category (Service_Category)`):**
   - *Query:* Plan 1 Prosthodontic coverage lookup joined with `Plan_Procedure`
   - *Result:* Full scan `ALL` (`20` rows, optimizer cost `2.95`) → `ref` lookup (`4` rows, `100%` filtered, cost `2.30`) — **80% fewer rows examined, 22% lower cost**
4. **Covering Member YTD Index (`P3` — `idx_claim_member_status_date (Member_ID, Claim_Status, Date_Of_Service, CDT_Code, Plan_Paid_Amount)`):**
   - *Query:* Member `104` Approved 2026 YTD totals
   - *Result:* `ref` lookup (`6` rows, `0.0185 ms`) → covering `range` scan with `Using index` (`4` rows, **`0` table lookups**, `0.0126 ms`) — **32% faster**

> **Engineering Note:** Sub-millisecond timings on a 100-claim synthetic table are treated as **execution-plan proofs** (confirming `ALL → range/ref/Using index` access transitions) rather than production latency guarantees; scale benchmarking at call-center volume remains part of future load testing.

Reproducible showcase scripts: [`sql/2_showcase_seed_sample.sql`](../sql/2_showcase_seed_sample.sql) and [`sql/3_constraint_and_benchmark_tests.sql`](../sql/3_constraint_and_benchmark_tests.sql).
