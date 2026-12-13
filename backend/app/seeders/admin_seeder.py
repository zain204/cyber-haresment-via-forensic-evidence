from fastapi import HTTPException

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import SessionLocal
from app.services import user_service
from app.utils.validators import validate_password_strength


def seed_admin() -> None:
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        print("Set ADMIN_EMAIL and ADMIN_PASSWORD in .env first.")
        return

    validate_password_strength(settings.ADMIN_PASSWORD)

    with SessionLocal() as db:
        try:
            user_service.create_initial_admin(
                db, full_name=settings.ADMIN_FULL_NAME, email=settings.ADMIN_EMAIL, password=settings.ADMIN_PASSWORD,
            )
        except HTTPException as exc:
            if exc.status_code == 409:
                raise SystemExit("Administrator setup is closed or the configured email is already in use.") from None
            raise
        print("Administrator account created.")


if __name__ == "__main__":
    seed_admin()
