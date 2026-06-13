from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


def blank_to_none(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


class SubscriptionCreate(BaseModel):
    Subscription_No: str
    Receipt_No: str
    Subscription_Type: str
    Renewal_No: str | None = None
    Language: str
    Title: str
    FName: str
    MName: str | None = None
    LName: str
    Address: str | None = None
    Center: str
    City: str
    State: str
    Country: str
    Pin: str
    Contact_Person: str | None = None
    PhoneNo: str | None = None
    MobileNo: str | None = None
    Booked_at_center: str
    Subscription_No_of_year: str
    Sub_StartDate: datetime | None = None
    Sub_ExpDate: datetime | None = None
    Sub_NoOfCopies: str | None = None
    Copy_Issued: str | None = None
    Comments: str | None = None
    Remarks: str | None = None
    ACC: str
    Remarks2: str | None = None
    Remarks3: str | None = None
    DeliveredAt: str | None = None
    DeliveredFrom: str | None = None
    Transport: str | None = None
    AbbL: str | None = None
    AbblLastCopy: str | None = None
    SubStopStatus: str | None = None
    SubStopComment: str | None = None
    ReceiptDate: datetime | None = None
    LoginUser: str | None = None
    LastUpdatedDate: datetime | None = None
    SadhakEmailid: str | None = None
    MCCordName: str | None = None
    MCCordPhno: str | None = None
    MCCordEmailid: str | None = None
    DataVerificationLogin: str | None = None
    DataVerificationDate: datetime | None = None

    @field_validator("*", mode="before")
    @classmethod
    def clean_value(cls, value: object) -> object:
        return blank_to_none(value)


class SubscriptionUpdate(BaseModel):
    Receipt_No: str | None = None
    Subscription_Type: str | None = None
    Renewal_No: str | None = None
    Language: str | None = None
    Title: str | None = None
    FName: str | None = None
    MName: str | None = None
    LName: str | None = None
    Address: str | None = None
    Center: str | None = None
    City: str | None = None
    State: str | None = None
    Country: str | None = None
    Pin: str | None = None
    Contact_Person: str | None = None
    PhoneNo: str | None = None
    MobileNo: str | None = None
    Booked_at_center: str | None = None
    Subscription_No_of_year: str | None = None
    Sub_StartDate: datetime | None = None
    Sub_ExpDate: datetime | None = None
    Sub_NoOfCopies: str | None = None
    Copy_Issued: str | None = None
    Comments: str | None = None
    Remarks: str | None = None
    ACC: str | None = None
    Remarks2: str | None = None
    Remarks3: str | None = None
    DeliveredAt: str | None = None
    DeliveredFrom: str | None = None
    Transport: str | None = None
    AbbL: str | None = None
    AbblLastCopy: str | None = None
    SubStopStatus: str | None = None
    SubStopComment: str | None = None
    ReceiptDate: datetime | None = None
    LoginUser: str | None = None
    LastUpdatedDate: datetime | None = None
    SadhakEmailid: str | None = None
    MCCordName: str | None = None
    MCCordPhno: str | None = None
    MCCordEmailid: str | None = None
    DataVerificationLogin: str | None = None
    DataVerificationDate: datetime | None = None

    @field_validator("*", mode="before")
    @classmethod
    def clean_value(cls, value: object) -> object:
        return blank_to_none(value)


class SubscriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    Subscription_No: str
    Receipt_No: str | None = None
    Subscription_Type: str | None = None
    Renewal_No: str | None = None
    Language: str | None = None
    Title: str | None = None
    FName: str | None = None
    MName: str | None = None
    LName: str | None = None
    Address: str | None = None
    Center: str | None = None
    City: str | None = None
    State: str | None = None
    Country: str | None = None
    Pin: str | None = None
    Contact_Person: str | None = None
    PhoneNo: str | None = None
    MobileNo: str | None = None
    Booked_at_center: str | None = None
    Subscription_No_of_year: str | None = None
    Sub_StartDate: datetime | None = None
    Sub_ExpDate: datetime | None = None
    Sub_NoOfCopies: str | None = None
    Copy_Issued: str | None = None
    Comments: str | None = None
    Remarks: str | None = None
    ACC: str | None = None
    Remarks2: str | None = None
    Remarks3: str | None = None
    DeliveredAt: str | None = None
    DeliveredFrom: str | None = None
    Transport: str | None = None
    AbbL: str | None = None
    AbblLastCopy: str | None = None
    SubStopStatus: str | None = None
    SubStopComment: str | None = None
    ReceiptDate: datetime | None = None
    LoginUser: str | None = None
    LastUpdatedDate: datetime | None = None
    SadhakEmailid: str | None = None
    MCCordName: str | None = None
    MCCordPhno: str | None = None
    MCCordEmailid: str | None = None
    DataVerificationLogin: str | None = None
    DataVerificationDate: datetime | None = None


class SubscriptionListResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int
    skip: int
    limit: int | None
