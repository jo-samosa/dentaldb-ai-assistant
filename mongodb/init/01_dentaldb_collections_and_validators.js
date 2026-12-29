// ============================================================================
// DentalDB MongoDB Sidecar — $jsonSchema Validators, Indexes & Synthetic Seed
// Author: Jo Samosa
// Purpose: ITEC 5025 polyglot companion to MySQL 8.0 DentalDB implementing:
//   - Plan-filtered RAG policy chunks with policy_recently_updated triggers
//   - Rule-driven denial_resolution_paths (peer-to-peer ahead of appeals +
//     internal-only one-time administrative exception cues)
//   - Polymorphic claim_clinical_metadata with immutable plan_snapshot
//   - Strict source_origin provenance enum preventing recursive model collapse
// Notice: 100% synthetic, non-PHI data only.
// ============================================================================

const targetDb = db.getSiblingDB("DentalDB");

function ensureCollection(name, validator) {
  const existing = targetDb.getCollectionNames();
  if (!existing.includes(name)) {
    targetDb.createCollection(name, {
      validator: validator,
      validationLevel: "strict",
      validationAction: "error"
    });
  } else {
    targetDb.runCommand({
      collMod: name,
      validator: validator,
      validationLevel: "strict",
      validationAction: "error"
    });
  }
}

// ----------------------------------------------------------------------------
// 1. policy_chunks: Plan-filtered unstructured policy rules for RAG retrieval
// ----------------------------------------------------------------------------
ensureCollection("policy_chunks", {
  $jsonSchema: {
    bsonType: "object",
    required: [
      "clause_id",
      "plan_id",
      "category",
      "title",
      "verbatim_text",
      "effective_updated_at",
      "policy_recently_updated",
      "schema_version"
    ],
    additionalProperties: false,
    properties: {
      _id: { bsonType: "objectId" },
      clause_id: { bsonType: "string", minLength: 3 },
      plan_id: { bsonType: ["int", "long", "null"] }, // null = applies across all plans
      cdt_codes: { bsonType: "array", items: { bsonType: "string" } },
      category: {
        enum: [
          "exclusion",
          "documentation_requirement",
          "frequency_rule",
          "pre_authorization",
          "waiting_period",
          "downgrade_clause"
        ]
      },
      title: { bsonType: "string" },
      verbatim_text: { bsonType: "string" },
      effective_updated_at: { bsonType: "date" },
      policy_recently_updated: { bsonType: "bool" },
      schema_version: { bsonType: "string" }
    }
  }
});

targetDb.policy_chunks.createIndex({ clause_id: 1 }, { unique: true });
targetDb.policy_chunks.createIndex({ plan_id: 1, category: 1 });
targetDb.policy_chunks.createIndex({ cdt_codes: 1 });

// ----------------------------------------------------------------------------
// 2. denial_resolution_paths: Rule-driven next steps keyed to MySQL Denial_Reason_Code
// ----------------------------------------------------------------------------
ensureCollection("denial_resolution_paths", {
  $jsonSchema: {
    bsonType: "object",
    required: [
      "denial_reason_code",
      "summary",
      "peer_to_peer_eligible",
      "required_doc_checklist",
      "caller_role_guidance",
      "disclaimer_template_key",
      "internal_rep_exception_cue"
    ],
    additionalProperties: false,
    properties: {
      _id: { bsonType: "objectId" },
      denial_reason_code: {
        enum: [
          "FREQ_LIMIT_EXCEEDED",
          "MISSING_PREOP_XRAY",
          "PLAN_EXCLUSION",
          "MISSING_PERIO_CHART",
          "DUPLICATE_SUBMISSION",
          "WAITING_PERIOD_ACTIVE"
        ]
      },
      summary: { bsonType: "string" },
      peer_to_peer_eligible: { bsonType: "bool" },
      required_doc_checklist: { bsonType: "array", items: { bsonType: "string" } },
      caller_role_guidance: {
        bsonType: "object",
        required: ["member", "provider_billing"],
        additionalProperties: false,
        properties: {
          member: { bsonType: "string" },
          provider_billing: { bsonType: "string" }
        }
      },
      disclaimer_template_key: { bsonType: "string" },
      // Strictly routed to the Internal-Only Rep Checklist surface — NEVER caller-facing text
      internal_rep_exception_cue: { bsonType: "string" }
    }
  }
});

targetDb.denial_resolution_paths.createIndex({ denial_reason_code: 1 }, { unique: true });

// ----------------------------------------------------------------------------
// 3. claim_clinical_metadata: Polymorphic attachments, plan_snapshot & versioning
// ----------------------------------------------------------------------------
ensureCollection("claim_clinical_metadata", {
  $jsonSchema: {
    bsonType: "object",
    required: [
      "claim_id",
      "member_id",
      "cdt_code",
      "schema_version",
      "plan_snapshot",
      "source_origin"
    ],
    additionalProperties: false,
    properties: {
      _id: { bsonType: "objectId" },
      claim_id: { bsonType: ["int", "long"] },
      member_id: { bsonType: ["int", "long"] },
      cdt_code: { bsonType: "string" },
      schema_version: { bsonType: "string" },
      plan_snapshot: {
        bsonType: "object",
        required: ["plan_id", "annual_maximum", "deductible_amount", "standard_coinsurance"],
        properties: {
          plan_id: { bsonType: ["int", "long"] },
          annual_maximum: { bsonType: "decimal" },
          deductible_amount: { bsonType: "decimal" },
          standard_coinsurance: { bsonType: "decimal" }
        }
      },
      clinical_attachment: {
        bsonType: "object",
        properties: {
          attachment_type: { bsonType: "string" },
          tooth_number: { bsonType: "string" },
          x_ray_verified: { bsonType: "bool" },
          perio_chart_mm_included: { bsonType: "bool" },
          clinical_narrative_present: { bsonType: "bool" },
          external_portal_ref: { bsonType: "string" }
        }
      },
      rework_requirements: { bsonType: "array", items: { bsonType: "string" } },
      source_origin: { enum: ["human_written", "synthetic", "ai_generated"] }
    }
  }
});

targetDb.claim_clinical_metadata.createIndex({ claim_id: 1 }, { unique: true });
targetDb.claim_clinical_metadata.createIndex({ member_id: 1, cdt_code: 1 });

// ----------------------------------------------------------------------------
// 4. call_context_notes: Free-form CSR notes with strict source_origin tagging
// ----------------------------------------------------------------------------
ensureCollection("call_context_notes", {
  $jsonSchema: {
    bsonType: "object",
    required: ["note_id", "member_id", "caller_role", "source_origin", "note_text", "created_at"],
    additionalProperties: false,
    properties: {
      _id: { bsonType: "objectId" },
      note_id: { bsonType: "string" },
      member_id: { bsonType: ["int", "long"] },
      caller_role: { enum: ["member", "provider_billing"] },
      source_origin: { enum: ["human_written", "synthetic", "ai_generated"] },
      note_text: { bsonType: "string" },
      created_at: { bsonType: "date" }
    }
  }
});

targetDb.call_context_notes.createIndex({ note_id: 1 }, { unique: true });
targetDb.call_context_notes.createIndex({ member_id: 1, created_at: -1 });

// ----------------------------------------------------------------------------
// 5. ai_audit_logs: Immutable QA trail for active verification & bias audits
// ----------------------------------------------------------------------------
ensureCollection("ai_audit_logs", {
  $jsonSchema: {
    bsonType: "object",
    required: [
      "audit_id",
      "verified_member_id",
      "caller_role",
      "tools_invoked",
      "cited_record_ids",
      "disclaimer_keys_attached",
      "review_flags",
      "source_origin",
      "created_at"
    ],
    additionalProperties: false,
    properties: {
      _id: { bsonType: "objectId" },
      audit_id: { bsonType: "string" },
      verified_member_id: { bsonType: ["int", "long"] },
      caller_role: { enum: ["member", "provider_billing"] },
      tools_invoked: { bsonType: "array", items: { bsonType: "string" } },
      cited_record_ids: { bsonType: "array", items: { bsonType: "string" } },
      disclaimer_keys_attached: { bsonType: "array", items: { bsonType: "string" } },
      review_flags: { bsonType: "array", items: { bsonType: "string" } },
      source_origin: { enum: ["ai_generated"] },
      created_at: { bsonType: "date" }
    }
  }
});

targetDb.ai_audit_logs.createIndex({ audit_id: 1 }, { unique: true });
targetDb.ai_audit_logs.createIndex({ verified_member_id: 1, created_at: -1 });

// ----------------------------------------------------------------------------
// Seed Reference Policy Clauses & Standardized Denial Resolution Paths
// (Idempotent upserts keyed on clause_id / denial_reason_code)
// ----------------------------------------------------------------------------
const policySeeds = [
  {
    clause_id: "POL-DOC-CROWN-CORE-001",
    plan_id: null,
    cdt_codes: ["D2740", "D2750", "D2950"],
    category: "documentation_requirement",
    title: "Crown and Core Build-Up Clinical Documentation Requirements",
    verbatim_text:
      "Claims for porcelain or metal crowns paired with a core build-up (D2740, D2750, D2950) require both pre-operative radiographs or intraoral photos establishing clinical necessity and post-operative radiographs or photos confirming core build-up placement.",
    effective_updated_at: new Date("2026-01-01T00:00:00Z"),
    policy_recently_updated: false,
    schema_version: "1.0.0"
  },
  {
    clause_id: "POL-DOC-SRP-PERIO-002",
    plan_id: null,
    cdt_codes: ["D4341"],
    category: "documentation_requirement",
    title: "Scaling and Root Planing (SRP) Periodontal Documentation",
    verbatim_text:
      "Periodontal scaling and root planing (D4341) requires a complete periodontal chart recording pocket depths and gum recession in millimeters, accompanying chart notes, and a written clinical narrative outlining the course of treatment for Utilization Management review.",
    effective_updated_at: new Date("2026-01-01T00:00:00Z"),
    policy_recently_updated: false,
    schema_version: "1.0.0"
  },
  {
    clause_id: "POL-EXCL-IMPLANT-P1-003",
    plan_id: NumberInt(1),
    cdt_codes: ["D6010"],
    category: "exclusion",
    title: "Plan 1 Surgical Implant Exclusion",
    verbatim_text:
      "Basic Preferred Dental Plan (Plan 1) excludes surgical placement of endosteal dental implants (D6010) at 0.00% insurer coinsurance. Alternative covered prosthodontic options remain subject to clinical necessity, waiting periods, and annual maximum limits.",
    effective_updated_at: new Date("2026-11-01T00:00:00Z"),
    policy_recently_updated: true,
    schema_version: "1.0.0"
  },
  {
    clause_id: "POL-EXCL-PROSTH-P6-004",
    plan_id: NumberInt(6),
    cdt_codes: ["D5110", "D5213", "D6010", "D6240"],
    category: "exclusion",
    title: "Plan 6 Prosthodontic Coverage Exclusion",
    verbatim_text:
      "Student Essential Dental Plan (Plan 6) excludes all prosthodontic services (D5110, D5213, D6010, D6240) at 0.00% insurer coinsurance. Preventive, diagnostic, and selected restorative benefits remain covered up to the $750.00 annual maximum.",
    effective_updated_at: new Date("2026-01-01T00:00:00Z"),
    policy_recently_updated: false,
    schema_version: "1.0.0"
  },
  {
    clause_id: "POL-PREAUTH-EST-005",
    plan_id: null,
    cdt_codes: ["D2740", "D2750", "D3310", "D3330", "D5110", "D5213", "D6010", "D6240"],
    category: "pre_authorization",
    title: "Pre-Authorization and Pre-Treatment Estimate Caveat",
    verbatim_text:
      "A pre-authorization or pre-treatment estimate is an informational summary based on current plan terms and is not a guarantee of payment. Final payment depends on active member eligibility, remaining annual maximum, pending claims finalized earlier, and actual services billed on the date of service.",
    effective_updated_at: new Date("2026-01-01T00:00:00Z"),
    policy_recently_updated: false,
    schema_version: "1.0.0"
  }
];

policySeeds.forEach((doc) => {
  targetDb.policy_chunks.replaceOne({ clause_id: doc.clause_id }, doc, { upsert: true });
});

const denialPathSeeds = [
  {
    denial_reason_code: "MISSING_PREOP_XRAY",
    summary: "Claim denied because required pre-operative (and post-operative, if core build-up billed) radiographic documentation was not attached.",
    peer_to_peer_eligible: true,
    required_doc_checklist: [
      "Pre-operative diagnostic x-ray or intraoral photo",
      "Post-operative x-ray confirming core build-up placement (when paired with D2950)",
      "Brief provider clinical narrative"
    ],
    caller_role_guidance: {
      member:
        "Ask your dental office to submit the missing pre-operative x-ray for claim reconsideration. If a clinical necessity question remains after review, your servicing dentist can request a peer-to-peer review with our Utilization Management dental consultant before filing a formal appeal.",
      provider_billing:
        "Submit the pre-operative x-ray (and post-operative radiograph if D2950 core build-up was billed) through the attachment portal referencing the original Claim_ID for reconsideration. If clinical necessity remains contested, initiate a Utilization Management peer-to-peer review prior to submitting a formal written appeal."
    },
    disclaimer_template_key: "DENIAL_CLINICAL_PEER_TO_PEER",
    internal_rep_exception_cue:
      "Internal only: Check whether the attachment arrived on an earlier submission or separate portal channel before advising resubmission; confirm whether reconsideration timing stays within plan filing limits."
  },
  {
    denial_reason_code: "MISSING_PERIO_CHART",
    summary: "Periodontal claim denied because a millimeter periodontal chart and clinical narrative were missing.",
    peer_to_peer_eligible: true,
    required_doc_checklist: [
      "Six-point periodontal chart recording pocket depths and recession in millimeters",
      "Chart notes documenting active periodontal disease",
      "Written clinical narrative detailing treatment course"
    ],
    caller_role_guidance: {
      member:
        "Ask your dental office to send the periodontal pocket-depth chart and treatment notes for reconsideration. If clinical necessity is still questioned, your dentist can request a peer-to-peer review with our Utilization Management dental consultant ahead of a formal appeal.",
      provider_billing:
        "Attach a current periodontal chart in millimeters with clinical chart notes and narrative for reconsideration under the original Claim_ID. If Utilization Management upholds a clinical necessity denial, request a dentist-to-consultant peer-to-peer review before initiating a formal appeal."
    },
    disclaimer_template_key: "DENIAL_CLINICAL_PEER_TO_PEER",
    internal_rep_exception_cue:
      "Internal only: Verify whether periodontal records were scanned under a prior date of service; never issue clinical necessity determinations directly."
  },
  {
    denial_reason_code: "FREQ_LIMIT_EXCEEDED",
    summary: "Procedure exceeded the plan's annual frequency allowance for the benefit year.",
    peer_to_peer_eligible: false,
    required_doc_checklist: [
      "Verify prior approved Claim_IDs counted toward the calendar-year limit",
      "Corrected claim if date of service or procedure code was billed in error"
    ],
    caller_role_guidance: {
      member:
        "This procedure reached the annual frequency limit under your current plan schedule. Review the prior approved visit dates with your dentist; if you believe the count or billing is incorrect, you have the right to request a formal reconsideration or appeal.",
      provider_billing:
        "Frequency allowance for this CDT code has been exhausted in the active benefit year. Verify prior approved claim dates or submit a corrected claim if coded in error; formal appeal instructions apply if contesting benefit application."
    },
    disclaimer_template_key: "DENIAL_CONTRACTUAL_APPEAL",
    internal_rep_exception_cue:
      "Internal only: Check eligibility and prior exception history before discussing any one-time administrative exception. Never promise an exception to the caller."
  },
  {
    denial_reason_code: "PLAN_EXCLUSION",
    summary: "Procedure is excluded (0.00% insurer coinsurance) under the member's enrolled plan contract.",
    peer_to_peer_eligible: false,
    required_doc_checklist: [
      "Plan contract schedule confirmation (Plan_Procedure 0.00% coinsurance)",
      "Alternative covered procedure inquiry or pre-treatment estimate request"
    ],
    caller_role_guidance: {
      member:
        "This procedure code is listed as a non-covered exclusion under your current dental plan tier. You can ask your dentist about covered alternative treatments or submit a written appeal if you believe the plan contract was misapplied.",
      provider_billing:
        "This CDT code carries 0.00% insurer coinsurance under the member's enrolled plan schedule. Confirm alternative covered codes via pre-treatment estimate or follow standard contract appeal procedures."
    },
    disclaimer_template_key: "DENIAL_CONTRACTUAL_APPEAL",
    internal_rep_exception_cue:
      "Internal only: Verify plan effective date and check whether recent policy updates apply; check prior history before considering any one-time administrative exception review."
  },
  {
    denial_reason_code: "DUPLICATE_SUBMISSION",
    summary: "Claim duplicates a previously received submission for the same member, procedure, and date of service.",
    peer_to_peer_eligible: false,
    required_doc_checklist: [
      "Reference original Claim_ID to verify payment or pending status",
      "Submit marked corrected claim only if amending prior coding or billed fields"
    ],
    caller_role_guidance: {
      member:
        "This submission matched an earlier claim for the same visit and procedure. Check the status of the original claim with your representative; no additional action is needed unless the dental office intended to submit a corrected claim.",
      provider_billing:
        "Claim denied as a duplicate of an existing submission. Reference the original Claim_ID for payment status; if updating coding or fees, resubmit explicitly flagged as a corrected claim rather than a new submission."
    },
    disclaimer_template_key: "DENIAL_CONTRACTUAL_APPEAL",
    internal_rep_exception_cue:
      "Internal only: Confirm whether clinical attachments were orphaned on the duplicate submission before closing the call."
  },
  {
    denial_reason_code: "WAITING_PERIOD_ACTIVE",
    summary: "Major service was billed while the member's contractual waiting period remained active.",
    peer_to_peer_eligible: false,
    required_doc_checklist: [
      "Proof of prior continuous creditable dental coverage (if plan allows waiting-period waiver)",
      "Enrollment effective date confirmation"
    ],
    caller_role_guidance: {
      member:
        "This service occurred while your plan's waiting period for major procedures was still active. If you had continuous prior dental coverage before enrolling, ask your representative whether proof of prior coverage can be submitted for review.",
      provider_billing:
        "Service date falls within the plan's contractual waiting period. Member or group administrator must supply creditable prior coverage documentation if eligible for a waiting-period waiver, or await waiting-period expiration."
    },
    disclaimer_template_key: "DENIAL_CONTRACTUAL_APPEAL",
    internal_rep_exception_cue:
      "Internal only: Verify enrollment effective date and check prior exception history before discussing any one-time administrative exception."
  }
];

denialPathSeeds.forEach((doc) => {
  targetDb.denial_resolution_paths.replaceOne(
    { denial_reason_code: doc.denial_reason_code },
    doc,
    { upsert: true }
  );
});

// Sample polymorphic clinical metadata record mirroring Claim 5044 (Taylor Smith pending crown)
targetDb.claim_clinical_metadata.replaceOne(
  { claim_id: NumberInt(5044) },
  {
    claim_id: NumberInt(5044),
    member_id: NumberInt(103),
    cdt_code: "D2750",
    schema_version: "1.0.0",
    plan_snapshot: {
      plan_id: NumberInt(3),
      annual_maximum: NumberDecimal("2500.00"),
      deductible_amount: NumberDecimal("25.00"),
      standard_coinsurance: NumberDecimal("80.00")
    },
    clinical_attachment: {
      attachment_type: "pre_op_radiograph",
      tooth_number: "14",
      x_ray_verified: true,
      clinical_narrative_present: true,
      external_portal_ref: "SYNTH-ATT-5044"
    },
    rework_requirements: [],
    source_origin: "synthetic"
  },
  { upsert: true }
);

print("DentalDB MongoDB validators, indexes, and synthetic reference seeds initialized successfully.");
