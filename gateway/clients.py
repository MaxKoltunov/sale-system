import logging
import os

import httpx

from dto.purchase import BuyRequest, CompensationRequest, DebitRequest, ServiceResponse

logger = logging.getLogger("uvicorn.error")

# В Compose адреса задаются именами сервисов. Без Docker используем локальные порты.
TICKET_URL = os.getenv("TICKET_URL", "http://127.0.0.1:8002")
WALLET_URL = os.getenv("WALLET_URL", "http://127.0.0.1:8001")


class ServiceError(Exception):
    pass


class TicketRejected(ServiceError):
    """Ticket Service подтвердил, что билет не был списан."""


class ServiceTimeout(ServiceError):
    pass


def _post(
    url: str,
    payload: BuyRequest | DebitRequest | CompensationRequest,
    service_name: str,
    *,
    demo_timeout: bool = False,
) -> None:
    try:
        response = httpx.post(
            url, json=payload.model_dump(), trust_env=False,
            headers={"X-Demo-Timeout": "true"} if demo_timeout else {},
            timeout=httpx.Timeout(5, read=1 if demo_timeout else 5),
        )
        result = ServiceResponse.model_validate_json(response.content)
    except httpx.TimeoutException as exc:
        raise ServiceTimeout(f"{service_name} timeout") from exc
    except httpx.RequestError as exc:
        raise ServiceError(f"{service_name} unavailable") from exc
    except ValueError as exc:
        raise ServiceError(f"Invalid response from {service_name}") from exc

    if isinstance(payload, BuyRequest) and response.status_code == 400 and result.status == "error":
        raise TicketRejected(result.message or "Ticket rejected")
    if not response.is_success or result.status != "success":
        raise ServiceError(result.message or f"{service_name} error")


def buy(purchase_id: str, ticket_id: int) -> None:
    payload = BuyRequest(purchase_id=purchase_id, ticket_id=ticket_id)
    _post(f"{TICKET_URL}/buy", payload, "Ticket Service")


def cancel(purchase_id: str) -> None:
    _post(f"{TICKET_URL}/cancel", CompensationRequest(purchase_id=purchase_id), "Ticket Service")


def refund(purchase_id: str) -> None:
    _post(f"{WALLET_URL}/refund", CompensationRequest(purchase_id=purchase_id), "Wallet Service")


def debit(purchase_id: str, user_id: int, amount: int, *, demo_timeout: bool = False) -> int:
    payload = DebitRequest(purchase_id=purchase_id, user_id=user_id, amount=amount)
    url = f"{WALLET_URL}/debit"
    logger.info("purchase_id=%s POST /debit, попытка 1", purchase_id)
    try:
        _post(url, payload, "Wallet Service", demo_timeout=demo_timeout)
        return 1
    except ServiceTimeout:
        # Один повтор с неизменным телом. Бизнес-ошибки повторять нельзя.
        logger.warning("purchase_id=%s Таймаут /debit, попытка 2 с тем же ID", purchase_id)
        _post(url, payload, "Wallet Service")
        return 2
