from typing import Literal

from fastapi import APIRouter, Header, Query, Response

import service
from dto.purchase import PurchaseRequest, PurchaseResult, PurchaseStatus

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


@router.get("/purchase/status")
def purchase_status(
    user_id: int = Query(gt=0, le=2**63 - 1),
    ticket_id: int = Query(gt=0, le=2**63 - 1),
) -> PurchaseStatus | None:
    """Последняя покупка пользователя на мероприятие. До первой покупки возвращает null."""
    return service.latest_status(user_id, ticket_id)
