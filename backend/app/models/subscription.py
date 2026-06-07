from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, UnicodeText
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Subscription(Base):
    __tablename__ = "Subscription_New"
    __table_args__ = {"schema": "dbo"}

    Subscription_No: Mapped[str] = mapped_column(String(50), primary_key=True)
    Receipt_No: Mapped[str | None] = mapped_column(UnicodeText)
    Subscription_Type: Mapped[str | None] = mapped_column(UnicodeText)
    Renewal_No: Mapped[str | None] = mapped_column(UnicodeText)
    Language: Mapped[str | None] = mapped_column(UnicodeText)
    Title: Mapped[str | None] = mapped_column(UnicodeText)
    FName: Mapped[str | None] = mapped_column(UnicodeText)
    MName: Mapped[str | None] = mapped_column(UnicodeText)
    LName: Mapped[str | None] = mapped_column(UnicodeText)
    Address: Mapped[str | None] = mapped_column(UnicodeText)
    Center: Mapped[str | None] = mapped_column(String(100))
    City: Mapped[str | None] = mapped_column(UnicodeText)
    State: Mapped[str | None] = mapped_column(UnicodeText)
    Country: Mapped[str | None] = mapped_column(UnicodeText)
    Pin: Mapped[str | None] = mapped_column(String(50))
    Contact_Person: Mapped[str | None] = mapped_column(UnicodeText)
    PhoneNo: Mapped[str | None] = mapped_column(UnicodeText)
    MobileNo: Mapped[str | None] = mapped_column(UnicodeText)
    Booked_at_center: Mapped[str | None] = mapped_column(UnicodeText)
    Subscription_No_of_year: Mapped[str | None] = mapped_column(UnicodeText)
    Sub_StartDate: Mapped[datetime | None] = mapped_column(DateTime)
    Sub_ExpDate: Mapped[datetime | None] = mapped_column(DateTime)
    Sub_NoOfCopies: Mapped[str | None] = mapped_column(String(50))
    Copy_Issued: Mapped[str | None] = mapped_column(UnicodeText)
    Comments: Mapped[str | None] = mapped_column(UnicodeText)
    Remarks: Mapped[str | None] = mapped_column(UnicodeText)
    ACC: Mapped[str | None] = mapped_column(UnicodeText)
    Remarks2: Mapped[str | None] = mapped_column(UnicodeText)
    Remarks3: Mapped[str | None] = mapped_column(UnicodeText)
    DeliveredAt: Mapped[str | None] = mapped_column(UnicodeText)
    DeliveredFrom: Mapped[str | None] = mapped_column(UnicodeText)
    Transport: Mapped[str | None] = mapped_column(UnicodeText)
    AbbL: Mapped[str | None] = mapped_column(String(50))
    AbblLastCopy: Mapped[str | None] = mapped_column(String(50))
    SubStopStatus: Mapped[str | None] = mapped_column(String(50))
    SubStopComment: Mapped[str | None] = mapped_column(String)
    ReceiptDate: Mapped[datetime | None] = mapped_column(DateTime)
    LoginUser: Mapped[str | None] = mapped_column(String(50))
    LastUpdatedDate: Mapped[datetime | None] = mapped_column(DateTime)
    SadhakEmailid: Mapped[str | None] = mapped_column(UnicodeText)
    MCCordName: Mapped[str | None] = mapped_column(UnicodeText)
    MCCordPhno: Mapped[str | None] = mapped_column(UnicodeText)
    MCCordEmailid: Mapped[str | None] = mapped_column(UnicodeText)
    DataVerificationLogin: Mapped[str | None] = mapped_column(UnicodeText)
    DataVerificationDate: Mapped[datetime | None] = mapped_column(DateTime)

    center_master: Mapped["Center | None"] = relationship(
        "Center",
        back_populates="subscriptions",
        primaryjoin="foreign(Subscription.Center) == Center.Center",
        viewonly=True,
    )
