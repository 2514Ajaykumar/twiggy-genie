from collections.abc import Iterator
from time import monotonic

from sqlalchemy import create_engine, event, exc
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


settings = get_settings()
engine = create_engine(
    settings.sqlalchemy_url,
    hide_parameters=True,
    pool_use_lifo=True,
    pool_size=5,
    max_overflow=10,
    connect_args={"connect_timeout": 10},
)


# Each pre-ping costs a remote round trip. Probe idle pooled connections only.
# A disconnect during a transaction still propagates. Never replay a statement.
@event.listens_for(engine, "checkin")
def checked_in(connection, record):
    record.info["returned_at"] = monotonic()


@event.listens_for(engine, "checkout")
def check_idle(connection, record, proxy):
    returned = record.info.pop("returned_at", None)
    if returned is None or monotonic() - returned < 10:
        return
    try:
        if engine.dialect.do_ping(connection):
            return
    except engine.dialect.dbapi.Error as error:
        if not engine.dialect.is_disconnect(error, connection, None):
            raise
    raise exc.DisconnectionError("Idle database connection expired")


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session
