# AI Model Selection & Evaluation Matrix

DentalDB's AI architecture follows a disciplined rule: **pair language models strictly with tasks suited to natural-language interpretation and grounded synthesis, while keeping exact dollar math, frequency counting, mandatory disclaimers, and clinical denial authority outside unconstrained model generation.**

## Comparative Model Evaluation

| Model Category | Candidate Models & Status | Database & Application Layer | Evidence-Based Dental Domain Justification |
| :--- | :--- | :--- | :--- |
| **NLP: Function-Calling LLM & SLM** | **Selected:** Hosted Claude Sonnet or GPT-4o; SLM benchmarking with Claude Haiku or GPT-4o mini | Standalone FastAPI + SQLAlchemy + Python `Decimal` tools over MySQL 8.0 (hosted API for synthetic development; private internal hosting deferred until any future real-PHI phase) | Handles layered multi-hop phrasing without raw Text-to-SQL join risks. Strict JSON/Pydantic schemas eliminate formatting failures while independent application-level `Decimal` checks ensure numeric stability (Yang et al., 2026). SLMs provide scalable, resource-efficient options for routine benefit summaries under tighter privacy controls (Garg et al., 2026). |
| **Neural Embeddings + RAG (vs. Fine-Tuning)** | **Selected:** Pre-trained dense embeddings + plan-filtered MongoDB RAG (**Fine-Tuning Rejected**) | Planned PyMongo + modular retrieval wrappers over MongoDB `policy_chunks` and `denial_resolution_paths` | Retrieves verbatim ADA/CDT documentation rules (x-rays, periodontal charts) and exclusions with clause citations. Avoids fine-tuning's severe privacy and staleness risks—adapted medical LLMs retained up to **87% memorized text** across fine-tuning stages (Li et al., 2026)—and refreshes cleanly on annual benefit updates via plan-level metadata filters and incremental re-indexing (Amugongo et al., 2025). |
| **Supervised ML Classification** | **Deferred to Phase 2** (Advisory only); Predictive denial ML & regression **Excluded** | Optional transparent `scikit-learn` missing-attachment flagger reading structured claim fields and attachment flags | Exact annual maximums and frequency limits require relational queries rather than statistical regression. Opaque predictive coverage-denial systems (such as Medicare Advantage `nH Predict` deployments) triggered litigation and high overturned-appeal rates by overriding clinical judgment (Mello & Rose, 2024). Any future ML stays read-only, transparent, and strictly advisory. |
| **Computer Vision & Opaque Decision Networks** | **Computer Vision Deferred**; Opaque decision networks **Excluded** | Excluded from quoting; Utilization Management (UM) dental consultants retain full clinical denial authority | Panoramic dental radiograph AI recorded high per-tooth detection (94.9%–99.9%) alongside only **56.5% patient-level error-free accuracy**, meaning errors occurred on nearly half of full patient scans (Kazimierczak et al., 2026). Relying on CDT documentation checklists and human UM dental consultants keeps benefit reviews safe and auditable. |

## Framework Decoupling & Technical Debt Prevention

Healthcare compliance RAG implementations commonly combine open-source Python components such as LangChain and Streamlit (Waikar et al., 2026). However, an empirical study of **477 software repositories** found that LLM applications frequently accumulate persistent model-dependency and workaround technical debt inside heavy all-in-one frameworks (Selvanayagam et al., 2026).

To avoid coupling database truth to rapidly changing AI SDKs, DentalDB's ITEC 5025 build enforces a **modular Python stack**:
- **Standalone Data Layer:** FastAPI, SQLAlchemy, Python standard-library `Decimal`, and PyMongo live in isolated modules with zero AI framework imports (demonstrated in [`prototype/dentaldb_service/`](../prototype/dentaldb_service/)).
- **Thin Modular AI Orchestration:** Hosted function-calling LLM/SLM wrappers and plan-filtered RAG retrieval call the standalone data layer via strict Pydantic v2 contracts.
- **Automated Verification & Two-Surface UI:** `pytest`/`unittest` validates numeric, disclaimer, and scoping invariants independently before wiring the Streamlit two-panel CSR workspace.

## Legal & Ethical Guardrails Behind Model Boundaries

- **Preventing Negligent Misrepresentation:** In *Moffatt v. Air Canada*, a customer-facing chatbot invented a bereavement discount policy that contradicted written company rules, resulting in negligent misrepresentation liability (St-Hilaire, 2025). Hard-coding mandatory pre-authorization and denial disclaimers outside model generation ensures conditional policy warnings are never dropped.
- **Countering Proxy Bias & Automation Bias:** Synthetic data removes real PHI during development without eliminating proxy patterns across restrictive tiers or denial histories (Nisevic et al., 2025). Pairing side-by-side citations, `policy_recently_updated` banners, and periodic spot-checks mitigates automation bias and CSR deskilling (Al-Anezi, 2026).
- **Preventing Model Collapse:** Enforcing a `source_origin` provenance field (`human_written` | `synthetic` | `ai_generated`) keeps saved AI summaries separated from future training corpora (Shumailov et al., 2024).
