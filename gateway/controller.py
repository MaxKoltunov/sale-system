from fastapi import APIRouter

import service
from dto.purchase import PurchaseRequest, PurchaseResult

router = APIRouter()


@router.post("/purchase")
def purchase(order: PurchaseRequest) -> PurchaseResult:
    service.purchase(order.user_id, order.ticket_id)
    return PurchaseResult()
