import uuid

from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories import (
    case_repository,
    evidence_repository,
    report_repository,
    timeline_repository,
)
from app.schemas.timeline import TimelineEvent, TimelineOut
from app.services import case_service

PER_SOURCE_CAP = 5000
SNIPPET_CHARS = 300

# Used to order events that happened at the same moment
_ORDER = {
    "case_created": 0,
    "investigator_assigned": 1,
    "evidence_uploaded": 2,
    "message": 3,
    "custody": 4,
    "analysis": 5,
    "review": 6,
    "report_generated": 7,
}

NOTES = [
    "Events marked 'system' show when an action happened in this system.",
    "Events marked 'content' use times written inside the evidence files (for example "
    "message times) in the timezone assumed during parsing.",
    "Messages without a readable time are not placed on the timeline; see undated_message_count.",
]


def _snippet(text: str | None) -> str | None:
    if not text:
        return None
    text = text.strip()
    return text if len(text) <= SNIPPET_CHARS else text[:SNIPPET_CHARS] + "..."


def get_case_timeline(
    db: Session,
    case_id: uuid.UUID,
    user: User,
    *,
    include_messages: bool,
    limit: int,
    offset: int,
) -> TimelineOut:
    case = case_service.get_case_for_user(db, case_id, user)
    truncated = False

    events: list[TimelineEvent] = [
        TimelineEvent(
            occurred_at=case.created_at,
            event_type="case_created",
            time_source="system",
            title=f"Case {case.case_number} created",
            description=case.title,
            actor_id=case.complainant_id,
            reference_id=case.id,
        )
    ]

    for assignment in case_repository.list_assignments(db, case.id):
        suffix = "" if assignment.is_active else " (later removed)"
        events.append(
            TimelineEvent(
                occurred_at=assignment.assigned_at,
                event_type="investigator_assigned",
                time_source="system",
                title="Investigator assigned",
                description=f"Investigator ID {assignment.investigator_id}{suffix}",
                actor_id=assignment.assigned_by,
                reference_id=assignment.id,
            )
        )

    evidence_items = evidence_repository.list_for_case(db, case.id)
    numbers = {item.id: item.evidence_number for item in evidence_items}
    evidence_ids = list(numbers)

    for item in evidence_items:
        events.append(
            TimelineEvent(
                occurred_at=item.created_at,
                event_type="evidence_uploaded",
                time_source="system",
                title=f"Evidence {item.evidence_number} uploaded",
                description=f"{item.original_filename} ({item.source_platform.value})",
                evidence_id=item.id,
                evidence_number=item.evidence_number,
                actor_id=item.uploaded_by,
                reference_id=item.id,
            )
        )

    custody_entries = timeline_repository.list_custody_entries(db, evidence_ids, PER_SOURCE_CAP)
    truncated = truncated or len(custody_entries) >= PER_SOURCE_CAP
    for entry in custody_entries:
        events.append(
            TimelineEvent(
                occurred_at=entry.created_at,
                event_type="custody",
                time_source="system",
                title=f"Evidence {numbers.get(entry.evidence_id, '?')}: {entry.action.value}",
                description=entry.description,
                evidence_id=entry.evidence_id,
                evidence_number=numbers.get(entry.evidence_id),
                actor_id=entry.performed_by,
                reference_id=entry.id,
            )
        )

    results = timeline_repository.list_analysis_results(db, evidence_ids, PER_SOURCE_CAP)
    truncated = truncated or len(results) >= PER_SOURCE_CAP
    for result in results:
        events.append(
            TimelineEvent(
                occurred_at=result.created_at,
                event_type="analysis",
                time_source="system",
                title=(
                    f"AI analysis of {numbers.get(result.evidence_id, '?')}: "
                    f"{result.category.value} / {result.severity.value}"
                ),
                description=f"Model {result.model_version}, confidence {result.confidence:.2f}",
                evidence_id=result.evidence_id,
                evidence_number=numbers.get(result.evidence_id),
                reference_id=result.id,
            )
        )

    reviews = timeline_repository.list_reviews(db, evidence_ids, PER_SOURCE_CAP)
    truncated = truncated or len(reviews) >= PER_SOURCE_CAP
    for review, evidence_id in reviews:
        events.append(
            TimelineEvent(
                occurred_at=review.created_at,
                event_type="review",
                time_source="system",
                title=f"AI result of {numbers.get(evidence_id, '?')} reviewed: {review.decision.value}",
                description=_snippet(review.comments),
                evidence_id=evidence_id,
                evidence_number=numbers.get(evidence_id),
                actor_id=review.reviewer_id,
                reference_id=review.id,
            )
        )

    for report in report_repository.list_for_case(db, case.id):
        events.append(
            TimelineEvent(
                occurred_at=report.created_at,
                event_type="report_generated",
                time_source="system",
                title=f"Report {report.report_number} generated",
                description=report.title,
                actor_id=report.generated_by,
                reference_id=report.id,
            )
        )

    undated_count = 0
    if include_messages:
        messages = timeline_repository.list_dated_messages(db, evidence_ids, PER_SOURCE_CAP)
        truncated = truncated or len(messages) >= PER_SOURCE_CAP
        for message in messages:
            events.append(
                TimelineEvent(
                    occurred_at=message.sent_at,
                    event_type="message",
                    time_source="content",
                    title=message.sender or "Unknown sender",
                    description=_snippet(message.message_text),
                    evidence_id=message.evidence_id,
                    evidence_number=numbers.get(message.evidence_id),
                    reference_id=message.id,
                )
            )
        undated_count = timeline_repository.count_undated_messages(db, evidence_ids)

    events.sort(key=lambda event: (event.occurred_at, _ORDER[event.event_type]))
    page = events[offset : offset + limit]

    return TimelineOut(
        case_id=case.id,
        case_number=case.case_number,
        total_events=len(events),
        returned_events=len(page),
        offset=offset,
        truncated=truncated,
        undated_message_count=undated_count,
        notes=NOTES,
        events=page,
    )