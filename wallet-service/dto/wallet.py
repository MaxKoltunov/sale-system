from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

# SQLite хранит целые числа со знаком в 64 битах.
PositiveInt = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class CreateUserRequest(BaseModel, extra="forbid"):
    balance: int = Field(default=0, strict=True, ge=0, le=2**63 - 1)


class WalletOperation(BaseModel):
    user_id: PositiveInt
    amount: PositiveInt


class DebitRequest(WalletOperation, extra="forbid"):
    # Прямые вызовы /debit без ID остаются самостоятельными операциями.
    purchase_id: UUID = Field(default_factory=uuid4)


class RefundRequest(BaseModel, extra="forbid"):
    purchase_id: UUID


class Balance(BaseModel):
    user_id: int
    balance: int


class OperationResult(BaseModel):
    status: Literal["success"] = "success"
