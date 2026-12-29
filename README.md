# DentalDB — Dental Insurance AI Virtual Assistant Foundation

![MySQL 8.0](https://img.shields.io/badge/MySQL-8.0.46%20InnoDB-4479A1?logo=mysql&logoColor=white)
![MongoDB 7](https://img.shields.io/badge/MongoDB-7%20RAG%20Sidecar-47A248?logo=mongodb&logoColor=white)
![Python FastAPI](https://img.shields.io/badge/Python-FastAPI%20%2B%20Pydantic%20v2-009688?logo=fastapi&logoColor=white)
![Schema](https://img.shields.io/badge/Schema-3NF%20Privacy--by--Design-1F2937)
![Data Policy](https://img.shields.io/badge/Data-100%25%20Synthetic%20Non--PHI-0D9488)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

**Capstone Report (PDF):** [`Samosa_Jo_Week10_Project_Report.pdf`](./docs/report/Samosa_Jo_Week10_Project_Report.pdf) · **Architecture:** [`docs/architecture.md`](./docs/architecture.md) · **AI Model Matrix:** [`docs/ai_model_evaluation.md`](./docs/ai_model_evaluation.md) · **Verification Log:** [`docs/verification_and_benchmarks.md`](./docs/verification_and_benchmarks.md) · **ITEC 5025 Roadmap:** [`docs/roadmap_itec5025.md`](./docs/roadmap_itec5025.md)

**DentalDB** *(working title)* is a privacy-by-design relational database foundation and polyglot AI virtual assistant architecture built across **ITEC 5020: Database Development and AI** (Capella University) heading into **ITEC 5025: Application Development and AI**.

In remote dental benefit administration, legacy single-field lookup tools reliably retrieve isolated fields such as an annual maximum or standard deductible, yet struggle when a customer service representative (CSR) must join contract schedules, frequency limits, finalized year-to-date totals, open pending claims, and ADA/CDT clinical documentation rules during a single live call. DentalDB solves that gap by separating **natural-language interpretation** (function-calling LLM/SLM + plan-filtered RAG) from **authoritative financial truth** (verified MySQL 8.0 3NF tables and deterministic `Decimal` tools), bounded by active human CSR verification and human Utilization Management (UM) denial authority.

---

## Relational Schema & Privacy-by-Design ERD

DentalDB organizes **five normalized (3NF) InnoDB tables** across two explicit privacy layers:
- **Layer 1 — Non-PHI Policy & Benefit Reference Layer:** `Plan`, `Procedure_Code`, and the composite-key `Plan_Procedure` bridge table (storing insurer coinsurance from `0.00%` to `100.00%`, annual frequency caps, and deductible flags).
- **Layer 2 — PHI-Restricted Member & Claims Layer (Synthetic Data Only):** `Member` and `Claim` isolated for role-based access control (RBAC), single-member caller-verified lookup scoping, and audit logging.

![DentalDB Finalized Five-Table Privacy-by-Design Entity-Relationship Diagram](./docs/assets/figure1_dentaldb_erd.png)

| Layer | Table | Keys & Core Attributes | Enforced MySQL 8.0.46 Safeguards |
| :--- | :--- | :--- | :--- |
| **Layer 1 (Non-PHI)** | `Plan` | `PK: Plan_ID`; `Plan_Name`, `Annual_Maximum`, `Deductible_Amount` | `NOT NULL`, `DECIMAL(10,2)`, `CHECK >= 0.00` |
| **Layer 1 (Non-PHI)** | `Procedure_Code` | `PK: CDT_Code`; `Procedure_Description`, `Service_Category` | `CHECK` across 6 ADA categories + `idx_procedure_service_category` |
| **Layer 1 (Non-PHI)** | `Plan_Procedure` | `PK/FK: (Plan_ID, CDT_Code)`; `Standard_Coinsurance`, `Annual_Frequency_Limit`, `Deductible_Applies` | `CHECK 0.00..100.00` insurer share; `NULL` or `> 0` frequency; `ON DELETE RESTRICT` |
| **Layer 2 (PHI-Restricted)** | `Member` | `PK: Member_ID`; `First_Name`, `Last_Name`; `FK: Plan_ID` | `ON DELETE RESTRICT / ON UPDATE CASCADE`; caller-verified single-member scoping |
| **Layer 2 (PHI-Restricted)** | `Claim` | `PK: Claim_ID`; `FK: Member_ID, CDT_Code`; `Date_Of_Service`, `Claim_Status`, `Billed_Amount`, `Plan_Paid_Amount`, `Denial_Reason_Code` | 4 `CHECK` rules (incl. cross-column `chk_claim_status_logic`); `ON DELETE RESTRICT`; `idx_claim_member_fk`, status/date & covering indexes |

Full verbatim DDL: [`sql/1_dentaldb_schema.sql`](./sql/1_dentaldb_schema.sql)

---

## Polyglot AI Virtual Assistant Architecture

Instead of blind Text-to-SQL or fine-tuning models on changing policy manuals, DentalDB separates language interpretation from exact benefit calculations and injects legally sensitive disclaimers deterministically outside LLM generation.

```mermaid
flowchart TB
    Caller["CSR Prompt<br/>(Single Verified Member_ID + Caller Role: member | provider_billing)"]
    Orch["Function-Calling LLM / SLM Orchestrator<br/>(Intent Parsing & Citation Synthesis — Zero Raw SQL)"]
    Tools["Decoupled Deterministic Benefit API<br/>(Standalone FastAPI + SQLAlchemy + Python Decimal)"]
    MySQL[("MySQL 8.0.46 (System of Record)<br/>5 Tables 3NF | ON DELETE RESTRICT | 9 CHECK Rules")]
    Mongo[("MongoDB 7 Sidecar ($jsonSchema)<br/>policy_chunks | denial_resolution_paths<br/>claim_clinical_metadata | ai_audit_logs")]
    Disc["Template-Layer Disclaimer Engine<br/>(Hard-Coded Pre-Auth & Denial Banners Outside LLM)"]
    Left["Left Pane: Caller-Facing Summary<br/>(Role-Adapted Framing + Citations + Mandatory Disclaimers)"]
    Right["Right Pane: Internal-Only Rep Checklist<br/>(Exception Verification Cues + Peer-to-Peer Triggers + Recent Policy Alerts)"]

    Caller --> Orch
    Orch -->|"7 Read-Only Pydantic Tool Contracts"| Tools
    Orch -->|"Plan-Filtered Semantic RAG"| Mongo
    Tools -->|"Parameterized Single-Member SQL"| MySQL
    Tools -->|"Denial Paths & Clinical Metadata"| Mongo
    Tools --> Disc
    Orch --> Left
    Disc --> Left
    Tools --> Right
    Mongo --> Right
```

See [`docs/architecture.md`](./docs/architecture.md) for all **10 system guardrails**, the **7 read-only tool contracts**, and the **Two-Surface CSR UI** design.

---

## Live-Verified MySQL 8.0.46 Outcomes (ITEC 5020 Week 8)

All database schema constraints, ETL transformations, domain benchmarks, and `EXPLAIN ANALYZE` query plans were verified live against MySQL Community Server 8.0.46 using a balanced **270-row synthetic dataset** (6 plans, 20 ADA/CDT codes across 6 categories, complete 120-row coverage matrix, 24 synthetic members at 4 per tier, and 100 claims spanning 78 Approved, 9 Pending, and 13 Denied across 6 standardized denial codes):

| Verification Stage | Scope Tested | Verified Live Outcome | Operational Impact |
| :--- | :--- | :--- | :--- |
| **Automated ETL Pipeline** | 279 raw synthetic rows across 5 CSVs | **270 clean rows** (`6 + 20 + 120 + 24 + 100`); 154 field fixes, 5 duplicates dropped, 4 invalid/orphan rows rejected; **0 errors** | Blocks malformed currency, inconsistent dates, typos, duplicates, and negative charges pre-load |
| **Transactional Load** | Parent-to-child transactional SQL import | Exit code `0`; 0 missing coverage pairs; 0 orphans; 0 members over `Annual_Maximum` | Guarantees repeatable 270-row builds across machines regardless of `secure_file_priv` locks |
| **Constraint Proofs (`C1`–`C5`)** | Non-destructive `sp_run_constraint_tests` | **5/5 PASS** (MySQL Errors `3819`, `1452`, `1451`); 270 rows preserved across re-runs | Proves `CHECK` rules and `ON DELETE RESTRICT` actively reject bad writes and plan deletions |
| **Composite Index `P1`** | `idx_claim_status_date` (H2 2026 denials) | `ALL` 100 rows (`0.0453 ms`) → `range` 10 rows (`0.0267 ms`, **41% faster**) | Accelerates denial trend audits and live call-center denial lookups |
| **Category Index `P2`** | `idx_procedure_service_category` (Prosthodontics) | `ALL` 20 rows (cost `2.95`) → `ref` 4 rows (cost `2.30`, **22% lower cost**) | Speeds category-level coverage and exclusion lookups across plan tiers |
| **Covering Index `P3`** | `idx_claim_member_status_date` (Member 104 YTD) | 6-row `ref` (`0.0185 ms`) → 4-row covering `range` (`0.0126 ms`, **32% faster, 0 table lookups**) | Computes approved YTD balances and visit counts directly from the index |

Full breakdown of `C1`–`C5`, `B1a`–`B4` benchmarks (Alex Morgan, Casey Davis, Taylor Smith pending-crown timing alert, Logan Wright `$750` cap), and InnoDB Error `1553` resolution: [`docs/verification_and_benchmarks.md`](./docs/verification_and_benchmarks.md).

---

## AI Model Selection Summary

| Model Category | Decision & Candidate Models | Database & Application Role | Domain Justification |
| :--- | :--- | :--- | :--- |
| **NLP: Function-Calling LLM & SLM** | **Selected:** Hosted Claude Sonnet / GPT-4o; SLM benchmarking with Claude Haiku / GPT-4o mini | Invokes standalone FastAPI / SQLAlchemy / `Decimal` tools over MySQL | Interprets layered caller phrasing without raw SQL generation; pairs schema checks with exact `Decimal` math |
| **Neural Embeddings + RAG** | **Selected** (Fine-Tuning **Rejected**) | Plan-filtered MongoDB `policy_chunks` & `denial_resolution_paths` | Grounds verbatim CDT documentation rules & exclusions with citations while avoiding up to 87% fine-tuning memorization and annual policy staleness |
| **Supervised ML Classification** | **Deferred to Phase 2** (Advisory only); Predictive denial ML **Excluded** | Optional transparent `scikit-learn` missing-paperwork flagger | Flags potentially incomplete major claims transparently while excluding opaque coverage-denial models |
| **Computer Vision & Opaque Networks** | **Deferred / Excluded** | Excluded from quoting; UM dental consultants retain full clinical denial authority | Avoids 56.5% patient-level panoramic x-ray error rates and keeps every quote auditable |

Full literature-grounded justification: [`docs/ai_model_evaluation.md`](./docs/ai_model_evaluation.md) and [`docs/references.md`](./docs/references.md).

---

## Repository Structure

```text
dentaldb-ai-assistant/
├── docker-compose.yml                              # Unified MySQL 8.0 + MongoDB 7 local stack
├── .env.example                                    # Safe non-secret local environment template
├── docs/
│   ├── assets/figure1_dentaldb_erd.png             # Finalized 5-table Privacy-by-Design ERD
│   ├── report/Samosa_Jo_Week10_Project_Report.pdf  # Complete 22-page APA 7 Capstone Report
│   ├── architecture.md                             # Polyglot architecture, 10 guardrails, 7 tools, Two-Surface UI
│   ├── ai_model_evaluation.md                      # Comparative AI model evaluation & justification
│   ├── verification_and_benchmarks.md              # Week 8 ETL, C1-C5 proofs, B1-B4 benchmarks, P1-P3 EXPLAIN
│   ├── roadmap_itec5025.md                         # Phase 1-4 build roadmap, 7-table Phase 2 & Golden Eval Harness
│   └── references.md                               # 17 verified 2023-2026 APA 7 peer-reviewed & legal references
├── sql/
│   ├── 1_dentaldb_schema.sql                       # Exact verbatim Week 8 / Appendix A MySQL 8.0 DDL
│   ├── 2_showcase_seed_sample.sql                  # Reproducible 270-row synthetic showcase seed (B1-B4 exact match)
│   ├── 3_constraint_and_benchmark_tests.sql        # Idempotent C1-C5 constraint proofs, B1-B4 queries, P1-P3 EXPLAIN
│   └── phase2/4_phase2_extensibility_blueprint.sql # ITEC 5025 7-table blueprint (Member_Enrollment + Claim_Line)
├── mongodb/
│   └── init/01_dentaldb_collections_and_validators.js # $jsonSchema validators, indexes, RAG & source_origin seeds
└── prototype/                                      # Decoupled ITEC 5025 FastAPI + Pydantic v2 starter scaffold
    ├── dentaldb_service/                           # models, disclaimers, Decimal calculations, db_queries, api
    └── tests/test_benefit_engine.py                # Automated unit tests (zero external DB required)
```

---

## Quick Start

### 1. Boot MySQL 8.0 + MongoDB 7 via Docker Compose

```bash
cp .env.example .env
docker compose up -d
```

MySQL automatically loads [`sql/1_dentaldb_schema.sql`](./sql/1_dentaldb_schema.sql) and [`sql/2_showcase_seed_sample.sql`](./sql/2_showcase_seed_sample.sql) (270 validated synthetic rows), while MongoDB initializes `$jsonSchema` validators and reference collections from [`mongodb/init/01_dentaldb_collections_and_validators.js`](./mongodb/init/01_dentaldb_collections_and_validators.js).

### 2. Run the Non-Destructive SQL Verification & Indexing Suite

```bash
docker exec -i dentaldb-mysql mysql -uroot -pdentaldb_local_root < sql/3_constraint_and_benchmark_tests.sql
```

### 3. Run the ITEC 5025 Decoupled Python Starter Scaffold & Tests

```bash
cd prototype
python3 -m unittest discover -s tests -v
uvicorn dentaldb_service.api:app --host 127.0.0.1 --port 8000
```

Interactive OpenAPI documentation for all **7 read-only tool contracts** is available at `http://127.0.0.1:8000/docs`.

---

## Ethical, Privacy & Scope Boundaries

- **100% Synthetic Non-PHI Data:** All member names, identifiers, and claim timelines in this repository are strictly fictitious. Synthetic data reduces development exposure but does not by itself prove HIPAA legal compliance or eliminate proxy bias (Nisevic et al., 2025).
- **Internal CSR Review-First Tool:** Designed strictly as an internal support assistant where a human representative reviews cited facts before quoting a caller.
- **Human Clinical Authority:** Utilization Management (UM) dental consultants retain sole authority over clinical necessity denials; no predictive model or LLM autonomously denies dental care.
- **ITEC 5025 Continuity:** Planned Phase 2 upgrades—including `Claim_Line`, `Member_Enrollment`, MongoDB 270-row parity, Streamlit Two-Surface UI, and the 25–30 case Golden Evaluation Harness—are tracked in [`docs/roadmap_itec5025.md`](./docs/roadmap_itec5025.md).
