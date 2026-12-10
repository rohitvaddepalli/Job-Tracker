import re

ATS_DOMAINS = (
    "greenhouse.io",
    "lever.co",
    "myworkday.com",
    "ashbyhq.com",
    "icims.com",
    "smartrecruiters.com",
    "bamboohr.com",
    "workablemail.com",
    "linkedin.com",
    "jobvite.com",
    "taleo.net",
)

HIGH_INTENT_PHRASES = (
    "application",
    "applied",
    "thank you for applying",
    "thanks for applying",
    "interview",
    "assessment",
    "coding challenge",
    "hackerrank",
    "codility",
    "codesignal",
    "offer",
    "unfortunately",
    "moving forward",
    "next steps",
    "recruiter",
    "hiring team",
    "talent acquisition",
)

AUTO_DROP_SUBJECT_PATTERNS = (
    r"^accepted:",
    r"^declined:",
    r"^tentative:",
    r"\b(otp|verification code|2fa|two-factor|one-time password)\b",
    r"\b(invoice|receipt|order confirmation|payment received|billing)\b",
)


def is_ats_domain(sender_email: str) -> bool:
    domain = sender_email.lower().split("@")[-1] if "@" in sender_email else ""
    return any(domain == ats or domain.endswith(f".{ats}") for ats in ATS_DOMAINS)


def should_process_email(
    sender_email: str,
    subject: str,
    headers: dict[str, str] | None = None,
    snippet: str = "",
) -> bool:
    """Stage 1 fast heuristic pre-filter. Returns True if email should proceed to LLM."""
    normalized_headers = {k.lower(): v for k, v in (headers or {}).items()}
    subj_lower = (subject or "").lower()
    combined_text = f"{subj_lower} {(snippet or '').lower()}"

    # Always allow known ATS domains
    if is_ats_domain(sender_email):
        return True

    # Auto-drop calendar responses, OTPs, and receipts
    for pattern in AUTO_DROP_SUBJECT_PATTERNS:
        if re.search(pattern, subj_lower):
            return False

    # Drop bulk marketing newsletters unless they contain high-intent job keywords
    has_unsubscribe = "list-unsubscribe" in normalized_headers
    has_high_intent = any(phrase in combined_text for phrase in HIGH_INTENT_PHRASES)

    if has_unsubscribe and not has_high_intent:
        return False

    return has_high_intent
