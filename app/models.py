
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Customer(Base):
    __tablename__ = "customers"

    __table_args__ = (
        UniqueConstraint("source", "erp_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    erp_name: Mapped[str] = mapped_column(String(140))
    source: Mapped[str] = mapped_column(String(20))

    name: Mapped[str] = mapped_column(String(140))
    email: Mapped[str | None] = mapped_column(String(255))

    invoices: Mapped[list["Invoice"]] = relationship(
        back_populates="customer"
    )


class Invoice(Base):
    __tablename__ = "invoices"

    __table_args__ = (
        UniqueConstraint("source", "erp_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    erp_name: Mapped[str] = mapped_column(String(140))
    source: Mapped[str] = mapped_column(String(20))

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id")
    )

    posting_date: Mapped[date]
    due_date: Mapped[date]

    grand_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    outstanding_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    currency: Mapped[str] = mapped_column(String(3), default="INR")
    status: Mapped[str] = mapped_column(String(20))

    customer: Mapped["Customer"] = relationship(
        back_populates="invoices"
    )
