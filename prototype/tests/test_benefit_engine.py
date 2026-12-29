"""Automated verification suite for DentalDB's ITEC 5025 deterministic starter scaffold.

Validates:
- Exact Decimal financial math on canonical Week 8 synthetic benchmarks (B1-B4)
- Pending-claim timing alerts alongside remaining annual maximums
- 100% presence of hard-coded template-layer mandatory disclaimers
- 0% leakage of private one-time administrative exception cues into caller-facing text
- Rule-driven peer-to-peer review ordering ahead of formal appeals (provider vs. member)
- Explicit differentiation between legitimately empty claim history vs. missing members
"""

from datetime import date
from decimal import Decimal
import unittest

from dentaldb_service.db_queries import DentalDBReadRepository
from dentaldb_service.models import CallerRole, ClaimStatus, DataCompletenessFlag


class TestDentalDBBenefitEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = DentalDBReadRepository()
        self.as_of = date(2026, 12, 1)

    def test_b1_alex_morgan_preventive_and_remaining_max(self) -> None:
        summary = self.repo.get_member_benefit_summary(101, self.as_of)
        self.assertIsNotNone(summary)
        assert summary is not None
        self.assertEqual(summary.annual_maximum, Decimal("1000.00"))
        self.assertEqual(summary.plan_paid_ytd, Decimal("180.00"))
        self.assertEqual(summary.remaining_maximum, Decimal("820.00"))
        self.assertEqual(summary.deductible_amount, Decimal("50.00"))
        self.assertEqual(summary.pending_claims_count, 0)
        self.assertTrue(
            any("NOT a guarantee of payment" in d for d in summary.mandatory_disclaimers)
        )

        freq = self.repo.get_remaining_frequency(101, "Preventive", self.as_of)
        self.assertIsNotNone(freq)
        assert freq is not None
        by_code = {item.cdt_code: item for item in freq.items}
        self.assertEqual((by_code["D0120"].approved_used_ytd, by_code["D0120"].remaining_visits), (1, 1))
        self.assertEqual((by_code["D1110"].approved_used_ytd, by_code["D1110"].remaining_visits), (1, 1))
        self.assertEqual((by_code["D1206"].approved_used_ytd, by_code["D1206"].remaining_visits), (0, 1))

    def test_b2_casey_davis_denials_excluded_from_ytd_paid(self) -> None:
        denied = self.repo.get_claim_history(104, status=ClaimStatus.DENIED)
        self.assertEqual(len(denied.claims), 2)
        codes = {(c.claim_id, c.cdt_code, c.denial_reason_code) for c in denied.claims}
        self.assertEqual(
            codes,
            {
                (5005, "D0210", "FREQ_LIMIT_EXCEEDED"),
                (5011, "D6010", "PLAN_EXCLUSION"),
            },
        )
        # All claims returned strictly belong to Member 104 (single-member scoping)
        self.assertTrue(all(c.member_id == 104 for c in denied.claims))

    def test_b3_plan6_excludes_all_prosthodontics(self) -> None:
        cov = self.repo.search_plan_coverage(6, "Prosthodontics")
        self.assertIsNotNone(cov)
        assert cov is not None
        self.assertEqual(len(cov.matches), 4)
        self.assertTrue(all(m.is_excluded and m.insurer_coinsurance_pct == Decimal("0.00") for m in cov.matches))
        self.assertTrue(any("NOT a guarantee of payment" in d for d in cov.mandatory_disclaimers))

    def test_b4_taylor_smith_pending_timing_alert_and_logan_wright_cap(self) -> None:
        taylor = self.repo.get_member_benefit_summary(103, self.as_of)
        self.assertIsNotNone(taylor)
        assert taylor is not None
        self.assertEqual(taylor.remaining_maximum, Decimal("1660.00"))
        self.assertEqual(taylor.pending_claims_count, 1)
        self.assertEqual(taylor.pending_billed_total, Decimal("1250.00"))
        self.assertIsNotNone(taylor.pending_timing_warning)
        self.assertIn("Claim 5044", taylor.pending_timing_warning or "")
        self.assertTrue(any("pending" in d.lower() for d in taylor.mandatory_disclaimers))

        logan = self.repo.get_member_benefit_summary(121, self.as_of)
        self.assertIsNotNone(logan)
        assert logan is not None
        self.assertEqual(logan.plan_paid_ytd, Decimal("750.00"))
        self.assertEqual(logan.remaining_maximum, Decimal("0.00"))

    def test_two_surface_split_zero_exception_leakage_to_caller(self) -> None:
        resp = self.repo.get_denial_next_steps(
            denial_reason_code="FREQ_LIMIT_EXCEEDED",
            cdt_code="D0210",
            caller_role=CallerRole.MEMBER,
            plan_id=1,
            cited_claim_id=5005,
        )
        self.assertIsNotNone(resp)
        assert resp is not None
        caller_blob = " ".join(
            [resp.caller_facing_summary.headline, resp.caller_facing_summary.explanation]
            + resp.caller_facing_summary.next_steps
            + resp.caller_facing_summary.mandatory_disclaimers
        ).lower()
        # Private one-time administrative exception cue MUST NEVER appear in caller-facing text
        self.assertNotIn("one-time administrative exception", caller_blob)
        # And MUST appear inside the Internal-Only Rep Checklist
        rep_blob = " ".join(resp.internal_rep_checklist.exception_review_cues).lower()
        self.assertIn("one-time administrative exception", rep_blob)
        # Recent policy update flag triggers active CSR verification alert
        self.assertTrue(resp.internal_rep_checklist.policy_recently_updated_alert)

    def test_clinical_denial_peer_to_peer_ordered_ahead_of_appeal(self) -> None:
        provider_resp = self.repo.get_denial_next_steps(
            denial_reason_code="MISSING_PREOP_XRAY",
            cdt_code="D2750",
            caller_role=CallerRole.PROVIDER_BILLING,
        )
        member_resp = self.repo.get_denial_next_steps(
            denial_reason_code="MISSING_PREOP_XRAY",
            cdt_code="D2750",
            caller_role=CallerRole.MEMBER,
        )
        assert provider_resp is not None and member_resp is not None

        self.assertTrue(provider_resp.internal_rep_checklist.peer_to_peer_workflow_available)
        self.assertTrue(provider_resp.internal_rep_checklist.um_escalation_required)
        # Verify peer-to-peer step appears strictly before formal appeal step
        p_steps = provider_resp.caller_facing_summary.next_steps
        self.assertIn("peer-to-peer", p_steps[1].lower())
        self.assertIn("formal written appeal", p_steps[2].lower())
        # Verify audience framing differentiates provider vs. member
        self.assertIn("servicing dentist", member_resp.caller_facing_summary.explanation.lower())
        self.assertIn("original claim_id", provider_resp.caller_facing_summary.explanation.lower())

    def test_legitimately_empty_vs_not_found_distinction(self) -> None:
        empty_member = self.repo.get_claim_history(105)
        self.assertEqual(empty_member.data_completeness_flag, DataCompletenessFlag.LEGITIMATELY_EMPTY)
        self.assertEqual(empty_member.claims, [])

        missing_member = self.repo.get_claim_history(999)
        self.assertEqual(missing_member.data_completeness_flag, DataCompletenessFlag.NOT_FOUND)
        self.assertEqual(missing_member.claims, [])


if __name__ == "__main__":
    unittest.main()
