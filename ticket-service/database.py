import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "tickets.db"


def init_db() -> None:
    DB_PATH.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY,
                event_name TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity >= 0)
            )
        """)
        # Повторный запуск не пополняет распроданные билеты.
        db.executemany(
            "INSERT OR IGNORE INTO tickets (id, event_name, quantity) VALUES (?, ?, ?)",
            [(1, "Рок-концерт", 5), (2, "Вечер джаза", 1), (3, "Симфонический концерт", 3)],
        )


def get_available() -> list[dict]:
    with closing(sqlite3.connect(DB_PATH)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT id, event_name, quantity FROM tickets WHERE quantity > 0 ORDER BY id")
        return [dict(row) for row in rows]


def take_one(ticket_id: int) -> bool:
    # Уменьшаем остаток только при наличии хотя бы одного билета.
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        result = db.execute("""
            UPDATE tickets SET quantity = quantity - 1
            WHERE id = ? AND quantity > 0
        """, (ticket_id,))
        return result.rowcount == 1


def exists(ticket_id: int) -> bool:
    with closing(sqlite3.connect(DB_PATH)) as db:
        return db.execute("SELECT 1 FROM tickets WHERE id = ?", (ticket_id,)).fetchone() is not None
