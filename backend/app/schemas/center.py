from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


def blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    value = str(value).strip()
    return value or None


class CenterCreate(BaseModel):
    Center: str
    Remarks3: str | None = None
    DeliveredAt: str | None = None
    DeliveredFrom: str | None = None
    Transport: str | None = None
    CoordinatorName: str | None = None
    CoordinatorMobNo: str | None = None
    CoordinatorEmail: str | None = None

    @field_validator("*", mode="before")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return blank_to_none(value)


class CenterUpdate(BaseModel):
    Remarks3: str | None = None
    DeliveredAt: str | None = None
    DeliveredFrom: str | None = None
    Transport: str | None = None
    CoordinatorName: str | None = None
    CoordinatorMobNo: str | None = None
    CoordinatorEmail: str | None = None

    @field_validator("*", mode="before")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return blank_to_none(value)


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
