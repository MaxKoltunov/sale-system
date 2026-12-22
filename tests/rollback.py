"""Проверка отката. Режим --crash принудительно перезапускает только Gateway."""

import argparse
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import RemoteDisconnected
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
GATEWAY = "http://127.0.0.1:8000"
WALLET = "http://127.0.0.1:8001"
TICKETS = "http://127.0.0.1:8002"


def request(url, body=None, pause=None, *, timeout=30):
    headers = {"Content-Type": "application/json"}
    if pause:
        headers["X-Demo-Pause"] = pause
    data = json.dumps(body).encode() if body is not None else None
    req = Request(url, data=data, headers=headers)
    with build_opener(ProxyHandler({})).open(req, timeout=timeout) as response:
        return json.load(response)


def wait_status(order, expected, *, timeout=15):
    # Каждый запуск создаёт новую пару пользователь/мероприятие.
    # SQLite читает сам Gateway внутри контейнера, в том числе после перезапуска.
    url = f"{GATEWAY}/purchase/status?user_id={order['user_id']}&ticket_id={order['ticket_id']}"
    deadline = time.monotonic() + timeout
    last = "покупка ещё не создана"
    while time.monotonic() < deadline:
        try:
            row = request(url, timeout=2)
            if row:
                last = row["status"]
                if last == expected:
                    print(f"log_prefix={row['log_prefix']}  status={last}", flush=True)
                    return
        except HTTPError as exc:
            if exc.code == 404:
                raise SystemExit("Обновите Gateway: docker compose up --build -d --wait gateway") from exc
            if exc.code not in (502, 503, 504):
                raise
            last = f"HTTP {exc.code}"
        except (URLError, ConnectionError, TimeoutError):
            last = "Gateway запускается"
        time.sleep(0.25)
    raise SystemExit(f"Ожидался статус {expected}. Последнее состояние — {last}")


def check_state(stage, order, balance, quantity):
    wallet = request(f"{WALLET}/balance/{order['user_id']}")
    tickets = request(TICKETS + "/tickets")
    remaining = next((t["quantity"] for t in tickets if t["id"] == order["ticket_id"]), None)
    print(f"{stage} — баланс {wallet['balance']} руб., билетов {remaining}", flush=True)
    if (wallet["balance"], remaining) != (balance, quantity):
        raise SystemExit(f"Ожидались баланс {balance} и остаток {quantity}")


def compose(action):
    subprocess.run(["docker", "compose", action, "gateway"], cwd=ROOT, check=True, timeout=45)


def crash_gateway(order, pause):
    expected = "TICKET_RESERVED" if pause == "after-buy" else "PAID"
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(request, GATEWAY + "/purchase", order, pause)
        wait_status(order, expected)
        check_state("Перед сбоем", order, 1500 if pause == "after-buy" else 1000, 1)
        if future.done():
            raise SystemExit("Пауза закончилась до остановки Gateway")
        print("Принудительная остановка Gateway", flush=True)
        compose("kill")
        try:
            future.result(timeout=5)
        except (RemoteDisconnected, ConnectionError, URLError, TimeoutError):
            print("Соединение с Gateway прервано")
        else:
            raise SystemExit("Запрос завершился до сбоя")
        finally:
            compose("start")


def main(crash):
    # Проверяем версию до создания данных и отправки запроса с паузой.
    try:
        paths = request(GATEWAY + "/openapi.json", timeout=5)["paths"]
    except (URLError, ConnectionError, TimeoutError) as exc:
        raise SystemExit("Gateway недоступен. Запустите docker compose up --build -d --wait") from exc
    if "/purchase/status" not in paths:
        raise SystemExit("Обновите Gateway: docker compose up --build -d --wait gateway")
    balance = 1500 if crash else 100
    user = request(WALLET + "/users", {"balance": balance})
    event = request(TICKETS + "/tickets", {"event_name": "Проверка отката", "quantity": 2})
    order = {"user_id": user["user_id"], "ticket_id": event["id"]}
    print(f"user_id={user['user_id']}  ticket_id={event['id']}")
    check_state("До покупки", order, balance, 2)

    if crash:
        crash_gateway(order, crash)
    else:
        try:
            request(GATEWAY + "/purchase", order)
        except HTTPError as exc:
            body = json.load(exc)
            print(f"HTTP {exc.code} — {body}")
            if exc.code != 400 or body.get("message") != "Insufficient funds":
                raise
        else:
            raise SystemExit("Покупка прошла при недостаточном балансе")

    wait_status(order, "ROLLED_BACK", timeout=60)
    check_state("После отката", order, balance, 2)
    print("Проверка пройдена. Баланс и количество билетов восстановлены.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crash", choices=["after-buy", "after-debit"],
                        help="Убить и запустить контейнер Gateway после бронирования или оплаты")
    main(parser.parse_args().crash)
