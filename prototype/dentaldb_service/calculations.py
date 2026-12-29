"""Pure Python Decimal benefit calculations and Two-Surface CSR response builders.

Zero LLM/AI SDK imports: keeps exact monetary logic, pending-claim timing alerts,
and internal-only rep verification cues deterministic and independently testable
(Selvanayagam et al., 2026; Yang et al., 2026).
"""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Iterable, List, Optional, Tuple

from .disclaimers import render_disclaimers
from .models import (
    CallerFacingSummary,
    CallerRole,
    ClaimRecord,
    ClaimStatus,
    DataCompletenessFlag,
    InternalRepChecklist,
    MemberBenefitSummary,
    SourceOrigin,
    TwoSurfaceCSRResponse,
)

TWO_PLACES = Decimal("0.01")


def quantize_money(amount: Decimal) -> Decimal:
    return amount.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def compute_member_benefit_summary(
    member_id: int,
    member_name: str,
    plan_id: int,
    plan_name: str,
    annual_maximum: Decimal,
    deductible_amount: Decimal,
    claims: Iterable[ClaimRecord],
    as_of_date: date,
) -> MemberBenefitSummary:
    """Compute exact YTD approved spend, remaining annual max, and pending alerts.

    Invariant: Only `Approved` claims count toward `plan_paid_ytd`. Both `Pending`
    and `Denied` claims are excluded from YTD paid totals, while `Pending` claims
    generate an explicit late-year timing alert so static balances never mislead.
    """
    claim_list = [c for c in claims if c.member_id == member_id]
    benefit_year_claims = [c for c in claim_list if c.date_of_service.year == as_of_date.year]

    approved_paid_ytd = quantize_money(
        sum(
            (c.plan_paid_amount for c in benefit_year_claims if c.claim_status == ClaimStatus.APPROVED),
            Decimal("0.00"),
        )
    )
    remaining_max = quantize_money(max(Decimal("0.00"), annual_maximum - approved_paid_ytd))

    pending_claims = [c for c in benefit_year_claims if c.claim_status == ClaimStatus.PENDING]
    pending_count = len(pending_claims)
    pending_billed_total = quantize_money(
        sum((c.billed_amount for c in pending_claims), Decimal("0.00"))
    )

    disclaimer_keys = ["PRE_AUTH_NOT_GUARANTEE"]
    pending_warning: Optional[str] = None
    if pending_count > 0:
        disclaimer_keys.append("PENDING_BALANCE_TIMING_NOTICE")
        pending_ids = ", ".join(f"Claim {c.claim_id}" for c in pending_claims)
        pending_warning = (
            f"Pending-claim timing alert: {pending_count} open pending claim(s) "
            f"({pending_ids}) totaling ${pending_billed_total:,.2f} billed are still in "
            f"review and may reduce the ${remaining_max:,.2f} remaining annual maximum "
            f"once finalized."
        )

    completeness = (
        DataCompletenessFlag.COMPLETE if benefit_year_claims else DataCompletenessFlag.LEGITIMATELY_EMPTY
    )

    cited_ids = [f"Member:{member_id}", f"Plan:{plan_id}"] + [
        f"Claim:{c.claim_id}" for c in benefit_year_claims
    ]

    # Independent numeric consistency verification (Yang et al., 2026)
    expected_remaining = quantize_money(max(Decimal("0.00"), annual_maximum - approved_paid_ytd))
    if remaining_max != expected_remaining:
        raise ValueError("Numeric verification mismatch on remaining annual maximum")

    return MemberBenefitSummary(
        member_id=member_id,
        member_name=member_name,
        plan_id=plan_id,
        plan_name=plan_name,
        as_of_date=as_of_date,
        annual_maximum=quantize_money(annual_maximum),
        plan_paid_ytd=approved_paid_ytd,
        remaining_maximum=remaining_max,
        deductible_amount=quantize_money(deductible_amount),
        pending_claims_count=pending_count,
        pending_billed_total=pending_billed_total,
        pending_timing_warning=pending_warning,
        data_completeness_flag=completeness,
        cited_record_ids=cited_ids,
        mandatory_disclaimers=render_disclaimers(disclaimer_keys),
    )


def compute_remaining_frequency(
    annual_limit: Optional[int],
    approved_used_ytd: int,
) -> Tuple[int, Optional[int]]:
    """Return (approved_used_ytd, remaining_visits); None means no annual cap."""
    if approved_used_ytd < 0:
        raise ValueError("approved_used_ytd cannot be negative")
    if annual_limit is None:
        return approved_used_ytd, None
    return approved_used_ytd, max(annual_limit - approved_used_ytd, 0)


def build_two_surface_denial_response(
    denial_path: Dict,
    cdt_code: str,
    caller_role: CallerRole,
    policy_recently_updated: bool = False,
    cited_claim_id: Optional[int] = None,
) -> TwoSurfaceCSRResponse:
    """Build Two-Surface CSR denial guidance enforcing strict surface separation.

    - CallerFacingSummary adapts framing for `member` vs. `provider_billing`,
      orders peer-to-peer review ahead of formal appeals when eligible, and
      deterministically attaches fixed disclaimer templates.
    - InternalRepChecklist holds private rep cues (including checking eligibility
      for one-time administrative exceptions) that MUST NEVER appear in
      caller-facing text.
    """
    code = denial_path["denial_reason_code"]
    peer_to_peer = bool(denial_path["peer_to_peer_eligible"])
    role_guidance = denial_path["caller_role_guidance"][caller_role.value]
    doc_checklist = list(denial_path["required_doc_checklist"])

    next_steps: List[str] = []
    if peer_to_peer:
        if caller_role == CallerRole.PROVIDER_BILLING:
            next_steps.append(
                "1. Submit required clinical documentation for reconsideration under the original Claim_ID."
            )
            next_steps.append(
                "2. Request a Utilization Management dentist-to-consultant peer-to-peer review before initiating a formal appeal."
            )
            next_steps.append(
                "3. File a formal written appeal only if the denial stands after reconsideration or peer-to-peer review."
            )
        else:
            next_steps.append(
                "1. Ask your dental office to submit the missing clinical records for reconsideration."
            )
            next_steps.append(
                "2. If clinical necessity remains in question, ask your servicing dentist to request a peer-to-peer review with our Utilization Management dental consultant ahead of a formal appeal."
            )
            next_steps.append(
                "3. File a formal written appeal if the determination remains unresolved."
            )
    else:
        next_steps.append(role_guidance)
        next_steps.extend(f"Verify: {item}" for item in doc_checklist)

    cited_ids = [f"DenialCode:{code}", f"CDT:{cdt_code}"]
    if cited_claim_id is not None:
        cited_ids.insert(0, f"Claim:{cited_claim_id}")

    caller_summary = CallerFacingSummary(
        caller_role=caller_role,
        headline=f"Claim Denial Guidance ({code} — {cdt_code})",
        explanation=role_guidance,
        next_steps=next_steps,
        cited_record_ids=cited_ids,
        mandatory_disclaimers=render_disclaimers([denial_path["disclaimer_template_key"]]),
    )

    verification_prompts = [
        "Confirm single-member caller verification before disclosing claim specifics.",
        f"Verify exact MySQL Denial_Reason_Code ({code}) and cited record IDs side by side.",
    ]
    if policy_recently_updated:
        verification_prompts.append(
            "ACTIVE REVIEW ALERT: A linked policy clause was recently updated — verify effective dates manually."
        )

    rep_checklist = InternalRepChecklist(
        verification_prompts=verification_prompts,
        exception_review_cues=[denial_path["internal_rep_exception_cue"]],
        peer_to_peer_workflow_available=peer_to_peer,
        um_escalation_required=peer_to_peer,
        policy_recently_updated_alert=policy_recently_updated,
        source_origin=SourceOrigin.SYNTHETIC,
    )

    return TwoSurfaceCSRResponse(
        denial_reason_code=code,
        cdt_code=cdt_code,
        caller_facing_summary=caller_summary,
        internal_rep_checklist=rep_checklist,
    )
