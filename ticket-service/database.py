import logging
import sqlite3
from contextlib import closing
from pathlib import Path
from time import perf_counter
from typing import NamedTuple

logger = logging.getLogger("uvicorn.error")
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
        db.execute("""
            CREATE TABLE IF NOT EXISTS ticket_operations (
                purchase_id TEXT PRIMARY KEY NOT NULL,
                ticket_id INTEGER NOT NULL,
                error TEXT
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS cancellations (
                purchase_id TEXT PRIMARY KEY NOT NULL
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


class SaleResult(NamedTuple):
    error: str | None
    remaining: int | None = None


def take_one(purchase_id: str, ticket_id: int) -> SaleResult:
    with closing(sqlite3.connect(DB_PATH, timeout=3)) as db, db:
        # SQLite допускает только одного писателя на всю базу билетов.
        logger.info("ticket_id=%s Запрос блокировки записи SQLite", ticket_id)
        started = perf_counter()
        db.execute("BEGIN IMMEDIATE")
        elapsed_ms = (perf_counter() - started) * 1000
        logger.info("ticket_id=%s Блокировка получена за %.2f мс", ticket_id, elapsed_ms)

        # Отмена может прийти раньше запоздавшего запроса /buy.
        if db.execute("SELECT 1 FROM cancellations WHERE purchase_id = ?", (purchase_id,)).fetchone():
            return SaleResult("Purchase cancelled")
        previous = db.execute(
            "SELECT ticket_id, error FROM ticket_operations WHERE purchase_id = ?", (purchase_id,)
        ).fetchone()
        if previous is not None:
            return SaleResult(previous[1] if previous[0] == ticket_id else "Purchase ID conflict")

        row = db.execute("""
            UPDATE tickets SET quantity = quantity - 1
            WHERE id = ? AND quantity > 0
            RETURNING quantity
        """, (ticket_id,)).fetchone()
        error = None
        if row is None:
            found = db.execute("SELECT 1 FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            error = "Sold out" if found else "Ticket not found"
        db.execute("""
            INSERT INTO ticket_operations (purchase_id, ticket_id, error) VALUES (?, ?, ?)
        """, (purchase_id, ticket_id, error))

    if row is None:
        logger.info("ticket_id=%s Блокировка снята, списания нет", ticket_id)
        return SaleResult(error)
    logger.info("ticket_id=%s Блокировка снята, билет продан, остаток=%s", ticket_id, row[0])
    return SaleResult(None, row[0])


def cancel_once(purchase_id: str) -> int | None:
    # Маркер отмены и возврат билета фиксируются одной транзакцией.
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        marker = db.execute(
            "INSERT OR IGNORE INTO cancellations (purchase_id) VALUES (?)", (purchase_id,)
        )
        if not marker.rowcount:
            return None
        sale = db.execute("""
            SELECT ticket_id FROM ticket_operations WHERE purchase_id = ? AND error IS NULL
        """, (purchase_id,)).fetchone()
        if sale is None:
            return None
        changed = db.execute("""
            UPDATE tickets SET quantity = quantity + 1 WHERE id = ? AND quantity < ?
        """, (sale[0], 2**63 - 1))
        if not changed.rowcount:
            raise RuntimeError("Cannot restore ticket")  # Откатится и маркер.
        return sale[0]


def exists(ticket_id: int) -> bool:
    with closing(sqlite3.connect(DB_PATH)) as db:
        return db.execute("SELECT 1 FROM tickets WHERE id = ?", (ticket_id,)).fetchone() is not None
