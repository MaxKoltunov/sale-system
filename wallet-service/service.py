import logging
import time

import database
from dto.wallet import Balance, DebitRequest

logger = logging.getLogger("uvicorn.error")


class WalletError(Exception):
    pass


def list_users() -> list[Balance]:
    return [Balance(**row) for row in database.get_users()]


def create_user(balance: int) -> Balance:
    user_id = database.insert_user(balance)
    return Balance(user_id=user_id, balance=balance)


def get_balance(user_id: int) -> int:
    balance = database.get_balance(user_id)
    if balance is None:
        raise WalletError("User not found")
    return balance


def debit(operation: DebitRequest, *, demo_timeout: bool = False) -> None:
    purchase_id = str(operation.purchase_id)
    result = database.debit_once(purchase_id, operation.user_id, operation.amount)
    if result.repeated:
        logger.info("purchase_id=%s Повтор /debit, баланс не изменён", purchase_id)
    if result.error:
        logger.warning("purchase_id=%s Отказ: %s", purchase_id, result.error)
        raise WalletError(result.error)
    if result.repeated:
        return

    logger.info("purchase_id=%s Списано %s руб., user_id=%s",
                purchase_id, operation.amount, operation.user_id)
    if demo_timeout:
        # Транзакция уже завершена. Повторный запрос может сразу прочитать результат.
        logger.info("purchase_id=%s Задержка ответа на 2 с после списания", purchase_id)
        time.sleep(2)


def credit(user_id: int, amount: int) -> None:
    if not database.change_balance(user_id, amount):
        get_balance(user_id)
        raise WalletError("Balance limit exceeded")


def refund(purchase_id: str) -> None:
    amount = database.refund_once(purchase_id)
    if amount is None:
        logger.info("purchase_id=%s Возврат без изменения баланса", purchase_id)
    else:
        logger.info("purchase_id=%s Возвращено %s руб.", purchase_id, amount)
