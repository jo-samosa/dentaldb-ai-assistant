"""Read-only FastAPI benefit tool service for DentalDB (ITEC 5025 starter scaffold).

Exposes seven vetted, deterministic tool contracts designed for function-calling
LLMs and SLMs — eliminating blind Text-to-SQL and enforcing template-layer
disclaimers plus Two-Surface CSR separation.
"""

from datetime import date
from typing import Optional

from fastapi import FastAPI, HTTPException, Query

from .db_queries import DentalDBReadRepository
from .models import (
    CallerRole,
    ClaimHistoryResponse,
    ClaimStatus,
    MemberBenefitSummary,
    PlanCoverageResponse,
    PolicyRulesResponse,
    ProcedureDocRequirement,
    RemainingFrequencyResponse,
    TwoSurfaceCSRResponse,
)

app = FastAPI(
    title="DentalDB Deterministic Benefit Tool API",
    version="0.1.0",
    description=(
        "Read-only ITEC 5025 starter API exposing DentalDB's seven vetted tool contracts "
        "with strict single-member scoping, exact Decimal arithmetic, template-layer "
        "mandatory disclaimers, and Two-Surface CSR response separation (synthetic data only)."
    ),
)

repo = DentalDBReadRepository()


@app.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "mode": "read_only_deterministic_tools",
        "phi_policy": "synthetic_non_phi_only",
    }


@app.get("/tools/member-benefit-summary", response_model=MemberBenefitSummary)
def tool_member_benefit_summary(
    member_id: int = Query(..., description="Single caller-verified synthetic Member_ID"),
    as_of_date: date = Query(default=date(2026, 12, 1)),
) -> MemberBenefitSummary:
    summary = repo.get_member_benefit_summary(member_id=member_id, as_of_date=as_of_date)
    if summary is None:
        raise HTTPException(status_code=404, detail=f"Verified Member_ID {member_id} not found.")
    return summary


@app.get("/tools/remaining-frequency", response_model=RemainingFrequencyResponse)
def tool_remaining_frequency(
    member_id: int = Query(..., description="Single caller-verified synthetic Member_ID"),
    category_or_cdt: str = Query(..., description="ADA Service_Category or CDT_Code (e.g. Preventive, D0120)"),
    as_of_date: date = Query(default=date(2026, 12, 1)),
) -> RemainingFrequencyResponse:
    result = repo.get_remaining_frequency(
        member_id=member_id, category_or_cdt=category_or_cdt, as_of_date=as_of_date
    )
    if result is None:
        raise HTTPException(status_code=404, detail=f"Verified Member_ID {member_id} not found.")
    return result


@app.get("/tools/plan-coverage", response_model=PlanCoverageResponse)
def tool_plan_coverage(
    plan_id: int = Query(..., description="Enrolled Plan_ID (non-PHI reference lookup)"),
    category_or_keyword: str = Query(..., description="Service category, CDT code, or keyword"),
) -> PlanCoverageResponse:
    result = repo.search_plan_coverage(plan_id=plan_id, category_or_keyword=category_or_keyword)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Plan_ID {plan_id} not found.")
    return result


@app.get("/tools/claim-history", response_model=ClaimHistoryResponse)
def tool_claim_history(
    member_id: int = Query(..., description="Single caller-verified synthetic Member_ID"),
    status: Optional[ClaimStatus] = Query(default=None),
) -> ClaimHistoryResponse:
    return repo.get_claim_history(member_id=member_id, status=status)


@app.get("/tools/policy-rules", response_model=PolicyRulesResponse)
def tool_policy_rules(
    plan_id: int = Query(..., description="Plan_ID metadata filter for RAG retrieval"),
    query: str = Query(..., description="Search phrase for unstructured policy clauses"),
) -> PolicyRulesResponse:
    return repo.search_policy_rules(plan_id=plan_id, query=query)


@app.get("/tools/procedure-doc-requirements", response_model=ProcedureDocRequirement)
def tool_procedure_doc_requirements(
    cdt_code: str = Query(..., description="ADA/CDT code (e.g. D2750, D2950, D4341)"),
) -> ProcedureDocRequirement:
    req = repo.get_procedure_doc_requirements(cdt_code=cdt_code)
    if req is None:
        raise HTTPException(
            status_code=404,
            detail=f"No clinical documentation requirement record found in database for {cdt_code}.",
        )
    return req


@app.get("/tools/denial-next-steps", response_model=TwoSurfaceCSRResponse)
def tool_denial_next_steps(
    denial_reason_code: str = Query(..., description="Standardized MySQL Denial_Reason_Code"),
    cdt_code: str = Query(..., description="Denied ADA/CDT procedure code"),
    caller_role: CallerRole = Query(default=CallerRole.MEMBER),
    plan_id: Optional[int] = Query(default=None),
    cited_claim_id: Optional[int] = Query(default=None),
) -> TwoSurfaceCSRResponse:
    response = repo.get_denial_next_steps(
        denial_reason_code=denial_reason_code,
        cdt_code=cdt_code,
        caller_role=caller_role,
        plan_id=plan_id,
        cited_claim_id=cited_claim_id,
    )
    if response is None:
        raise HTTPException(
            status_code=404,
            detail=f"No denial resolution path mapped for {denial_reason_code}.",
        )
    return response
