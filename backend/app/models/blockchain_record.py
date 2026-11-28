import uuid

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import LedgerEventType, LedgerType
from app.core.database import Base
from app.models.mixins import CreatedAtMixin, UUIDMixin, enum_column


class BlockchainRecord(UUIDMixin, CreatedAtMixin, Base):
    """Ledger entry. Only hashes and anonymized IDs are stored, never private data."""

    __tablename__ = "blockchain_records"

    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("evidence.id", ondelete="RESTRICT"), index=True
    )
    report_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reports.id", ondelete="RESTRICT"), index=True
    )
    custody_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("custody_entries.id", ondelete="RESTRICT"), unique=True
    )
    event_type: Mapped[LedgerEventType] = enum_column(LedgerEventType)
    ledger_type: Mapped[LedgerType] = enum_column(
        LedgerType, default=LedgerType.LOCAL
    )
    anonymized_case_id: Mapped[str] = mapped_column(String(64))
    data_hash: Mapped[str] = mapped_column(String(64))
    previous_hash: Mapped[str | None] = mapped_column(String(64))
    record_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    tx_hash: Mapped[str | None] = mapped_column(String(100))
    block_number: Mapped[int | None] = mapped_column(BigInteger)