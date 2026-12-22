import database
from dto.ticket import Ticket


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


def buy(ticket_id: int) -> None:
    if database.take_one(ticket_id) is None:
        if not database.exists(ticket_id):
            raise TicketError("Ticket not found")
        raise TicketError("Sold out")
