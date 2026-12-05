import app.models  # noqa: F401
from app.core.config import settings
from app.core.constants import UserRole
from app.core.database import SessionLocal
from app.repositories import user_repository
from app.services import user_service
from app.utils.validators import validate_password_strength


def seed_admin() -> None:
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        print("Set ADMIN_EMAIL and ADMIN_PASSWORD in .env first.")
        return

    validate_password_strength(settings.ADMIN_PASSWORD)

    with SessionLocal() as db:
        if user_repository.get_by_email(db, settings.ADMIN_EMAIL):
            print("Admin already exists:", settings.ADMIN_EMAIL)
            return
        user_service.create_user(
            db,
            full_name=settings.ADMIN_FULL_NAME,
            email=settings.ADMIN_EMAIL,
            password=settings.ADMIN_PASSWORD,
            role=UserRole.ADMIN,
        )
        print("Admin created:", settings.ADMIN_EMAIL)


if __name__ == "__main__":
    seed_admin()