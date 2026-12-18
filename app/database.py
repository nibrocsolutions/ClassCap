"""SQLite engine that takes a reserved lock at the start of every write.

Signup checks the seat count and inserts in one IMMEDIATE transaction, so two
people claiming the last seat cannot both succeed. WAL mode lets the catalog
keep loading while a signup commits.
"""

from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine


def make_engine(url: str) -> Engine:
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection, _connection_record) -> None:
        # Let SQLAlchemy emit BEGIN itself. Otherwise pysqlite commits early.
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=8000")
        cursor.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn) -> None:
        # RESERVED lock up front, so the seat check and the insert stay together.
        conn.exec_driver_sql("BEGIN IMMEDIATE")

    return engine
