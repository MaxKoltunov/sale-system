"""Проверка повтора /debit при потере ответа после успешного списания."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

GATEWAY = "http://127.0.0.1:8000"
WALLET = "http://127.0.0.1:8001"
TICKETS = "http://127.0.0.1:8002"
client = build_opener(ProxyHandler({}))


def request(url, body=None, *, demo_timeout=False):
    headers = {"Content-Type": "application/json"}
    if demo_timeout:
        headers["X-Demo-Timeout"] = "true"
    data = json.dumps(body).encode() if body is not None else None
    req = Request(url, data=data, headers=headers)
    try:
        with client.open(req, timeout=20) as response:
            return json.load(response), response.headers
    except HTTPError as error:
        raise SystemExit(f"{url} — HTTP {error.code}, {error.read().decode()}") from error
    except URLError as error:
        raise SystemExit(f"Проверьте запуск сервисов. {error}") from error


def main():
    # Денег и билетов достаточно для двух покупок, поэтому дубль будет заметен.
    user, _ = request(WALLET + "/users", {"balance": 1500})
    ticket, _ = request(TICKETS + "/tickets", {"event_name": "Проверка повтора", "quantity": 2})
    user_id, ticket_id = user["user_id"], ticket["id"]
    print(f"user_id={user_id}, ticket_id={ticket_id}")
    print(f"До покупки — {user['balance']} руб., билетов {ticket['quantity']}")
    print("Ответ Wallet задержан на 2 с, таймаут чтения Gateway — 1 с.")

    order = {"user_id": user_id, "ticket_id": ticket_id}
    result, headers = request(GATEWAY + "/purchase", order, demo_timeout=True)
    purchase_id = headers.get("X-Purchase-Id")
    attempts = headers.get("X-Debit-Attempts")
    print(f"purchase_id={purchase_id}")
    print(f"Ответ Gateway — {result.get('message')} Попыток /debit — {attempts}")

    wallet, _ = request(f"{WALLET}/balance/{user_id}")
    tickets, _ = request(TICKETS + "/tickets")
    remaining = next((t["quantity"] for t in tickets if t["id"] == ticket_id), None)
    print(f"После покупки — {wallet['balance']} руб., билетов {remaining}")

    if not purchase_id or attempts != "2" or result.get("message") != "Ticket purchased!":
        raise SystemExit("Повтор после таймаута не подтверждён. Проверьте логи Gateway.")
    if wallet["balance"] != 1000 or remaining != 1:
        raise SystemExit("Ошибка. Ожидались баланс 1000 руб. и один оставшийся билет.")
    print("Проверка пройдена. Две попытки списания, одна оплата на 500 руб., один билет.")


if __name__ == "__main__":
    main()
