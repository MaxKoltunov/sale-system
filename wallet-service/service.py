import database


class WalletError(Exception):
    pass


def get_balance(user_id: int) -> int:
    balance = database.get_balance(user_id)
    if balance is None:
        raise WalletError("User not found")
    return balance


def debit(user_id: int, amount: int) -> None:
    if not database.change_balance(user_id, -amount):
        get_balance(user_id)  # Отличаем отсутствующий кошелёк от нехватки денег.
        raise WalletError("Insufficient funds")


def credit(user_id: int, amount: int) -> None:
    if not database.change_balance(user_id, amount):
        get_balance(user_id)
        raise WalletError("Balance limit exceeded")
