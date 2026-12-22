import logging

import database
from dto.ticket import Ticket

logger = logging.getLogger("uvicorn.error")


class TicketError(Exception):
    pass


def list_tickets(*, available_only: bool = False) -> list[Ticket]:
    return [Ticket(**row) for row in database.get_tickets(available_only)]


def create_ticket(event_name: str, quantity: int) -> Ticket:
    ticket_id = database.insert_ticket(event_name, quantity)
    return Ticket(id=ticket_id, event_name=event_name, quantity=quantity)


def restock(ticket_id: int, quantity: int) -> Ticket:
    row = database.add_stock(ticket_id, quantity)
    if row is None:
        if not database.exists(ticket_id):
            raise TicketError("Ticket not found")
        raise TicketError("Quantity limit exceeded")
    return Ticket(**row)


def buy(purchase_id: str, ticket_id: int) -> None:
    result = database.take_one(purchase_id, ticket_id)
    if result.error:
        raise TicketError(result.error)
    if result.remaining is None:
        logger.info("purchase_id=%s Повтор /buy, остаток не изменён", purchase_id)
    else:
        logger.info("purchase_id=%s ticket_id=%s Бронь подтверждена", purchase_id, ticket_id)


def cancel(purchase_id: str) -> None:
    ticket_id = database.cancel_once(purchase_id)
    if ticket_id is None:
        logger.info("purchase_id=%s Отмена без изменения остатка", purchase_id)
    else:
        logger.info("purchase_id=%s Возвращён билет ticket_id=%s", purchase_id, ticket_id)
