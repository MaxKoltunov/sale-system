import logging

import clients

TICKET_PRICE = 500
logger = logging.getLogger("uvicorn.error")


def purchase(user_id: int, ticket_id: int) -> None:
    # Базовый алгоритм из задания. При ошибке второго шага отката пока нет.
    logger.info("Buying ticket_id=%s for user_id=%s", ticket_id, user_id)
    clients.buy(ticket_id)
    logger.info("Ticket taken, debiting user_id=%s amount=%s", user_id, TICKET_PRICE)
    clients.debit(user_id, TICKET_PRICE)
    logger.info("Purchase completed: user_id=%s ticket_id=%s", user_id, ticket_id)
