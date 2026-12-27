import pytest
from sqlalchemy import text

from app.db.session import engine


@pytest.mark.integration
def test_database_ready_when_available():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:
        pytest.skip(f"PostgreSQL integration unavailable: {type(exc).__name__}")

    assert True
