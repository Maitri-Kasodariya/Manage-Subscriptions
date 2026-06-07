from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String, UnicodeText
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.subscription import Subscription


class Center(Base):
    __tablename__ = "CenterMaster"
    __table_args__ = {"schema": "dbo"}

    Center: Mapped[str] = mapped_column(String(100), primary_key=True)
    Remarks3: Mapped[str | None] = mapped_column(UnicodeText)
    DeliveredAt: Mapped[str | None] = mapped_column(UnicodeText)
    DeliveredFrom: Mapped[str | None] = mapped_column(UnicodeText)
    Transport: Mapped[str | None] = mapped_column(UnicodeText)
    CoordinatorName: Mapped[str | None] = mapped_column(UnicodeText)
    CoordinatorMobNo: Mapped[str | None] = mapped_column(UnicodeText)
    CoordinatorEmail: Mapped[str | None] = mapped_column(UnicodeText)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        "Subscription",
        back_populates="center_master",
        primaryjoin="Center.Center == foreign(Subscription.Center)",
        viewonly=True,
    )
