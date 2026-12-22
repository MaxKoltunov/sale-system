from typing import Literal

from pydantic import BaseModel, Field


class BuyRequest(BaseModel):
    ticket_id: int = Field(strict=True, gt=0, le=2**63 - 1)


class Ticket(BaseModel):
    id: int
    event_name: str
    quantity: int


class BuyResult(BaseModel):
    status: Literal["success"] = "success"
