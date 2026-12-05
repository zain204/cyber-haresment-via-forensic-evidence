import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.constants import EntityType
from app.models.extracted_entity import ExtractedEntity
from app.models.extracted_message import ExtractedMessage


def replace_for_evidence(
    db: Session,
    evidence_id: uuid.UUID,
    message_rows: list[dict],
    entity_rows: list[dict],
) -> None:
    """Replace all extracted rows of an evidence item. The caller commits."""
    db.execute(delete(ExtractedEntity).where(ExtractedEntity.evidence_id == evidence_id))
    db.execute(delete(ExtractedMessage).where(ExtractedMessage.evidence_id == evidence_id))
    db.add_all([ExtractedMessage(**row) for row in message_rows])
    db.flush()
    db.add_all([ExtractedEntity(**row) for row in entity_rows])
    db.flush()


def list_messages(
    db: Session, evidence_id: uuid.UUID, limit: int, offset: int
) -> list[ExtractedMessage]:
    stmt = (
        select(ExtractedMessage)
        .where(ExtractedMessage.evidence_id == evidence_id)
        .order_by(ExtractedMessage.sequence_no)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))


def list_entities(
    db: Session,
    evidence_id: uuid.UUID,
    entity_type: EntityType | None,
    limit: int,
    offset: int,
) -> list[ExtractedEntity]:
    stmt = select(ExtractedEntity).where(ExtractedEntity.evidence_id == evidence_id)
    if entity_type is not None:
        stmt = stmt.where(ExtractedEntity.entity_type == entity_type)
    stmt = (
        stmt.order_by(ExtractedEntity.entity_type, ExtractedEntity.value, ExtractedEntity.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))