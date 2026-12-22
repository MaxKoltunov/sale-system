from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, StringConstraints

PositiveInt = Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class CreateTicketRequest(BaseModel, extra="forbid"):
    event_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    quantity: int = Field(strict=True, ge=0, le=2**63 - 1)


class RestockRequest(BaseModel, extra="forbid"):
    ticket_id: PositiveInt
    quantity: PositiveInt


class BuyRequest(BaseModel):
    ticket_id: PositiveInt
    purchase_id: UUID = Field(default_factory=uuid4)


class CancelRequest(BaseModel, extra="forbid"):
    purchase_id: UUID


class Ticket(BaseModel):
    id: int
    event_name: str
    quantity: int


class BuyResult(BaseModel):
    status: Literal["success"] = "success"
