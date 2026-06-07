from typing import Any

from pydantic import BaseModel, ConfigDict


class CenterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    Center: str
    Remarks3: str | None = None
    DeliveredAt: str | None = None
    DeliveredFrom: str | None = None
    Transport: str | None = None
    CoordinatorName: str | None = None
    CoordinatorMobNo: str | None = None
    CoordinatorEmail: str | None = None


class CenterListResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
    skip: int
    limit: int | None
