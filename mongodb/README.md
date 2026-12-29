# MongoDB Non-Relational Sidecar (ITEC 5025 Starter Blueprint)

In DentalDB's polyglot persistence architecture, **MySQL 8.0** remains the authoritative system of record for normalized benefit schedules, exact `DECIMAL(10,2)` balances, and `ON DELETE RESTRICT` referential integrity, while **MongoDB** handles unstructured and semi-structured dental support data that does not belong in sparse SQL columns.

## Scope & Status

- **ITEC 5020 Baseline:** Demonstrated a 30-record MongoDB sidecar (`Decimal128`, `ISODate`) validating polymorphic clinical attachments, multi-line procedure arrays, embedded historical `plan_snapshot` records, and schema-less operational notes.
- **ITEC 5025 Starter Script ([`init/01_dentaldb_collections_and_validators.js`](./init/01_dentaldb_collections_and_validators.js)):** Closes the governance gaps identified in the Week 10 Project Report by enforcing **`$jsonSchema` validation**, **unique & metadata-filter indexes**, **plan-scoped policy RAG chunks**, **rule-driven denial resolution paths**, and **`source_origin` provenance tagging**.

## Collections Initialized

| Collection | Purpose | Key Governance Controls |
| :--- | :--- | :--- |
| `policy_chunks` | Unstructured plan exclusions, waiting periods, and ADA/CDT documentation clauses for plan-filtered RAG | Unique `clause_id`, `plan_id` + `category` filter index, `effective_updated_at`, and `policy_recently_updated` active-review trigger |
| `denial_resolution_paths` | Rule-driven lookup keyed to MySQL `Claim.Denial_Reason_Code` | Unique `denial_reason_code`, `peer_to_peer_eligible` ordering, `caller_role_guidance` (`member` vs. `provider_billing`), `disclaimer_template_key`, and internal-only `internal_rep_exception_cue` |
| `claim_clinical_metadata` | Polymorphic clinical attachments (x-rays, periodontal charts, clinical narratives), historical `plan_snapshot`, and `schema_version` | Unique `claim_id` aligned to MySQL `Claim.Claim_ID`, `Decimal128` snapshot fields, appendable `rework_requirements[]` |
| `call_context_notes` | Free-form call summaries and operational storytelling | Strict `source_origin` enum (`human_written`, `synthetic`, `ai_generated`) preventing recursive model collapse |
| `ai_audit_logs` | Traceable QA audit log of tool invocations, record citations, disclaimer keys, and active-review flags | Strict `source_origin: "ai_generated"`, `verified_member_id`, `cited_record_ids`, and `review_flags` |

## Usage

Mounted automatically by [`docker-compose.yml`](../docker-compose.yml) on first container start, or run manually via `mongosh`:

```bash
mongosh "mongodb://localhost:27017/DentalDB" mongodb/init/01_dentaldb_collections_and_validators.js
```
