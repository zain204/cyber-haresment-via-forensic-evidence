"""Test environment. This file runs before any application module is imported."""

import os
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from dotenv import dotenv_values

BACKEND_DIR = Path(__file__).resolve().parents[1]

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or dotenv_values(
    BACKEND_DIR / ".env"
).get("TEST_DATABASE_URL")

# Environment variables win over the .env file, so the application can never reach the
# development database while tests run.
os.environ["DATABASE_URL"] = (
    TEST_DATABASE_URL
    or "postgresql+psycopg2://postgres:unused@localhost:5432/forensic_test_db"
)
os.environ["SECRET_KEY"] = "test-secret-key-for-automated-tests-only-0123456789abcdef"
os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["DEBUG"] = "true"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["CORS_ORIGINS"] = '["http://localhost:5173"]'
os.environ["AI_SERVICE_URL"] = "http://127.0.0.1:9"  # nothing listens here
os.environ["AI_SERVICE_API_KEY"] = ""


def pytest_collection_modifyitems(config, items):
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integration)
            if not TEST_DATABASE_URL:
                item.add_marker(
                    pytest.mark.skip(reason="TEST_DATABASE_URL is not set in the environment or .env")
                )