import uuid
from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import DateTime, Enum, func
from sqlalchemy.orm import Mapped, mapped_column


def enum_column(enum_cls: type[PyEnum], **kwargs):
    """Store a Python enum as VARCHAR using its values (no native PostgreSQL enum)."""
    return mapped_column(
        Enum(
            enum_cls,
            native_enum=False,
            length=40,
            values_callable=lambda e: [m.value for m in e],
        ),
        **kwargs,
    )


class UUIDMixin:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class TimestampMixin(CreatedAtMixin):
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )