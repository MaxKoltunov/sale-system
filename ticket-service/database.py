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


def get_tickets(available_only: bool) -> list[dict]:
    query = "SELECT id, event_name, quantity FROM tickets"
    if available_only:
        query += " WHERE quantity > 0"
    with closing(sqlite3.connect(DB_PATH)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(query + " ORDER BY id")
        return [dict(row) for row in rows]


def insert_ticket(event_name: str, quantity: int) -> int:
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        cursor = db.execute(
            "INSERT INTO tickets (event_name, quantity) VALUES (?, ?)",
            (event_name, quantity),
        )
        return cursor.lastrowid


def add_stock(ticket_id: int, quantity: int) -> dict | None:
    # Прибавляем билеты и получаем новый остаток одним запросом.
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.row_factory = sqlite3.Row
        row = db.execute("""
            UPDATE tickets SET quantity = quantity + ?
            WHERE id = ? AND quantity <= ?
            RETURNING id, event_name, quantity
        """, (quantity, ticket_id, 2**63 - 1 - quantity)).fetchone()
        return dict(row) if row else None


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
