import logging
import time
from threading import Event
from uuid import uuid4

import clients
import database
from dto.purchase import PurchaseStatus

TICKET_PRICE = 500
logger = logging.getLogger("uvicorn.error")


def rollback(purchase_id: str, reason: str | None = None) -> None:
    # При таймауте неизвестно, успел ли сервис выполнить запрос.
    # Каждый сервис проверяет свой журнал и отменяет только выполненное действие.
    failed = False
    for compensate in (clients.refund, clients.cancel):
        try:
            compensate(purchase_id)
        except clients.ServiceError as exc:
            failed = True
            logger.warning("purchase_id=%s %s: %s", purchase_id, compensate.__name__, exc)

    status = "ROLLBACK_PENDING" if failed else "ROLLED_BACK"
    database.set_status(purchase_id, status, reason)
    logger.info("purchase_id=%s Откат: %s", purchase_id, status)


def recover(stop: Event) -> None:
    # Повторяем только отложенные откаты. Активные покупки не трогаем.
    while not stop.is_set():
        try:
            for purchase_id in database.pending():
                if stop.is_set():
                    return
                logger.info("purchase_id=%s Восстановление незавершённой покупки", purchase_id)
                rollback(purchase_id)
        except Exception:
            logger.exception("Ошибка восстановления, попытка будет повторена")
        stop.wait(3)


def demo_pause(stage: str, requested: str | None, purchase_id: str) -> None:
    if stage == requested:
        # Даём тесту время остановить процесс снаружи. Сам API процесс не завершает.
        logger.warning("purchase_id=%s Пауза 20 с на этапе %s", purchase_id, stage)
        time.sleep(20)
        raise clients.ServiceError("Demo pause expired")


def purchase(
    user_id: int, ticket_id: int, *, demo_timeout: bool = False, pause: str | None = None
) -> tuple[str, int]:
    purchase_id = str(uuid4())
    database.create(purchase_id, user_id, ticket_id, TICKET_PRICE)
    logger.info("purchase_id=%s Покупка ticket_id=%s user_id=%s", purchase_id, ticket_id, user_id)
    try:
        clients.buy(purchase_id, ticket_id)
        database.set_status(purchase_id, "TICKET_RESERVED")
        demo_pause("after-buy", pause, purchase_id)

        attempts = clients.debit(purchase_id, user_id, TICKET_PRICE, demo_timeout=demo_timeout)
        database.set_status(purchase_id, "PAID")
        demo_pause("after-debit", pause, purchase_id)
        database.set_status(purchase_id, "COMPLETED")
    except clients.TicketRejected as exc:
        # При подтверждённом отказе брони нет, запрос в Wallet ещё не отправлен.
        database.set_status(purchase_id, "ROLLED_BACK", str(exc))
        raise
    except clients.ServiceError as exc:
        logger.warning("purchase_id=%s Причина отката: %s", purchase_id, exc)
        rollback(purchase_id, str(exc))
        raise

    logger.info("purchase_id=%s Покупка завершена, попыток /debit: %s", purchase_id, attempts)
    return purchase_id, attempts


def latest_status(user_id: int, ticket_id: int) -> PurchaseStatus | None:
    row = database.latest_purchase(user_id, ticket_id)
    if row is None:
        return None
    purchase_id, status = row
    # Для поиска в логах достаточно начала UUID. Полный ID используется для возвратов.
    return PurchaseStatus(log_prefix=purchase_id[:13], status=status)
