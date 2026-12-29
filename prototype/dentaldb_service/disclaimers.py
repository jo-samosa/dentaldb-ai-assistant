"""Hard-coded application/template-layer mandatory disclaimer banners.

Disclaimers are injected deterministically outside LLM generation so language
models can never summarize, soften, or omit legally and clinically critical
caveats (St-Hilaire, 2025).
"""

from typing import Dict, List

DISCLAIMER_TEMPLATES: Dict[str, str] = {
    "PRE_AUTH_NOT_GUARANTEE": (
        "Pre-authorization and benefit estimates are informational summaries based on "
        "current plan terms and are NOT a guarantee of payment. Final payment depends "
        "on active eligibility, remaining annual maximum, pending claims finalized "
        "earlier, and actual services billed on the date of service."
    ),
    "PENDING_BALANCE_TIMING_NOTICE": (
        "Remaining annual maximum reflects finalized approved claims only. Open pending "
        "claims currently in review may reduce the available balance once processed."
    ),
    "DENIAL_CLINICAL_PEER_TO_PEER": (
        "Clinical necessity determinations remain exclusively under Utilization "
        "Management dental consultants. Providers may submit missing clinical records "
        "for reconsideration or request a peer-to-peer review with a Utilization "
        "Management consultant prior to filing a formal written appeal."
    ),
    "DENIAL_CONTRACTUAL_APPEAL": (
        "Benefit determinations follow the active plan contract schedule. Members and "
        "providers retain the right to request reconsideration for billing corrections "
        "or submit a formal written appeal within plan timelines."
    ),
}


def render_disclaimers(keys: List[str]) -> List[str]:
    """Resolve disclaimer template keys in deterministic order without duplicates."""
    seen = set()
    rendered: List[str] = []
    for key in keys:
        if key not in DISCLAIMER_TEMPLATES:
            raise KeyError(f"Unknown mandatory disclaimer key: {key}")
        if key not in seen:
            seen.add(key)
            rendered.append(DISCLAIMER_TEMPLATES[key])
    return rendered
