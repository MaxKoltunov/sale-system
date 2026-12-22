from fastapi import APIRouter

import service
from dto.ticket import BuyRequest, BuyResult, CancelRequest, CreateTicketRequest, RestockRequest, Ticket

router = APIRouter()


@router.get("/tickets")
def tickets() -> list[Ticket]:
    return service.list_tickets()


@router.post("/tickets", status_code=201)
def create_ticket(event: CreateTicketRequest) -> Ticket:
    return service.create_ticket(event.event_name, event.quantity)


@router.post("/tickets/restock")
def restock(stock: RestockRequest) -> Ticket:
    """Добавить указанное количество билетов к текущему остатку."""
    return service.restock(stock.ticket_id, stock.quantity)


@router.get("/available")
def available() -> list[Ticket]:
    return service.list_tickets(available_only=True)


@router.post("/buy")
def buy(order: BuyRequest) -> BuyResult:
    service.buy(str(order.purchase_id), order.ticket_id)
    return BuyResult()


@router.post("/cancel")
def cancel(operation: CancelRequest) -> BuyResult:
    """Отменить бронирование по ID покупки. Повтор безопасен."""
    service.cancel(str(operation.purchase_id))
    return BuyResult()
