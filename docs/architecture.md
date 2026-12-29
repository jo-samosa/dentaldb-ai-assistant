# Architecture & Governance Guardrails

DentalDB separates **how an AI communicates** from **where authoritative benefit facts originate**. This document summarizes the verified relational design from ITEC 5020 alongside the polyglot tool-calling, RAG, and Two-Surface CSR UI architecture planned for ITEC 5025.

## 1. Two-Layer Privacy-by-Design Relational Separation

The live MySQL 8.0.46 InnoDB schema ([`sql/1_dentaldb_schema.sql`](../sql/1_dentaldb_schema.sql)) partitions five Third Normal Form (3NF) tables into two explicit governance tiers:

1. **Layer 1 — Non-PHI Policy & Benefit Reference Layer:** `Plan`, `Procedure_Code`, and `Plan_Procedure`. Stores general benefit schedules, standardized ADA/CDT codes across six service categories (`Preventive`, `Diagnostic`, `Restorative`, `Endodontics`, `Periodontics`, `Prosthodontics`), insurer coinsurance (`0.00%`–`100.00%`), annual frequency caps, and deductible flags.
2. **Layer 2 — PHI-Restricted Member & Claims Layer (Synthetic Data Only):** `Member` and `Claim`. Isolates individual synthetic identities and claim timelines behind stricter role-based access control (RBAC), caller-verified single-member scoping, and audit logging (Kim & Kim, 2025).

All five foreign keys enforce **`ON DELETE RESTRICT ON UPDATE CASCADE`** so retiring or revising a dental plan can never cascade-delete historical claim records, paired with **nine `CHECK` constraints** (including cross-column `chk_claim_status_logic`) stopping bad writes directly at the storage engine (Alderden et al., 2023).

## 2. Polyglot Persistence Division of Labor

| Workload | Authoritative Store | Rationale |
| :--- | :--- | :--- |
| Plan maximums, deductibles, coinsurance matrix, frequency caps, claim balances, denial codes | **MySQL 8.0.46 (InnoDB)** | Fixed-point `DECIMAL(10,2)` eliminates floating-point rounding drift; 3NF foreign keys and `CHECK` rules guarantee transactional integrity. |
| Unstructured policy exclusions, CDT clinical attachment checklists, denial resolution ladders, polymorphic attachments, historical `plan_snapshot`, call notes, AI audit logs | **MongoDB 7 (`$jsonSchema`)** | Accommodates optional/polymorphic fields (such as x-rays, periodontal charts, secondary Coordination of Benefits coverage, and appendable rework rules) without sparse NULL columns, while `$jsonSchema` prevents silent field typos. |

## 3. Core Architectural Pillars & Ten System Guardrails

1. **Deterministic Benefit Math:** Never compute remaining annual maximums, deductibles, or frequency balances inside LLM prose; invoke vetted, read-only Python `Decimal` tools backed by parameterized SQL.
2. **Mandatory Record Citations:** Cite exact `Plan_ID`, `Claim_ID`, `CDT_Code`, or policy `clause_id` values alongside every quoted figure.
3. **Honest Refusal Over Fabrication:** Explicitly report missing plan rules or unmapped codes rather than inferring or inventing coverage.
4. **Human Clinical Denial Authority:** Never autonomously issue clinical necessity denials; Utilization Management (UM) dental consultants retain sole clinical decision authority.
5. **Anti-Oversimplification & Caveat Preservation:** Preserve conditional limits, waiting periods, exclusions, and open pending-claim timing alerts rather than smoothing estimates into implied guarantees (St-Hilaire, 2025).
6. **Single-Member Caller-Verified Data Minimization:** In dental plans where one subscriber ID covers multiple dependents, a CSR completes standard caller verification first so every lookup fetches only the narrow fields required for that single verified individual—never an entire household profile.
7. **Source Provenance Tagging (Anti-Model-Collapse):** Stamp stored notes and audit logs with `source_origin` (`human_written` | `synthetic` | `ai_generated`) so AI outputs never contaminate future training corpora or degrade rare edge cases (Shumailov et al., 2024).
8. **Active Representative Verification:** Counter automation bias and deskilling (Al-Anezi, 2026) with side-by-side record citations, unverified-detail warning tags, `policy_recently_updated` banners, and scheduled spot-checks on denials and restrictive tiers.
9. **Hard-Coded Template-Layer Mandatory Disclaimers:** Attach fixed pre-authorization (`"not a guarantee of payment"`) and claim-denial (reconsideration, peer-to-peer, formal appeal, pending-claim timing) banners deterministically at the application/template layer outside LLM generation (St-Hilaire, 2025).
10. **Decoupled Data-Access Boundary:** Keep all MySQL and MongoDB query code in standalone Python modules isolated from AI orchestration wrappers so schema evolution (`Claim_Line`, `Member_Enrollment`) and AI library swaps remain independent (Selvanayagam et al., 2026).

## 4. Seven Read-Only Tool Contracts

Exposed to the function-calling model via strict Pydantic v2 JSON schemas (see starter implementation in [`prototype/dentaldb_service/`](../prototype/dentaldb_service/)):

1. `get_member_benefit_summary(member_id, as_of_date)` — Single-member scoped plan details, `annual_maximum`, `plan_paid_ytd`, `remaining_maximum`, `deductible_amount`, `pending_claims_count`, `pending_billed_total`, explicit `data_completeness_flag`, and template disclaimers.
2. `get_remaining_frequency(member_id, category_or_cdt, as_of_date)` — Resolves ADA service category or CDT code, counts finalized `Approved` claims within the active benefit year, and returns exact used vs. remaining allowances with cited `Claim_ID`s.
3. `search_plan_coverage(plan_id, category_or_keyword)` — Searches the `Plan_Procedure` matrix for covered and `0.00%` excluded procedures, attaching pre-authorization `"not a guarantee of payment"` disclaimer templates.
4. `get_claim_history(member_id, status)` — Single-member scoped claim records mapping `NULL` fields to safe explicit status text and distinguishing legitimately empty history from missing member IDs.
5. `search_policy_rules(plan_id, query)` — Plan-filtered semantic RAG retrieval over MongoDB `policy_chunks` returning verbatim policy text, `clause_id`, `effective_updated_at`, and `policy_recently_updated` flags (Amugongo et al., 2025).
6. `get_procedure_doc_requirements(cdt_code)` — Distinguishes mandatory vs. conditional clinical documentation per ADA/CDT code (for example, pre-op and post-op x-rays for `D2750`/`D2950` crown core build-ups; millimeter periodontal chart + chart notes + narrative for `D4341` scaling and root planing).
7. `get_denial_next_steps(denial_reason_code, cdt_code, caller_role)` — Maps MySQL `Denial_Reason_Code` to MongoDB `denial_resolution_paths`, returning audience-adapted caller guidance (surfacing UM peer-to-peer review ahead of formal appeals when eligible), deterministic disclaimer banners, and internal-only rep verification cues.

## 5. Two-Surface CSR Workspace Design

To prevent accidental promises or dropped legal disclaimers, the planned Streamlit CSR interface splits every response into two physically distinct panels:

- **Left Pane — Caller-Facing Summary:** Adapts phrasing via a `caller_role` toggle (`member` for plain-language cost guidance vs. `provider_billing` for CDT/reconsideration/peer-to-peer detail), displays cited record IDs, admits missing rules plainly, and renders hard-coded disclaimer footers deterministically below the summary.
- **Right Pane — Internal-Only Rep Checklist & Active Verification:** Surfaces private prompts never shown in caller-facing text—such as checking eligibility and prior history before discussing any **one-time administrative exception**, highlighting recently updated policies, and showing exact tool calls and MySQL/MongoDB record IDs side by side for active review.
