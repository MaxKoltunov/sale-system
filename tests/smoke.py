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
    print("OK")


if __name__ == "__main__":
    main()
