from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    """Client details that are recorded in audit logs."""

    ip_address: str | None = None
    user_agent: str | None = None