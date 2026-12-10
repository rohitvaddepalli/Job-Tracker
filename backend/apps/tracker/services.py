import logging
from datetime import datetime

from django.contrib.postgres.search import TrigramSimilarity
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.ingestion.parser import JobEmailExtraction
from apps.tracker.models import (
    ApplicationStatus,
    EmailEvent,
    EmailEventType,
    JobApplication,
    normalize_company_name,
)

logger = logging.getLogger(__name__)

STAGE_RANK = {
    ApplicationStatus.APPLIED: 1,
    ApplicationStatus.ASSESSMENT: 2,
    ApplicationStatus.INTERVIEW: 3,
    ApplicationStatus.OFFER: 4,
}

HIGH_SIGNAL_EVENTS = {
    EmailEventType.ASSESSMENT,
    EmailEventType.INTERVIEW,
    EmailEventType.OFFER,
    EmailEventType.RECRUITER_REPLY,
}


def find_matching_application(
    user_id,
    normalized_company: str,
    role_title: str | None,
) -> tuple[JobApplication | None, bool]:
    """Tier 2 & Tier 3 matching. Returns (matched_application, is_ambiguous)."""
    if not normalized_company:
        return None, False

    open_apps = JobApplication.objects.filter(user_id=user_id).exclude(
        status=ApplicationStatus.REJECTED
    )

    # Tier 2: Exact normalized company match
    exact_qs = open_apps.filter(normalized_company=normalized_company).order_by(
        "-last_activity_at"
    )
    exact_count = exact_qs.count()
    if exact_count == 1:
        return exact_qs.first(), False
    if exact_count > 1:
        if role_title:
            best_role = (
                exact_qs.annotate(role_sim=TrigramSimilarity("role_title", role_title))
                .filter(role_sim__gte=0.45)
                .order_by("-role_sim", "-last_activity_at")
                .first()
            )
            if best_role:
                return best_role, False
        return None, True

    # Tier 3: PostgreSQL TrigramSimilarity fuzzy match
    candidates = (
        open_apps.annotate(
            company_sim=TrigramSimilarity("normalized_company", normalized_company)
        )
        .filter(company_sim__gte=0.55)
        .order_by("-company_sim", "-last_activity_at")
    )
    cand_count = candidates.count()
    if cand_count == 1:
        return candidates.first(), False
    if cand_count > 1:
        if role_title:
            best_role = (
                candidates.annotate(role_sim=TrigramSimilarity("role_title", role_title))
                .filter(role_sim__gte=0.45)
                .order_by("-role_sim", "-company_sim")
                .first()
            )
            if best_role:
                return best_role, False
        return None, True

    return None, False


def _parse_deadline(deadline_iso: str | None) -> datetime | None:
    if not deadline_iso:
        return None
    parsed = parse_datetime(deadline_iso)
    if parsed and timezone.is_naive(parsed):
        return timezone.make_aware(parsed, timezone.utc)
    return parsed


def _apply_status_transition(
    application: JobApplication,
    event_type: str,
    received_at: datetime,
    action_required: bool,
    deadline: datetime | None,
) -> None:
    if not application.is_status_locked:
        if event_type == EmailEventType.REJECTED:
            application.status = ApplicationStatus.REJECTED
        elif event_type in STAGE_RANK:
            current_rank = STAGE_RANK.get(application.status, 0)
            new_rank = STAGE_RANK[event_type]
            if new_rank > current_rank:
                application.status = event_type

    if received_at > application.last_activity_at:
        application.last_activity_at = received_at
    if action_required:
        application.action_required = True
    if deadline and (not application.next_deadline or deadline > application.next_deadline):
        application.next_deadline = deadline

    application.save(
        update_fields=[
            "status",
            "last_activity_at",
            "action_required",
            "next_deadline",
            "updated_at",
        ]
    )


def upsert_application_from_event(
    *,
    user_id,
    gmail_message_id: str,
    gmail_thread_id: str,
    sender_name: str,
    sender_email: str,
    subject: str,
    received_at: datetime,
    extraction: JobEmailExtraction,
    source_platform: str | None = None,
    needs_review_override: bool = False,
) -> EmailEvent | None:
    """Idempotent 4-tier matcher and state-machine updater."""
    if EmailEvent.objects.filter(user_id=user_id, gmail_message_id=gmail_message_id).exists():
        return None

    company_name = (extraction.company_name or "").strip() or "Unknown Company"
    role_title = (extraction.role_title or "").strip() or "Software Engineer"
    normalized_company = normalize_company_name(company_name)
    deadline = _parse_deadline(extraction.deadline_iso)

    application: JobApplication | None = None
    needs_review = needs_review_override

    # Tier 1: Exact gmail_thread_id match
    thread_match = (
        EmailEvent.objects.filter(
            user_id=user_id,
            gmail_thread_id=gmail_thread_id,
            application__isnull=False,
        )
        .select_related("application")
        .order_by("-received_at")
        .first()
    )
    if thread_match:
        application = thread_match.application
    else:
        # Tier 2 & 3: Company + Role fuzzy match
        matched_app, is_ambiguous = find_matching_application(
            user_id=user_id,
            normalized_company=normalized_company,
            role_title=extraction.role_title,
        )
        if matched_app:
            application = matched_app
        elif is_ambiguous:
            needs_review = True

    try:
        with transaction.atomic():
            # Tier 4: Create new application for "applied", or flag needs_review for follow-ups
            if application is None and not needs_review:
                if extraction.event_type == EmailEventType.APPLIED:
                    application = JobApplication.objects.create(
                        user_id=user_id,
                        company_name=company_name,
                        role_title=role_title,
                        status=ApplicationStatus.APPLIED,
                        source_platform=source_platform,
                        action_required=extraction.action_required,
                        next_deadline=deadline,
                        applied_at=received_at,
                        last_activity_at=received_at,
                    )
                else:
                    needs_review = True
            elif application is not None:
                _apply_status_transition(
                    application=application,
                    event_type=extraction.event_type,
                    received_at=received_at,
                    action_required=extraction.action_required,
                    deadline=deadline,
                )

            event = EmailEvent.objects.create(
                user_id=user_id,
                application=application,
                gmail_message_id=gmail_message_id,
                gmail_thread_id=gmail_thread_id,
                sender_name=sender_name[:200],
                sender_email=sender_email[:255],
                subject=subject[:500],
                event_type=extraction.event_type,
                ai_summary=extraction.summary or subject[:140],
                ai_confidence=extraction.confidence,
                action_required=extraction.action_required,
                extracted_deadline=deadline,
                needs_review=needs_review,
                received_at=received_at,
            )

            from apps.notifications.services import dispatch_alert

            transaction.on_commit(lambda: dispatch_alert(event))
            return event
    except IntegrityError:
        logger.info(
            "Duplicate gmail_message_id=%s for user=%s; skipped.",
            gmail_message_id,
            user_id,
        )
        return None
