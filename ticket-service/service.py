import database
from dto.ticket import Ticket


class TicketError(Exception):
    pass


def available() -> list[Ticket]:
    return [Ticket(**row) for row in database.get_available()]


def buy(ticket_id: int) -> None:
    if not database.take_one(ticket_id):
        if not database.exists(ticket_id):
            raise TicketError("Ticket not found")
        raise TicketError("Sold out")
