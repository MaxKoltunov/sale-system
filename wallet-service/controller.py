from fastapi import APIRouter, Header, Path

import service
from dto.wallet import Balance, CreateUserRequest, DebitRequest, OperationResult, RefundRequest, WalletOperation

router = APIRouter()


@router.get("/users")
def users() -> list[Balance]:
    return service.list_users()


@router.post("/users", status_code=201)
def create_user(user: CreateUserRequest) -> Balance:
    return service.create_user(user.balance)


@router.get("/balance/{user_id}")
def balance(user_id: int = Path(gt=0, le=2**63 - 1)) -> Balance:
    return Balance(user_id=user_id, balance=service.get_balance(user_id))


@router.post("/debit")
def debit(
    operation: DebitRequest,
    x_demo_timeout: bool = Header(False, description="Задержать первый ответ после списания"),
) -> OperationResult:
    service.debit(operation, demo_timeout=x_demo_timeout)
    return OperationResult()


@router.post("/credit")
def credit(operation: WalletOperation) -> OperationResult:
    service.credit(operation.user_id, operation.amount)
    return OperationResult()


@router.post("/refund")
def refund(operation: RefundRequest) -> OperationResult:
    """Вернуть деньги по ID покупки. Повтор безопасен."""
    service.refund(str(operation.purchase_id))
    return OperationResult()
