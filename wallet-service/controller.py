from fastapi import APIRouter, Path

import service
from dto.wallet import Balance, CreateUserRequest, OperationResult, WalletOperation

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
def debit(operation: WalletOperation) -> OperationResult:
    service.debit(operation.user_id, operation.amount)
    return OperationResult()


@router.post("/credit")
def credit(operation: WalletOperation) -> OperationResult:
    service.credit(operation.user_id, operation.amount)
    return OperationResult()
