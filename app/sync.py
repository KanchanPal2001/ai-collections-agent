import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from app import models  # noqa: F401
from app.db import Base, SessionLocal, engine
from app.models import Customer, Invoice


def sync_invoices(records):
    created = 0
    updated = 0

    with SessionLocal() as session:
        for rec in records:
            customer = session.scalar(
                select(Customer).where(Customer.erp_name == rec["customer"])
            )
            if customer is None:
                customer = Customer(
                    erp_name=rec["customer"],
                    name=rec["customer_name"],
                    email=rec.get("contact_email"),
                )
                session.add(customer)
                session.flush()

            values = {
                "customer_id": customer.id,
                "posting_date": date.fromisoformat(rec["posting_date"]),
                "due_date": date.fromisoformat(rec["due_date"]),
                "grand_total": Decimal(str(rec["grand_total"])),
                "outstanding_amount": Decimal(str(rec["outstanding_amount"])),
                "currency": rec["currency"],
                "status": rec["status"],
            }

            invoice = session.scalar(
                select(Invoice).where(Invoice.erp_name == rec["name"])
            )
            if invoice is None:
                session.add(Invoice(erp_name=rec["name"], **values))
                created += 1
            else:
                for key, value in values.items():
                    setattr(invoice, key, value)
                updated += 1

        session.commit()

    return created, updated


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/sample_invoices.json")
    records = json.loads(path.read_text(encoding="utf-8"))
    Base.metadata.create_all(bind=engine)
    created, updated = sync_invoices(records)
    print(f"Created {created}, updated {updated}")


if __name__ == "__main__":
    main()