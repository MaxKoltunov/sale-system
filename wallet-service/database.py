import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "wallets.db"


def init_db() -> None:
    DB_PATH.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                balance INTEGER NOT NULL CHECK (balance >= 0)
            )
        """)
        # При перезапуске не перезаписываем уже изменённые балансы.
        db.executemany(
            "INSERT OR IGNORE INTO users (id, balance) VALUES (?, ?)",
            [(1, 2000), (2, 500), (3, 100)],
        )


def get_users() -> list[dict]:
    with closing(sqlite3.connect(DB_PATH)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT id AS user_id, balance FROM users ORDER BY id")
        return [dict(row) for row in rows]


def insert_user(balance: int) -> int:
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        cursor = db.execute("INSERT INTO users (balance) VALUES (?)", (balance,))
        return cursor.lastrowid


def get_balance(user_id: int) -> int | None:
    with closing(sqlite3.connect(DB_PATH)) as db:
        row = db.execute("SELECT balance FROM users WHERE id = ?", (user_id,)).fetchone()
        return row[0] if row else None


def change_balance(user_id: int, delta: int) -> bool:
    # Проверяем границы и меняем баланс одним запросом в одной транзакции.
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        result = db.execute("""
            UPDATE users SET balance = balance + ?
            WHERE id = ? AND balance + ? BETWEEN 0 AND ?
        """, (delta, user_id, delta, 2**63 - 1))
        return result.rowcount == 1
