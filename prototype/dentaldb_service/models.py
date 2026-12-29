"""Strict Pydantic v2 schemas for DentalDB's 7 read-only tool contracts.

Enforces structured inputs/outputs, explicit data-completeness flags, source
provenance tagging (preventing recursive model collapse), and structural
separation between caller-facing summaries and internal-only rep checklists.
"""

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CallerRole(str, Enum):
    """Differentiates audience framing between members and dental offices."""

    MEMBER = "member"
    PROVIDER_BILLING = "provider_billing"


class SourceOrigin(str, Enum):
    """Mandatory provenance tag preventing AI outputs from contaminating future datasets."""

    HUMAN_WRITTEN = "human_written"
    SYNTHETIC = "synthetic"
    AI_GENERATED = "ai_generated"


class DataCompletenessFlag(str, Enum):
    """Distinguishes legitimately empty claim history from missing or unsynced records."""

    COMPLETE = "complete"
    LEGITIMATELY_EMPTY = "legitimately_empty"
    NOT_FOUND = "not_found"


class ClaimStatus(str, Enum):
    APPROVED = "Approved"
    PENDING = "Pending"
    DENIED = "Denied"


class MemberBenefitSummary(BaseModel):
    """Tool 1 output: Single verified member benefit balances + pending timing alerts."""

    model_config = ConfigDict(extra="forbid")

    member_id: int
    member_name: str
    plan_id: int
    plan_name: str
    as_of_date: date
    annual_maximum: Decimal
    plan_paid_ytd: Decimal
    remaining_maximum: Decimal
    deductible_amount: Decimal
    pending_claims_count: int = Field(ge=0)
    pending_billed_total: Decimal
    pending_timing_warning: Optional[str] = None
    data_completeness_flag: DataCompletenessFlag
    cited_record_ids: List[str]
    mandatory_disclaimers: List[str]


class FrequencyAllowanceItem(BaseModel):
    """Single CDT procedure's used vs. remaining annual allowance."""

    model_config = ConfigDict(extra="forbid")

    cdt_code: str
    procedure_description: str
    service_category: str
    insurer_coinsurance_pct: Decimal
    annual_frequency_limit: Optional[int]
    approved_used_ytd: int = Field(ge=0)
    remaining_visits: Optional[int]
    cited_claim_ids: List[int]


class RemainingFrequencyResponse(BaseModel):
    """Tool 2 output: Remaining annual frequency allowances for a verified member."""

    model_config = ConfigDict(extra="forbid")

    member_id: int
    plan_id: int
    as_of_date: date
    items: List[FrequencyAllowanceItem]
    data_completeness_flag: DataCompletenessFlag
    cited_record_ids: List[str]


class PlanCoverageItem(BaseModel):
    """Tool 3 item: Plan-by-procedure rule from the Plan_Procedure bridge."""

    model_config = ConfigDict(extra="forbid")

    plan_id: int
    plan_name: str
    cdt_code: str
    procedure_description: str
    service_category: str
    insurer_coinsurance_pct: Decimal
    annual_frequency_limit: Optional[int]
    deductible_applies: bool
    is_excluded: bool


class PlanCoverageResponse(BaseModel):
    """Tool 3 output: Plan coverage lookup with template-layer pre-auth disclaimer."""

    model_config = ConfigDict(extra="forbid")

    plan_id: int
    query_filter: str
    matches: List[PlanCoverageItem]
    cited_record_ids: List[str]
    mandatory_disclaimers: List[str]


class ClaimRecord(BaseModel):
    """Single procedure-level synthetic claim scoped to one verified member."""

    model_config = ConfigDict(extra="forbid")

    claim_id: int
    member_id: int
    cdt_code: str
    procedure_description: str
    date_of_service: date
    claim_status: ClaimStatus
    billed_amount: Decimal
    plan_paid_amount: Decimal
    denial_reason_code: Optional[str] = None
    status_display_note: str


class ClaimHistoryResponse(BaseModel):
    """Tool 4 output: Claim history strictly scoped to one verified member_id."""

    model_config = ConfigDict(extra="forbid")

    member_id: int
    claims: List[ClaimRecord]
    data_completeness_flag: DataCompletenessFlag
    cited_record_ids: List[str]


class PolicyRuleChunk(BaseModel):
    """Tool 5 item: Verbatim plan-filtered policy excerpt with recency flag."""

    model_config = ConfigDict(extra="forbid")

    clause_id: str
    plan_id: Optional[int]
    category: str
    title: str
    verbatim_text: str
    effective_updated_at: date
    policy_recently_updated: bool


class PolicyRulesResponse(BaseModel):
    """Tool 5 output: Plan-filtered RAG policy excerpts with citations."""

    model_config = ConfigDict(extra="forbid")

    plan_id: int
    query: str
    clauses: List[PolicyRuleChunk]
    data_completeness_flag: DataCompletenessFlag


class ProcedureDocRequirement(BaseModel):
    """Tool 6 output: Mandatory vs. conditional clinical attachments per CDT code."""

    model_config = ConfigDict(extra="forbid")

    cdt_code: str
    procedure_description: str
    mandatory_documents: List[str]
    conditional_documents: List[str]
    policy_clause_ids: List[str]


class CallerFacingSummary(BaseModel):
    """Left-pane CSR output safe to communicate to the verified caller."""

    model_config = ConfigDict(extra="forbid")

    caller_role: CallerRole
    headline: str
    explanation: str
    next_steps: List[str]
    cited_record_ids: List[str]
    mandatory_disclaimers: List[str]


class InternalRepChecklist(BaseModel):
    """Right-pane private CSR output — NEVER displayed in caller-facing text."""

    model_config = ConfigDict(extra="forbid")

    verification_prompts: List[str]
    exception_review_cues: List[str]
    peer_to_peer_workflow_available: bool
    um_escalation_required: bool
    policy_recently_updated_alert: bool
    source_origin: SourceOrigin = SourceOrigin.SYNTHETIC


class TwoSurfaceCSRResponse(BaseModel):
    """Tool 7 output: Structural Two-Surface split preventing exception auto-promising."""

    model_config = ConfigDict(extra="forbid")

    denial_reason_code: str
    cdt_code: str
    caller_facing_summary: CallerFacingSummary
    internal_rep_checklist: InternalRepChecklist
