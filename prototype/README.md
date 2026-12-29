# ITEC 5025 Starter Scaffold: Decoupled Deterministic Benefit Engine

This starter module translates DentalDB's verified ITEC 5020 database foundation and Week 9–10 AI model architecture into a **clean, testable Python scaffold** ready for chatbot integration in **ITEC 5025: Application Development and AI**.

## Architectural Principles Demonstrated

1. **Zero Blind Text-to-SQL & Decoupled Data Boundary:** `db_queries.py` and `calculations.py` contain **zero LLM or AI framework imports**. Following Selvanayagam et al. (2026), isolating database access from AI orchestration prevents model-dependency debt and lets Phase 2 schema expansions (`Claim_Line`, `Member_Enrollment`) evolve without breaking chatbot tool wiring.
2. **Strict Schema Enforcement + Independent `Decimal` Verification:** Following Yang et al. (2026), every tool contract uses strict Pydantic v2 models paired with deterministic Python `decimal.Decimal` arithmetic (never floating-point math or LLM mental arithmetic).
3. **Hard-Coded Template-Layer Disclaimers:** `disclaimers.py` deterministically attaches mandatory pre-authorization (`"not a guarantee of payment"`) and claim-denial (reconsideration, peer-to-peer, formal appeal, pending-claim timing) banners **outside LLM text generation**, eliminating accidental omissions (St-Hilaire, 2025).
4. **Two-Surface CSR Response Separation:** `TwoSurfaceCSRResponse` structurally separates `caller_facing_summary` (safe to share with a member or dental office) from `internal_rep_checklist` (private verification cues such as checking eligibility for one-time administrative exceptions—never auto-promised to callers—and active-review banners countering automation bias per Al-Anezi, 2026).
5. **Single-Member Caller-Verified Scoping:** Every member and claim lookup requires an explicit verified `member_id`, enforcing HIPAA minimum-necessary isolation and returning explicit `DataCompletenessFlag` values (`COMPLETE`, `LEGITIMATELY_EMPTY`, `NOT_FOUND`) rather than ambiguous empty lists.

## Module Map

| Module | Responsibility |
| :--- | :--- |
| [`dentaldb_service/models.py`](./dentaldb_service/models.py) | Pydantic v2 contracts for the 7 read-only tools, `CallerRole`, `SourceOrigin`, and `TwoSurfaceCSRResponse` |
| [`dentaldb_service/disclaimers.py`](./dentaldb_service/disclaimers.py) | Hard-coded template-layer mandatory disclaimer banners |
| [`dentaldb_service/calculations.py`](./dentaldb_service/calculations.py) | Pure `Decimal` benefit balance math, pending-claim alerts, and Two-Surface response builders |
| [`dentaldb_service/db_queries.py`](./dentaldb_service/db_queries.py) | Standalone read-only repository (in-memory canonical synthetic store for zero-setup demos + parameterized MySQL SQL queries ready for SQLAlchemy/PyMySQL) |
| [`dentaldb_service/api.py`](./dentaldb_service/api.py) | FastAPI app exposing all 7 read-only tool endpoints |
| [`tests/test_benefit_engine.py`](./tests/test_benefit_engine.py) | Automated test suite verifying Alex Morgan, Casey Davis, Taylor Smith, Logan Wright, disclaimer guarantees, zero exception leakage, and peer-to-peer escalation ordering |

## Quick Start

```bash
cd prototype
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run the automated verification suite (zero external DB required)
python3 -m unittest discover -s tests -v

# Start the read-only FastAPI benefit tool service (interactive docs at /docs)
uvicorn dentaldb_service.api:app --host 127.0.0.1 --port 8000
```
