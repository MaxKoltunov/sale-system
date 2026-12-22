"""Десять покупателей одновременно пытаются купить один билет через Gateway."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

GATEWAY = "http://127.0.0.1:8000"
WALLET = "http://127.0.0.1:8001"
TICKETS = "http://127.0.0.1:8002"
BUYERS = 10
PRICE = 500


def request(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        response = build_opener(ProxyHandler({})).open(req, timeout=15)
    except HTTPError as error:
        # Отказ Sold out приходит с HTTP 400. Проверяем его текст отдельно.
        response = error
    with response:
        return response.status, json.load(response)


def create(url, body):
    status, result = request(url, body)
    if status != 201:
        raise SystemExit(f"Ошибка создания {url} — HTTP {status}, {result}")
    return result


def get_all(url):
    status, result = request(url)
    if status != 200:
        raise SystemExit(f"Ошибка чтения {url} — HTTP {status}, {result}")
    return result


def main():
    # Новые записи позволяют повторить проверку без сброса существующих баз.
    ticket = create(TICKETS + "/tickets", {"event_name": "Последний билет", "quantity": 1})
    ticket_id = ticket["id"]
    users = [create(WALLET + "/users", {"balance": PRICE})["user_id"] for _ in range(BUYERS)]
    print(f"Мероприятие {ticket_id}. Билетов до покупки — {ticket['quantity']}. Покупателей — {BUYERS}.")

    start = Barrier(BUYERS)

    def purchase(user_id):
        # Каждый поток ждёт готовности остальных перед отправкой запроса.
        start.wait(timeout=10)
        return request(GATEWAY + "/purchase", {"user_id": user_id, "ticket_id": ticket_id})

    with ThreadPoolExecutor(max_workers=BUYERS) as pool:
        results = list(pool.map(purchase, users))

    winners = []
    sold_out = 0
    for user_id, (status, body) in zip(users, results):
        print(f"Пользователь {user_id} — HTTP {status}, {body.get('message')}")
        if status == 200 and body.get("message") == "Ticket purchased!":
            winners.append(user_id)
        elif status == 400 and body.get("message") == "Sold out":
            sold_out += 1

    # /available скрывает распроданные концерты, поэтому читаем полный список.
    quantities = {t["id"]: t["quantity"] for t in get_all(TICKETS + "/tickets")}
    remaining = quantities.get(ticket_id)
    balances = {u["user_id"]: u["balance"] for u in get_all(WALLET + "/users")}
    paid = [uid for uid in users if balances.get(uid) == 0]
    print(f"Успешных покупок — {len(winners)}. Отказов Sold out — {sold_out}.")
    print(f"Остаток билетов — {remaining}. Списания по {PRICE} руб. у покупателей — {paid}.")

    if len(winners) != 1 or sold_out != BUYERS - 1 or remaining != 0:
        raise SystemExit("ОШИБКА. Ожидались одна покупка, остальные отказы Sold out и нулевой остаток.")
    if paid != winners or any(balances.get(uid) != PRICE for uid in users if uid not in winners):
        raise SystemExit("ОШИБКА. Деньги должны списаться только у победителя.")
    print("Проверка пройдена. Билет продан один раз, остаток равен нулю, списание одно.")


if __name__ == "__main__":
    try:
        main()
    except (URLError, TimeoutError) as error:
        raise SystemExit(f"Ошибка соединения. Проверьте запуск трёх сервисов. {error}") from error
