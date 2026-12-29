# SQL Artifacts & Verification Scripts

All relational scripts target **MySQL Community Server 8.0** (`InnoDB`, `utf8mb4_unicode_ci`) using **100% synthetic, non-PHI dental benefit data**.

## File Provenance & Roles

| File | Status | Description |
| :--- | :--- | :--- |
| [`1_dentaldb_schema.sql`](./1_dentaldb_schema.sql) | **Verified Week 8 DDL (Verbatim)** | Exact five-table Third Normal Form (3NF) schema from Appendix A of the Week 10 Project Report: two privacy layers (Non-PHI policy tables vs. PHI-restricted synthetic member/claim tables), `ON DELETE RESTRICT / ON UPDATE CASCADE` across all 5 foreign keys, 9 `CHECK` constraints, and `idx_claim_member_fk`. |
| [`2_showcase_seed_sample.sql`](./2_showcase_seed_sample.sql) | **Reproducible Portfolio Showcase Seed** | Portable, transactional 270-row synthetic seed dataset faithfully reproducing every documented Week 8 specification: 6 plans, 20 ADA/CDT codes across 6 categories, complete 120-row `Plan_Procedure` matrix (including `0.00%` implant exclusions on Plans 1 & 5 and all prosthodontics excluded on Plan 6), 24 synthetic members (4 per plan), and 100 claims (78 Approved, 9 Pending, 13 Denied across 6 denial reason codes) matching all reported benchmark scenarios (`B1a`–`B4`). |
| [`3_constraint_and_benchmark_tests.sql`](./3_constraint_and_benchmark_tests.sql) | **Verification & Indexing Suite** | Idempotent MySQL 8.0 test harness executing non-destructive constraint proofs (`sp_run_constraint_tests` for `C1`–`C5` expecting MySQL Errors `3819`, `1452`, and `1451` while leaving 270 rows intact), domain benchmark queries (`B1a`–`B4`), and `EXPLAIN` verification for the 3 performance indexes (`P1`–`P3`). |
| [`phase2/4_phase2_extensibility_blueprint.sql`](./phase2/4_phase2_extensibility_blueprint.sql) | **Planned ITEC 5025 Phase 2 Blueprint** | Isolated seven-table 3NF schema blueprint adding `Member_Enrollment` (temporal plan history) and `Claim_Line` (header-detail multi-procedure claims) plus reference multi-hop SQL joins. |

## Running Locally

### Option 1: Docker Compose (Recommended)

From the repository root, start MySQL 8.0 and MongoDB 7 together (automatically runs `1_dentaldb_schema.sql` and `2_showcase_seed_sample.sql` on first boot):

```bash
docker compose up -d
```

Then execute the non-destructive constraint, benchmark, and index verification suite:

```bash
docker exec -i dentaldb-mysql mysql -uroot -pdentaldb_local_root < sql/3_constraint_and_benchmark_tests.sql
```

### Option 2: Local MySQL 8.0 Client or MySQL Workbench

Run the scripts in numbered order:

```bash
mysql -u root -p < sql/1_dentaldb_schema.sql
mysql -u root -p < sql/2_showcase_seed_sample.sql
mysql -u root -p < sql/3_constraint_and_benchmark_tests.sql
```

> **Note on Original Coursework Exports:** If you are syncing your local Week 8 archive (`2_dentaldb_import.sql`, `preprocess_dentaldb.ps1`, raw/cleaned CSVs, or `dentaldb_full_dump.sql`), you can drop them into `sql/` or a dedicated `etl/` folder without altering `1_dentaldb_schema.sql`.
