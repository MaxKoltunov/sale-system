from fastapi import APIRouter

import service
from dto.ticket import BuyRequest, BuyResult, Ticket

router = APIRouter()


@router.get("/available")
def available() -> list[Ticket]:
    return service.available()


@router.post("/buy")
def buy(order: BuyRequest) -> BuyResult:
    service.buy(order.ticket_id)
    return BuyResult()
