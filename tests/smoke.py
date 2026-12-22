"""Проверка трёх запущенных сервисов на свежих тестовых базах. Меняет данные."""

import json
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

GATEWAY = "http://127.0.0.1:8000"
WALLET = "http://127.0.0.1:8001"
TICKETS = "http://127.0.0.1:8002"
client = build_opener(ProxyHandler({}))


def request(url, body=None, expected=200):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        response = client.open(req, timeout=10)
    except HTTPError as error:
        response = error
    with response:
        result = json.load(response)
        print(req.get_method(), url, body or "", response.status, result)
        assert response.status == expected, result
        return result


def quantities():
    return {t["id"]: t["quantity"] for t in request(TICKETS + "/available")}


def balance(user_id):
    return request(f"{WALLET}/balance/{user_id}")["balance"]


def check_new_endpoints():
    user = request(WALLET + "/users", {"balance": 1000}, 201)
    assert user["balance"] == 1000 and user in request(WALLET + "/users")
    event = {"event_name": "Акустический концерт", "quantity": 1}
    ticket = request(TICKETS + "/tickets", event, 201)
    ticket_id = ticket["id"]
    assert ticket == {"id": ticket_id, **event} and quantities()[ticket_id] == 1

    order = {"user_id": user["user_id"], "ticket_id": ticket_id}
    assert request(GATEWAY + "/purchase", order) == {"message": "Ticket purchased!"}
    assert balance(user["user_id"]) == 500
    assert ticket_id not in quantities()
    assert {**ticket, "quantity": 0} in request(TICKETS + "/tickets")

    # Пополняем дважды, чтобы проверить сложение с ненулевым остатком.
    stock = {"ticket_id": ticket_id, "quantity": 2}
    for expected in (2, 4):
        assert request(TICKETS + "/tickets/restock", stock) == {**ticket, "quantity": expected}
    assert quantities()[ticket_id] == 4

    request(WALLET + "/users", {"balance": -1}, 400)
    request(TICKETS + "/tickets", {**event, "event_name": "  "}, 400)
    request(TICKETS + "/tickets", {**event, "quantity": -1}, 400)
    request(TICKETS + "/tickets/restock", {**stock, "quantity": 0}, 400)
    request(TICKETS + "/tickets/restock", {**stock, "quantity": 2**63 - 1}, 400)
    missing = request(TICKETS + "/tickets/restock", {**stock, "ticket_id": 999}, 400)
    assert missing["message"] == "Ticket not found"
    assert quantities()[ticket_id] == 4


def main():
    assert balance(1) == 2000 and balance(3) == 100
    assert quantities() == {1: 5, 2: 1, 3: 3}

    # Последний билет покупается ровно один раз. Повтор не меняет баланс.
    order = {"user_id": 1, "ticket_id": 2}
    assert request(GATEWAY + "/purchase", order) == {"message": "Ticket purchased!"}
    assert balance(1) == 1500 and 2 not in quantities()
    assert request(GATEWAY + "/purchase", order, 400)["message"] == "Sold out"
    assert balance(1) == 1500

    amount = {"user_id": 1, "amount": 500}
    assert request(WALLET + "/credit", amount) == {"status": "success"}
    assert balance(1) == 2000
    assert request(WALLET + "/debit", amount) == {"status": "success"}
    assert balance(1) == 1500

    missing = {"user_id": 999, "amount": 500}
    assert request(WALLET + "/debit", missing, 400) == {"status": "error", "message": "User not found"}
    assert request(TICKETS + "/buy", {"ticket_id": 999}, 400)["message"] == "Ticket not found"
    request(WALLET + "/debit", {"user_id": 1, "amount": -500}, 400)
    request(GATEWAY + "/purchase", {"ticket_id": 1}, 400)
    assert balance(1) == 1500 and quantities()[1] == 5

    # Базовый уровень. Билет уже списан к моменту отказа кошелька.
    poor = {"user_id": 3, "ticket_id": 1}
    assert request(GATEWAY + "/purchase", poor, 400)["message"] == "Insufficient funds"
    assert balance(3) == 100 and quantities()[1] == 4
    check_new_endpoints()
    print("OK")


if __name__ == "__main__":
    main()
