from fastapi import APIRouter, Header, Response

import service
from dto.purchase import PurchaseRequest, PurchaseResult

router = APIRouter()


@router.post("/purchase")
def purchase(
    order: PurchaseRequest,
    response: Response,
    x_demo_timeout: bool = Header(False, description="Проверить повтор /debit после таймаута"),
) -> PurchaseResult:
    purchase_id, attempts = service.purchase(order.user_id, order.ticket_id, demo_timeout=x_demo_timeout)
    response.headers["X-Purchase-Id"] = purchase_id
    response.headers["X-Debit-Attempts"] = str(attempts)
    return PurchaseResult()
