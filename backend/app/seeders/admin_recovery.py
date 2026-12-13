"""Local operator command for the sole administrator account."""

import argparse
import sys
from getpass import getpass

from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.repositories import admin_repository, user_repository
from app.services import audit_service
from app.utils.validators import validate_password_strength


def recover_admin(db: Session, password: str | None) -> None:
    replacement = hash_password(validate_password_strength(password)) if password is not None else None
    user_repository.lock_admin_provisioning(db)
    admins = user_repository.administrators(db)
    if len(admins) != 1:
        raise ValueError("Recovery requires exactly one administrator. Escalate account reconciliation to the operator.")
    admin = user_repository.lock_by_id(db, admins[0].id)
    if admin is None:
        raise ValueError("The administrator changed during recovery. Retry after maintenance.")
    if replacement is not None:
        admin.password_hash = replacement
        admin.is_active = True
    revoked = admin_repository.revoke_user_tokens(db, admin.id)
    audit_service.log_event(db, "auth.admin_recovery", user_id=admin.id,
                            details={"revoked_sessions": revoked, "password_reset": replacement is not None})
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset-password", action="store_true", help="Prompt privately for a new password and enable the account.")
    args = parser.parse_args()
    if input("Confirm maintenance on the configured database by typing RECOVER: ") != "RECOVER":
        raise SystemExit("Recovery cancelled.")
    password = None
    if args.reset_password:
        if not sys.stdin.isatty():
            raise SystemExit("Password recovery requires an interactive terminal.")
        password = getpass("New administrator password: ")
        if password != getpass("Confirm new password: "):
            raise SystemExit("Passwords do not match.")
    try:
        with SessionLocal() as db:
            recover_admin(db, password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("Administrator recovery completed.")


if __name__ == "__main__":
    main()
