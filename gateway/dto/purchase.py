from typing import Annotated, Literal

from pydantic import BaseModel, Field

PositiveId = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class PurchaseRequest(BaseModel):
    user_id: PositiveId
    ticket_id: PositiveId


class PurchaseResult(BaseModel):
    message: str = "Ticket purchased!"


class CompensationRequest(BaseModel):
    purchase_id: str


class BuyRequest(BaseModel):
    purchase_id: str
    ticket_id: int


class DebitRequest(BaseModel):
    purchase_id: str
    user_id: int
    amount: int


class ServiceResponse(BaseModel):
    status: Literal["success", "error"]
    message: str | None = None


class PurchaseStatus(BaseModel):
    log_prefix: str
    status: str
