import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.core.constants import LedgerEventType, LedgerType

if TYPE_CHECKING:
    from app.models.blockchain_record import BlockchainRecord


@dataclass(frozen=True)
class LedgerEntry:
    """What the application wants to write to the ledger (hashes and IDs only)."""

    event_type: LedgerEventType
    anonymized_case_id: str
    data_hash: str
    evidence_id: uuid.UUID | None = None
    report_id: uuid.UUID | None = None
    custody_entry_id: uuid.UUID | None = None


@dataclass(frozen=True)
class ChainVerification:
    valid: bool
    total_records: int
    verified_records: int
    head_hash: str | None
    broken_at_record_id: uuid.UUID | None
    reason: str | None


class LedgerAdapter(ABC):
    """Common interface so the local ledger and an Ethereum ledger are interchangeable."""

    ledger_type: LedgerType

    @abstractmethod
    def append(self, db: Session, entry: LedgerEntry) -> "BlockchainRecord":
        """Add an entry to the ledger. The caller commits."""

    @abstractmethod
    def verify_chain(self, db: Session) -> ChainVerification:
        """Check that the whole ledger is intact."""