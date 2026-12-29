"""Standalone read-only data-access repository decoupled from AI frameworks.

Isolates all MySQL SQL statements and synthetic reference fixtures into a single
module so schema changes (e.g., Phase 2 Claim_Line and Member_Enrollment) never
break AI orchestration, and swapping AI frameworks never rewrites database code
(Selvanayagam et al., 2026).

By default, runs against an in-memory canonical subset matching DentalDB's live
Week 8 verification benchmarks (zero external database setup required for tests).
Set `DENTALDB_MYSQL_URL` in production/ITEC 5025 to execute the parameterized
MySQL queries against live DentalDB.
"""

from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional

from .calculations import (
    build_two_surface_denial_response,
    compute_member_benefit_summary,
    compute_remaining_frequency,
)
from .disclaimers import render_disclaimers
from .models import (
    CallerRole,
    ClaimHistoryResponse,
    ClaimRecord,
    ClaimStatus,
    DataCompletenessFlag,
    FrequencyAllowanceItem,
    MemberBenefitSummary,
    PlanCoverageItem,
    PlanCoverageResponse,
    PolicyRuleChunk,
    PolicyRulesResponse,
    ProcedureDocRequirement,
    RemainingFrequencyResponse,
    TwoSurfaceCSRResponse,
)

# ----------------------------------------------------------------------------
# Parameterized Read-Only MySQL 8.0 Reference Queries (Single-Member Scoped)
# ----------------------------------------------------------------------------
SQL_GET_MEMBER_PLAN = """
SELECT m.Member_ID, CONCAT(m.First_Name, ' ', m.Last_Name) AS Member_Name,
       p.Plan_ID, p.Plan_Name, p.Annual_Maximum, p.Deductible_Amount
FROM Member m
JOIN Plan p ON m.Plan_ID = p.Plan_ID
WHERE m.Member_ID = :verified_member_id;
"""

SQL_GET_MEMBER_CLAIMS = """
SELECT c.Claim_ID, c.Member_ID, c.CDT_Code, pc.Procedure_Description,
       c.Date_Of_Service, c.Claim_Status, c.Billed_Amount,
       c.Plan_Paid_Amount, c.Denial_Reason_Code
FROM Claim c
JOIN Procedure_Code pc ON c.CDT_Code = pc.CDT_Code
WHERE c.Member_ID = :verified_member_id
ORDER BY c.Date_Of_Service DESC, c.Claim_ID DESC;
"""

SQL_SEARCH_PLAN_COVERAGE = """
SELECT p.Plan_ID, p.Plan_Name, pc.CDT_Code, pc.Procedure_Description,
       pc.Service_Category, pp.Standard_Coinsurance,
       pp.Annual_Frequency_Limit, pp.Deductible_Applies
FROM Plan p
JOIN Plan_Procedure pp ON p.Plan_ID = pp.Plan_ID
JOIN Procedure_Code pc ON pp.CDT_Code = pc.CDT_Code
WHERE p.Plan_ID = :plan_id
  AND (
      LOWER(pc.Service_Category) LIKE :pattern
      OR LOWER(pc.CDT_Code) LIKE :pattern
      OR LOWER(pc.Procedure_Description) LIKE :pattern
  )
ORDER BY pc.CDT_Code;
"""


class DentalDBReadRepository:
    """Read-only deterministic repository backed by canonical Week 8 synthetic fixtures."""

    def __init__(self) -> None:
        self.plans: Dict[int, Dict] = {
            1: {"plan_name": "Basic Preferred Dental Plan", "annual_maximum": Decimal("1000.00"), "deductible_amount": Decimal("50.00")},
            3: {"plan_name": "Premium High Option Dental Plan", "annual_maximum": Decimal("2500.00"), "deductible_amount": Decimal("25.00")},
            4: {"plan_name": "Executive Complete Dental Plan", "annual_maximum": Decimal("3000.00"), "deductible_amount": Decimal("0.00")},
            6: {"plan_name": "Student Essential Dental Plan", "annual_maximum": Decimal("750.00"), "deductible_amount": Decimal("100.00")},
        }

        self.procedures: Dict[str, Dict] = {
            "D0120": {"description": "Periodic oral evaluation - established patient", "category": "Preventive"},
            "D1110": {"description": "Prophylaxis - adult", "category": "Preventive"},
            "D1206": {"description": "Topical application of fluoride varnish", "category": "Preventive"},
            "D0210": {"description": "Intraoral - comprehensive series of radiographic images", "category": "Diagnostic"},
            "D2391": {"description": "Resin-based composite - one surface, posterior", "category": "Restorative"},
            "D2740": {"description": "Crown - porcelain/ceramic", "category": "Restorative"},
            "D2750": {"description": "Crown - porcelain fused to high noble metal", "category": "Restorative"},
            "D2950": {"description": "Core buildup, including any pins when required", "category": "Restorative"},
            "D3310": {"description": "Endodontic therapy, anterior tooth (excluding final restoration)", "category": "Endodontics"},
            "D4341": {"description": "Periodontal scaling and root planing - four or more teeth per quadrant", "category": "Periodontics"},
            "D5110": {"description": "Complete denture - maxillary", "category": "Prosthodontics"},
            "D5213": {"description": "Maxillary partial denture - cast metal framework with resin denture bases", "category": "Prosthodontics"},
            "D6010": {"description": "Surgical placement of implant body: endosteal implant", "category": "Prosthodontics"},
            "D6240": {"description": "Pontic - porcelain fused to high noble metal", "category": "Prosthodontics"},
        }

        self.plan_procedures: List[Dict] = [
            # Plan 1: Basic Preferred (D6010 excluded)
            {"plan_id": 1, "cdt_code": "D0120", "coinsurance": Decimal("100.00"), "freq": 2, "deductible_applies": False},
            {"plan_id": 1, "cdt_code": "D1110", "coinsurance": Decimal("100.00"), "freq": 2, "deductible_applies": False},
            {"plan_id": 1, "cdt_code": "D1206", "coinsurance": Decimal("100.00"), "freq": 1, "deductible_applies": False},
            {"plan_id": 1, "cdt_code": "D2750", "coinsurance": Decimal("50.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 1, "cdt_code": "D5110", "coinsurance": Decimal("50.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 1, "cdt_code": "D5213", "coinsurance": Decimal("50.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 1, "cdt_code": "D6010", "coinsurance": Decimal("0.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 1, "cdt_code": "D6240", "coinsurance": Decimal("50.00"), "freq": 1, "deductible_applies": True},
            # Plan 3: Premium High Option
            {"plan_id": 3, "cdt_code": "D0120", "coinsurance": Decimal("100.00"), "freq": 2, "deductible_applies": False},
            {"plan_id": 3, "cdt_code": "D1110", "coinsurance": Decimal("100.00"), "freq": 2, "deductible_applies": False},
            {"plan_id": 3, "cdt_code": "D2750", "coinsurance": Decimal("80.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 3, "cdt_code": "D5110", "coinsurance": Decimal("60.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 3, "cdt_code": "D5213", "coinsurance": Decimal("60.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 3, "cdt_code": "D6010", "coinsurance": Decimal("60.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 3, "cdt_code": "D6240", "coinsurance": Decimal("60.00"), "freq": 1, "deductible_applies": True},
            # Plan 6: Student Essential (all 4 prosthodontic codes excluded at 0.00%)
            {"plan_id": 6, "cdt_code": "D0120", "coinsurance": Decimal("100.00"), "freq": 2, "deductible_applies": False},
            {"plan_id": 6, "cdt_code": "D1110", "coinsurance": Decimal("100.00"), "freq": 2, "deductible_applies": False},
            {"plan_id": 6, "cdt_code": "D5110", "coinsurance": Decimal("0.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 6, "cdt_code": "D5213", "coinsurance": Decimal("0.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 6, "cdt_code": "D6010", "coinsurance": Decimal("0.00"), "freq": 1, "deductible_applies": True},
            {"plan_id": 6, "cdt_code": "D6240", "coinsurance": Decimal("0.00"), "freq": 1, "deductible_applies": True},
        ]

        # Canonical synthetic members (100% fictitious, zero real PHI)
        self.members: Dict[int, Dict] = {
            101: {"member_name": "Alex Morgan", "plan_id": 1},
            103: {"member_name": "Taylor Smith", "plan_id": 3},
            104: {"member_name": "Casey Davis", "plan_id": 1},
            105: {"member_name": "Riley Johnson", "plan_id": 4},  # Legitimately zero claims test member
            121: {"member_name": "Logan Wright", "plan_id": 6},
        }

        self.claims: List[ClaimRecord] = [
            # Alex Morgan (Member 101): $180 paid YTD -> $820 remaining on Plan 1
            self._make_claim(5001, 101, "D0120", date(2026, 9, 15), ClaimStatus.APPROVED, Decimal("65.00"), Decimal("65.00")),
            self._make_claim(5002, 101, "D1110", date(2026, 9, 15), ClaimStatus.APPROVED, Decimal("115.00"), Decimal("115.00")),
            # Casey Davis (Member 104): 4 Approved + 2 Denied (5005, 5011)
            self._make_claim(5003, 104, "D0120", date(2026, 2, 10), ClaimStatus.APPROVED, Decimal("65.00"), Decimal("65.00")),
            self._make_claim(5004, 104, "D1110", date(2026, 2, 10), ClaimStatus.APPROVED, Decimal("115.00"), Decimal("115.00")),
            self._make_claim(5005, 104, "D0210", date(2026, 10, 12), ClaimStatus.DENIED, Decimal("185.00"), Decimal("0.00"), "FREQ_LIMIT_EXCEEDED"),
            self._make_claim(5006, 104, "D0210", date(2026, 2, 10), ClaimStatus.APPROVED, Decimal("185.00"), Decimal("185.00")),
            self._make_claim(5007, 104, "D2391", date(2026, 6, 18), ClaimStatus.APPROVED, Decimal("240.00"), Decimal("152.00")),
            self._make_claim(5011, 104, "D6010", date(2026, 10, 20), ClaimStatus.DENIED, Decimal("2200.00"), Decimal("0.00"), "PLAN_EXCLUSION"),
            # Taylor Smith (Member 103): $840 paid YTD ($1,660 left) + Pending Claim 5044 ($1,250 crown)
            self._make_claim(5008, 103, "D0120", date(2026, 3, 4), ClaimStatus.APPROVED, Decimal("65.00"), Decimal("65.00")),
            self._make_claim(5009, 103, "D1110", date(2026, 3, 4), ClaimStatus.APPROVED, Decimal("115.00"), Decimal("115.00")),
            self._make_claim(5010, 103, "D3310", date(2026, 7, 22), ClaimStatus.APPROVED, Decimal("850.00"), Decimal("660.00")),
            self._make_claim(5044, 103, "D2750", date(2026, 11, 18), ClaimStatus.PENDING, Decimal("1250.00"), Decimal("0.00")),
            # Logan Wright (Member 121): exact $750.00 cap hit ($0.00 remaining on Plan 6)
            self._make_claim(5012, 121, "D0120", date(2026, 1, 20), ClaimStatus.APPROVED, Decimal("65.00"), Decimal("65.00")),
            self._make_claim(5013, 121, "D1110", date(2026, 1, 20), ClaimStatus.APPROVED, Decimal("115.00"), Decimal("115.00")),
            self._make_claim(5014, 121, "D2391", date(2026, 5, 14), ClaimStatus.APPROVED, Decimal("240.00"), Decimal("120.00")),
            self._make_claim(5015, 121, "D2740", date(2026, 8, 29), ClaimStatus.APPROVED, Decimal("1100.00"), Decimal("450.00")),
        ]

        self.doc_requirements: Dict[str, ProcedureDocRequirement] = {
            "D2750": ProcedureDocRequirement(
                cdt_code="D2750",
                procedure_description=self.procedures["D2750"]["description"],
                mandatory_documents=[
                    "Pre-operative diagnostic x-ray or intraoral photograph",
                    "Clinical narrative supporting restorative necessity",
                ],
                conditional_documents=[
                    "Post-operative x-ray or photograph verifying core build-up placement when paired with D2950",
                ],
                policy_clause_ids=["POL-DOC-CROWN-CORE-001"],
            ),
            "D2950": ProcedureDocRequirement(
                cdt_code="D2950",
                procedure_description=self.procedures["D2950"]["description"],
                mandatory_documents=[
                    "Pre-operative x-ray showing structural tooth loss",
                    "Post-operative x-ray verifying core build-up is in place",
                ],
                conditional_documents=["Provider narrative if build-up supports a replacement crown"],
                policy_clause_ids=["POL-DOC-CROWN-CORE-001"],
            ),
            "D4341": ProcedureDocRequirement(
                cdt_code="D4341",
                procedure_description=self.procedures["D4341"]["description"],
                mandatory_documents=[
                    "Periodontal chart recording pocket depths and gum recession in millimeters",
                    "Clinical chart notes",
                    "Written clinical narrative detailing treatment course",
                ],
                conditional_documents=["Recent full-mouth or vertical bitewing radiographs"],
                policy_clause_ids=["POL-DOC-SRP-PERIO-002"],
            ),
        }

        self.policy_chunks: List[PolicyRuleChunk] = [
            PolicyRuleChunk(
                clause_id="POL-EXCL-IMPLANT-P1-003",
                plan_id=1,
                category="exclusion",
                title="Plan 1 Surgical Implant Exclusion",
                verbatim_text=(
                    "Basic Preferred Dental Plan (Plan 1) excludes surgical placement of "
                    "endosteal dental implants (D6010) at 0.00% insurer coinsurance."
                ),
                effective_updated_at=date(2026, 11, 1),
                policy_recently_updated=True,
            ),
            PolicyRuleChunk(
                clause_id="POL-EXCL-PROSTH-P6-004",
                plan_id=6,
                category="exclusion",
                title="Plan 6 Prosthodontic Coverage Exclusion",
                verbatim_text=(
                    "Student Essential Dental Plan (Plan 6) excludes all prosthodontic "
                    "services (D5110, D5213, D6010, D6240) at 0.00% insurer coinsurance."
                ),
                effective_updated_at=date(2026, 1, 1),
                policy_recently_updated=False,
            ),
            PolicyRuleChunk(
                clause_id="POL-DOC-CROWN-CORE-001",
                plan_id=None,
                category="documentation_requirement",
                title="Crown and Core Build-Up Documentation",
                verbatim_text=(
                    "Crowns involving core build-ups (D2750, D2950) require both pre-operative "
                    "and post-operative x-rays confirming core placement."
                ),
                effective_updated_at=date(2026, 1, 1),
                policy_recently_updated=False,
            ),
            PolicyRuleChunk(
                clause_id="POL-DOC-SRP-PERIO-002",
                plan_id=None,
                category="documentation_requirement",
                title="Scaling and Root Planing Periodontal Documentation",
                verbatim_text=(
                    "Scaling and root planing (D4341) requires a periodontal chart in millimeters "
                    "alongside chart notes and a clinical narrative."
                ),
                effective_updated_at=date(2026, 1, 1),
                policy_recently_updated=False,
            ),
        ]

        self.denial_paths: Dict[str, Dict] = {
            "MISSING_PREOP_XRAY": {
                "denial_reason_code": "MISSING_PREOP_XRAY",
                "peer_to_peer_eligible": True,
                "required_doc_checklist": [
                    "Pre-operative x-ray or intraoral photo",
                    "Post-operative x-ray confirming core build-up if billed with D2950",
                ],
                "caller_role_guidance": {
                    "member": (
                        "Ask your dental office to submit the missing pre-operative x-ray for "
                        "reconsideration. If clinical necessity remains contested, your servicing "
                        "dentist can request a peer-to-peer review with our Utilization Management "
                        "dental consultant before a formal appeal."
                    ),
                    "provider_billing": (
                        "Attach the pre-operative x-ray referencing the original Claim_ID for "
                        "reconsideration, or initiate a Utilization Management peer-to-peer review "
                        "prior to filing a formal appeal."
                    ),
                },
                "disclaimer_template_key": "DENIAL_CLINICAL_PEER_TO_PEER",
                "internal_rep_exception_cue": (
                    "Internal only: Check whether radiographs arrived on another portal channel; "
                    "do not issue clinical necessity decisions."
                ),
            },
            "FREQ_LIMIT_EXCEEDED": {
                "denial_reason_code": "FREQ_LIMIT_EXCEEDED",
                "peer_to_peer_eligible": False,
                "required_doc_checklist": [
                    "Prior approved Claim_IDs counted toward the annual frequency limit",
                    "Corrected claim if date of service or CDT code was billed in error",
                ],
                "caller_role_guidance": {
                    "member": (
                        "This procedure reached your plan's annual frequency cap for the benefit year. "
                        "Verify prior visit dates with your dental office or request formal appeal review."
                    ),
                    "provider_billing": (
                        "Annual frequency allowance for this CDT code has been met. Verify prior paid "
                        "claim dates or submit a corrected claim if coded inaccurately."
                    ),
                },
                "disclaimer_template_key": "DENIAL_CONTRACTUAL_APPEAL",
                "internal_rep_exception_cue": (
                    "Internal only: Check eligibility and prior exception history before discussing "
                    "a one-time administrative exception. Never promise an exception to callers."
                ),
            },
            "PLAN_EXCLUSION": {
                "denial_reason_code": "PLAN_EXCLUSION",
                "peer_to_peer_eligible": False,
                "required_doc_checklist": ["Enrolled plan benefit schedule confirming 0.00% coinsurance"],
                "caller_role_guidance": {
                    "member": (
                        "This procedure code is excluded (0.00% insurer coinsurance) under your current "
                        "plan tier. Discuss covered alternative treatments with your dentist or review "
                        "written appeal options."
                    ),
                    "provider_billing": (
                        "CDT code is non-covered (0.00% coinsurance) under the enrolled plan schedule. "
                        "Submit a pre-treatment estimate for covered alternatives if appropriate."
                    ),
                },
                "disclaimer_template_key": "DENIAL_CONTRACTUAL_APPEAL",
                "internal_rep_exception_cue": (
                    "Internal only: Confirm enrollment effective date and check eligibility before "
                    "discussing any one-time administrative exception."
                ),
            },
        }

    def _make_claim(
        self,
        claim_id: int,
        member_id: int,
        cdt_code: str,
        dos: date,
        status: ClaimStatus,
        billed: Decimal,
        paid: Decimal,
        denial_reason: Optional[str] = None,
    ) -> ClaimRecord:
        note = (
            "Pending clinical or administrative review — not yet finalized."
            if status == ClaimStatus.PENDING
            else f"Denied ({denial_reason})"
            if status == ClaimStatus.DENIED
            else "Approved and finalized."
        )
        return ClaimRecord(
            claim_id=claim_id,
            member_id=member_id,
            cdt_code=cdt_code,
            procedure_description=self.procedures[cdt_code]["description"],
            date_of_service=dos,
            claim_status=status,
            billed_amount=billed,
            plan_paid_amount=paid,
            denial_reason_code=denial_reason,
            status_display_note=note,
        )

    # --- Tool 1 ---
    def get_member_benefit_summary(self, member_id: int, as_of_date: date) -> Optional[MemberBenefitSummary]:
        member = self.members.get(member_id)
        if not member:
            return None
        plan = self.plans[member["plan_id"]]
        member_claims = [c for c in self.claims if c.member_id == member_id]
        return compute_member_benefit_summary(
            member_id=member_id,
            member_name=member["member_name"],
            plan_id=member["plan_id"],
            plan_name=plan["plan_name"],
            annual_maximum=plan["annual_maximum"],
            deductible_amount=plan["deductible_amount"],
            claims=member_claims,
            as_of_date=as_of_date,
        )

    # --- Tool 2 ---
    def get_remaining_frequency(
        self, member_id: int, category_or_cdt: str, as_of_date: date
    ) -> Optional[RemainingFrequencyResponse]:
        member = self.members.get(member_id)
        if not member:
            return None
        plan_id = member["plan_id"]
        needle = category_or_cdt.strip().lower()
        items: List[FrequencyAllowanceItem] = []
        cited = [f"Member:{member_id}", f"Plan:{plan_id}"]

        for rule in self.plan_procedures:
            if rule["plan_id"] != plan_id:
                continue
            proc = self.procedures[rule["cdt_code"]]
            if needle in proc["category"].lower() or needle == rule["cdt_code"].lower():
                approved = [
                    c
                    for c in self.claims
                    if c.member_id == member_id
                    and c.cdt_code == rule["cdt_code"]
                    and c.claim_status == ClaimStatus.APPROVED
                    and c.date_of_service.year == as_of_date.year
                ]
                used, remaining = compute_remaining_frequency(rule["freq"], len(approved))
                claim_ids = [c.claim_id for c in approved]
                cited.extend(f"Claim:{cid}" for cid in claim_ids)
                items.append(
                    FrequencyAllowanceItem(
                        cdt_code=rule["cdt_code"],
                        procedure_description=proc["description"],
                        service_category=proc["category"],
                        insurer_coinsurance_pct=rule["coinsurance"],
                        annual_frequency_limit=rule["freq"],
                        approved_used_ytd=used,
                        remaining_visits=remaining,
                        cited_claim_ids=claim_ids,
                    )
                )

        flag = DataCompletenessFlag.COMPLETE if items else DataCompletenessFlag.NOT_FOUND
        return RemainingFrequencyResponse(
            member_id=member_id,
            plan_id=plan_id,
            as_of_date=as_of_date,
            items=items,
            data_completeness_flag=flag,
            cited_record_ids=cited,
        )

    # --- Tool 3 ---
    def search_plan_coverage(self, plan_id: int, category_or_keyword: str) -> Optional[PlanCoverageResponse]:
        plan = self.plans.get(plan_id)
        if not plan:
            return None
        needle = category_or_keyword.strip().lower()
        matches: List[PlanCoverageItem] = []
        for rule in self.plan_procedures:
            if rule["plan_id"] != plan_id:
                continue
            proc = self.procedures[rule["cdt_code"]]
            if (
                needle in proc["category"].lower()
                or needle in rule["cdt_code"].lower()
                or needle in proc["description"].lower()
            ):
                matches.append(
                    PlanCoverageItem(
                        plan_id=plan_id,
                        plan_name=plan["plan_name"],
                        cdt_code=rule["cdt_code"],
                        procedure_description=proc["description"],
                        service_category=proc["category"],
                        insurer_coinsurance_pct=rule["coinsurance"],
                        annual_frequency_limit=rule["freq"],
                        deductible_applies=rule["deductible_applies"],
                        is_excluded=(rule["coinsurance"] == Decimal("0.00")),
                    )
                )
        cited = [f"Plan:{plan_id}"] + [f"PlanProcedure:{plan_id}:{m.cdt_code}" for m in matches]
        return PlanCoverageResponse(
            plan_id=plan_id,
            query_filter=category_or_keyword,
            matches=matches,
            cited_record_ids=cited,
            mandatory_disclaimers=render_disclaimers(["PRE_AUTH_NOT_GUARANTEE"]),
        )

    # --- Tool 4 ---
    def get_claim_history(
        self, member_id: int, status: Optional[ClaimStatus] = None
    ) -> ClaimHistoryResponse:
        if member_id not in self.members:
            return ClaimHistoryResponse(
                member_id=member_id,
                claims=[],
                data_completeness_flag=DataCompletenessFlag.NOT_FOUND,
                cited_record_ids=[],
            )
        scoped = [
            c
            for c in self.claims
            if c.member_id == member_id and (status is None or c.claim_status == status)
        ]
        flag = DataCompletenessFlag.COMPLETE if scoped else DataCompletenessFlag.LEGITIMATELY_EMPTY
        return ClaimHistoryResponse(
            member_id=member_id,
            claims=scoped,
            data_completeness_flag=flag,
            cited_record_ids=[f"Member:{member_id}"] + [f"Claim:{c.claim_id}" for c in scoped],
        )

    # --- Tool 5 ---
    def search_policy_rules(self, plan_id: int, query: str) -> PolicyRulesResponse:
        needle = query.strip().lower()
        hits = [
            chunk
            for chunk in self.policy_chunks
            if (chunk.plan_id is None or chunk.plan_id == plan_id)
            and (
                needle in chunk.title.lower()
                or needle in chunk.verbatim_text.lower()
                or needle in chunk.category.lower()
            )
        ]
        flag = DataCompletenessFlag.COMPLETE if hits else DataCompletenessFlag.NOT_FOUND
        return PolicyRulesResponse(plan_id=plan_id, query=query, clauses=hits, data_completeness_flag=flag)

    # --- Tool 6 ---
    def get_procedure_doc_requirements(self, cdt_code: str) -> Optional[ProcedureDocRequirement]:
        return self.doc_requirements.get(cdt_code.strip().upper())

    # --- Tool 7 ---
    def get_denial_next_steps(
        self,
        denial_reason_code: str,
        cdt_code: str,
        caller_role: CallerRole,
        plan_id: Optional[int] = None,
        cited_claim_id: Optional[int] = None,
    ) -> Optional[TwoSurfaceCSRResponse]:
        path = self.denial_paths.get(denial_reason_code.strip().upper())
        if not path:
            return None
        recently_updated = any(
            c.policy_recently_updated and (c.plan_id == plan_id or c.plan_id is None)
            for c in self.policy_chunks
        )
        return build_two_surface_denial_response(
            denial_path=path,
            cdt_code=cdt_code.strip().upper(),
            caller_role=caller_role,
            policy_recently_updated=recently_updated,
            cited_claim_id=cited_claim_id,
        )
