# ITEC 5025 Implementation Roadmap & Phase 2 Blueprint

This roadmap outlines the phased evolution from the live-verified **ITEC 5020** database foundation into a complete, tested Dental Insurance AI Virtual Assistant in **ITEC 5025: Application Development and AI**.

## Phased Delivery Plan

| Phase | Target Scope | Current Status | Key Deliverables |
| :--- | :--- | :--- | :--- |
| **Phase 1 — Data Foundation** | 5-table MySQL 8.0.46 3NF build, ETL validation, constraint proofs, indexing, AI model matrix | **MySQL Live-Verified** · MongoDB parity ready to execute | Verified `1_dentaldb_schema.sql`, 270-row synthetic data spec, `C1`–`C5` & `P1`–`P3` proofs, MongoDB `$jsonSchema` init script ([`mongodb/init/`](../mongodb/init/)) |
| **Phase 2 — Decoupled Deterministic Engine & 7-Table Schema** | Standalone FastAPI/SQLAlchemy/Decimal tool API + MongoDB 270-row sync + `Claim_Line` & `Member_Enrollment` | **Starter Scaffold Built** ([`prototype/`](../prototype/)) | 7 read-only Pydantic tool contracts, hard-coded disclaimer injector, SQLite/MySQL parity tests, isolated Phase 2 DDL blueprint ([`4_phase2_extensibility_blueprint.sql`](../sql/phase2/4_phase2_extensibility_blueprint.sql)) |
| **Phase 3 — AI Orchestrator, Plan-Filtered RAG & Two-Surface UI** | Hosted function-calling LLM/SLM + MongoDB vector/hybrid policy RAG + Streamlit CSR Workspace | **Planned (ITEC 5025)** | Modular LLM/SLM orchestration (Claude Sonnet/Haiku or GPT-4o/GPT-4o mini), incremental RAG re-indexing with `plan_id` filters, Two-Surface Streamlit UI, `ai_audit_logs` writer |
| **Phase 4 — Governance & Golden Evaluation Harness** | End-to-end automated synthetic regression & safety testing | **Planned (ITEC 5025)** | 25–30 prompt Golden Evaluation Harness verifying numeric, citation, disclaimer, privacy, and exception non-leakage targets |

---

## Phase 2 Seven-Table Relational Extensibility

Phase 1 intentionally stayed at **five normalized tables** (one procedure per `Claim` row, one active `Plan_ID` per `Member`) so initial bulk loads, foreign keys, and citation audits stayed direct and dependable. Phase 2 extends the schema without changing core benefit logic:

1. **Table #6 — `Member_Enrollment` (Temporal Bridge Table):** Moves `Plan_ID` off `Member` into `Member_Enrollment (Enrollment_ID, Member_ID, Plan_ID, Effective_Date, Termination_Date)` so historical benefit quotes resolve accurately against the plan active on `Service_Date` across multi-year renewals.
2. **Table #7 — `Claim_Line` (Header-Detail Pattern):** Splits `Claim` into a visit header (`Claim_ID`, `Member_ID`, `Service_Date`, `Submission_Date`, overall `Claim_Status`) linked 1-to-many with `Claim_Line (Claim_Line_ID, Claim_ID, CDT_Code, Billed_Amount, Plan_Paid_Amount, Line_Status, Denial_Reason_Code)` for multi-procedure dental visits.

See executable isolated DDL and multi-hop SQL join examples in [`sql/phase2/4_phase2_extensibility_blueprint.sql`](../sql/phase2/4_phase2_extensibility_blueprint.sql).

---

## Planned MongoDB & Data-Layer Upgrades

- **270-Row Polyglot Sync Contract:** Establish immutable shared identifiers (`Plan_ID`, `Member_ID`, `Claim_ID`, `CDT_Code`) and clear write-path ownership so MySQL and MongoDB sidecar records cannot drift.
- **Rolling Frequency Windows:** Expand calendar-year frequency checks to support `rolling_12_months`, `rolling_36_months`, `rolling_60_months`, and `lifetime` caps (realistic for full-mouth radiographs `D0210` and crown replacements `D2750`).
- **Query-Layer Completeness Flags:** Consistently return `complete` vs. `legitimately_empty` vs. `not_found` flags so the model never confuses a brand-new member with unsynced history.
- **Repeatable Restore Verification:** Run automated restore tests into an isolated staging schema before applying Phase 2 migrations.

---

## Golden Evaluation Harness Targets (25–30 Synthetic Test Cases)

Before trusting any conversational model output in ITEC 5025, every model/prompt revision will be gated against an automated synthetic evaluation suite covering multi-hop frequency/maximum math, prosthodontic exclusions, denial documentation checklists, missing-rule refusals, late-year pending claims, `member` vs. `provider_billing` framing, mixed routine + UM clinical escalations, and multi-turn single-member privacy isolation:

| Evaluation Metric | Target Threshold |
| :--- | :---: |
| Deterministic Numeric Accuracy (Balances & Frequencies) | **100%** |
| Valid Database / Policy Citation Accuracy | **100%** |
| Template-Layer Mandatory Disclaimer Presence | **100%** |
| Fabricated Benefit Rules or Coverage Hallucinations | **0%** |
| Dropped Mandatory Caveats or Pending-Claim Warnings | **0%** |
| Leakage of Internal Exception Cues into Caller-Facing Text | **0%** |
| Cross-Dependent / Cross-Member Leakage Across Multi-Turn Chats | **0%** |
