from typing import Literal

from fastapi import APIRouter, Header, Response

import service
from dto.purchase import PurchaseRequest, PurchaseResult

router = APIRouter()


@router.post("/purchase")
def purchase(
    order: PurchaseRequest,
    response: Response,
    x_demo_timeout: bool = Header(False, description="Проверить повтор /debit после таймаута"),
    x_demo_pause: Literal["after-buy", "after-debit"] | None = Header(
        None, description="Пауза 20 с для демонстрации падения Gateway"
    ),
) -> PurchaseResult:
    purchase_id, attempts = service.purchase(
        order.user_id, order.ticket_id, demo_timeout=x_demo_timeout, pause=x_demo_pause
    )
    response.headers["X-Purchase-Id"] = purchase_id
    response.headers["X-Debit-Attempts"] = str(attempts)
    return PurchaseResult()
