"""Журнал покупок Gateway. Чужие базы сервис открывать не должен."""

import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "gateway.db"


def init_db() -> None:
    DB_PATH.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS purchases (
                purchase_id TEXT PRIMARY KEY NOT NULL,
                user_id INTEGER NOT NULL,
                ticket_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                status TEXT NOT NULL,
                error TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("CREATE INDEX IF NOT EXISTS purchases_status ON purchases(status)")
        # В Compose один экземпляр Gateway. При его старте старых запросов в работе нет.
        db.execute("""
            UPDATE purchases SET status = 'ROLLBACK_PENDING', updated_at = CURRENT_TIMESTAMP,
                error = COALESCE(error, 'Gateway restarted at ' || status)
            WHERE status IN ('BUYING', 'TICKET_RESERVED', 'PAID')
        """)


def create(purchase_id: str, user_id: int, ticket_id: int, amount: int) -> None:
    # Журнал должен пережить падение даже во время первого HTTP-запроса.
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.execute("""
            INSERT INTO purchases (purchase_id, user_id, ticket_id, amount, status)
            VALUES (?, ?, ?, ?, 'BUYING')
        """, (purchase_id, user_id, ticket_id, amount))


def set_status(purchase_id: str, status: str, error: str | None = None) -> None:
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.execute("""
            UPDATE purchases SET status = ?, error = COALESCE(?, error),
                updated_at = CURRENT_TIMESTAMP
            WHERE purchase_id = ? AND status NOT IN ('COMPLETED', 'ROLLED_BACK')
        """, (status, error, purchase_id))


def pending() -> list[str]:
    with closing(sqlite3.connect(DB_PATH)) as db:
        rows = db.execute("SELECT purchase_id FROM purchases WHERE status = 'ROLLBACK_PENDING'")
        return [row[0] for row in rows]


def latest_purchase(user_id: int, ticket_id: int) -> tuple[str, str] | None:
    with closing(sqlite3.connect(DB_PATH)) as db:
        return db.execute("""
            SELECT purchase_id, status FROM purchases
            WHERE user_id = ? AND ticket_id = ?
            ORDER BY rowid DESC LIMIT 1
        """, (user_id, ticket_id)).fetchone()
