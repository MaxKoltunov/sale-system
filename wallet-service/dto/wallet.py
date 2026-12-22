from typing import Annotated, Literal

from pydantic import BaseModel, Field

# SQLite хранит целые числа со знаком в 64 битах.
PositiveInt = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class CreateUserRequest(BaseModel, extra="forbid"):
    balance: int = Field(default=0, strict=True, ge=0, le=2**63 - 1)


class WalletOperation(BaseModel):
    user_id: PositiveInt
    amount: PositiveInt


class Balance(BaseModel):
    user_id: int
    balance: int


class OperationResult(BaseModel):
    status: Literal["success"] = "success"
