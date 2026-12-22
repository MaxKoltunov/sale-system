import os

import httpx

from dto.purchase import BuyRequest, DebitRequest, ServiceResponse

# В Compose адреса задаются именами сервисов. Без Docker используем локальные порты.
TICKET_URL = os.getenv("TICKET_URL", "http://127.0.0.1:8002")
WALLET_URL = os.getenv("WALLET_URL", "http://127.0.0.1:8001")


class ServiceError(Exception):
    pass


def _post(url: str, payload: BuyRequest | DebitRequest, service_name: str) -> None:
    try:
        response = httpx.post(url, json=payload.model_dump(), timeout=5, trust_env=False)
        result = ServiceResponse.model_validate_json(response.content)
    except httpx.RequestError as exc:
        raise ServiceError(f"{service_name} unavailable") from exc
    except ValueError as exc:
        raise ServiceError(f"Invalid response from {service_name}") from exc

    if not response.is_success or result.status != "success":
        raise ServiceError(result.message or f"{service_name} error")


def buy(ticket_id: int) -> None:
    _post(f"{TICKET_URL}/buy", BuyRequest(ticket_id=ticket_id), "Ticket Service")


def debit(user_id: int, amount: int) -> None:
    _post(f"{WALLET_URL}/debit", DebitRequest(user_id=user_id, amount=amount), "Wallet Service")
