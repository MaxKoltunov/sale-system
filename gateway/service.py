import logging
from uuid import uuid4

import clients

TICKET_PRICE = 500
logger = logging.getLogger("uvicorn.error")


def purchase(user_id: int, ticket_id: int, *, demo_timeout: bool = False) -> tuple[str, int]:
    purchase_id = str(uuid4())
    logger.info("purchase_id=%s Покупка ticket_id=%s user_id=%s", purchase_id, ticket_id, user_id)
    clients.buy(ticket_id)
    # Повторяется только списание. Билет уже получен.
    attempts = clients.debit(purchase_id, user_id, TICKET_PRICE, demo_timeout=demo_timeout)
    logger.info("purchase_id=%s Покупка завершена, попыток /debit: %s", purchase_id, attempts)
    return purchase_id, attempts
