import sqlite3
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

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
        db.execute("""
            CREATE TABLE IF NOT EXISTS debit_operations (
                purchase_id TEXT PRIMARY KEY NOT NULL,
                user_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                error TEXT
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS refunds (
                purchase_id TEXT PRIMARY KEY NOT NULL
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


class DebitResult(NamedTuple):
    error: str | None
    repeated: bool


def debit_once(purchase_id: str, user_id: int, amount: int) -> DebitResult:
    # Блокируем запись до проверки ID, чтобы два одновременных запроса
    # не могли оба принять одну и ту же операцию за новую.
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        # Если компенсация опередила /debit, позднее списание запрещено.
        if db.execute("SELECT 1 FROM refunds WHERE purchase_id = ?", (purchase_id,)).fetchone():
            return DebitResult("Purchase cancelled", True)
        previous = db.execute("""
            SELECT user_id, amount, error FROM debit_operations WHERE purchase_id = ?
        """, (purchase_id,)).fetchone()
        if previous is not None:
            if previous[:2] != (user_id, amount):
                return DebitResult("Purchase ID conflict", True)
            return DebitResult(previous[2], True)

        changed = db.execute("""
            UPDATE users SET balance = balance - ?
            WHERE id = ? AND balance >= ?
        """, (amount, user_id, amount))
        error = None
        if changed.rowcount == 0:
            user = db.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone()
            error = "Insufficient funds" if user else "User not found"

        # Фиксируем результат и изменение баланса вместе. При сбое откатятся оба.
        db.execute("""
            INSERT INTO debit_operations (purchase_id, user_id, amount, error)
            VALUES (?, ?, ?, ?)
        """, (purchase_id, user_id, amount, error))
        return DebitResult(error, False)


def change_balance(user_id: int, delta: int) -> bool:
    # Проверяем границы и меняем баланс одним запросом в одной транзакции.
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        result = db.execute("""
            UPDATE users SET balance = balance + ?
            WHERE id = ? AND balance + ? BETWEEN 0 AND ?
        """, (delta, user_id, delta, 2**63 - 1))
        return result.rowcount == 1


def refund_once(purchase_id: str) -> int | None:
    # Сумму и кошелёк берём только из фактического списания.
    with closing(sqlite3.connect(DB_PATH)) as db, db:
        marker = db.execute(
            "INSERT OR IGNORE INTO refunds (purchase_id) VALUES (?)", (purchase_id,)
        )
        if not marker.rowcount:
            return None
        debit = db.execute("""
            SELECT user_id, amount FROM debit_operations
            WHERE purchase_id = ? AND error IS NULL
        """, (purchase_id,)).fetchone()
        if debit is None:
            return None
        user_id, amount = debit
        changed = db.execute("""
            UPDATE users SET balance = balance + ? WHERE id = ? AND balance <= ?
        """, (amount, user_id, 2**63 - 1 - amount))
        if not changed.rowcount:
            raise RuntimeError("Cannot refund payment")  # Откатится и маркер.
        return amount
