import json
import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import delete, select

from app.db import Base, SessionLocal, engine
from app.models import Customer, Invoice
from erp_client import fetch_sales_invoices

load_dotenv()

VALID_SOURCES = ("erpnext", "fixtures")


def get_source():
    # fixtures is the fallback when SOURCE is not set
    source = os.getenv("SOURCE", "fixtures").strip().lower()
    if source not in VALID_SOURCES:
        raise ValueError("SOURCE must be either 'erpnext' or 'fixtures'")
    return source


def load_records(source):
    if source == "erpnext":
        return fetch_sales_invoices()

    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/sample_invoices.json")
    return json.loads(path.read_text(encoding="utf-8"))


def sync_invoices(records, source):
    created = 0
    updated = 0

    with SessionLocal() as session:
        # keep only the active source. invoices go first because they point to customers
        session.execute(delete(Invoice).where(Invoice.source != source))
        session.execute(delete(Customer).where(Customer.source != source))

        for rec in records:
            customer = session.scalar(
                select(Customer).where(
                    Customer.source == source,
                    Customer.erp_name == rec["customer"],
                )
            )
            if customer is None:
                customer = Customer(source=source, erp_name=rec["customer"])
                session.add(customer)

            customer.name = rec["customer_name"]
            # ERPNext fetch has no email yet, so don't wipe an existing one
            customer.email = rec.get("contact_email") or customer.email
            session.flush()  # gives a new customer its id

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
                select(Invoice).where(
                    Invoice.source == source,
                    Invoice.erp_name == rec["name"],
                )
            )
            if invoice is None:
                session.add(Invoice(source=source, erp_name=rec["name"], **values))
                created += 1
            else:
                for key, value in values.items():
                    setattr(invoice, key, value)
                updated += 1

        session.commit()

    return created, updated


def main():
    source = get_source()
    records = load_records(source)
    print(f"SOURCE={source}, fetched {len(records)} records")

    Base.metadata.create_all(bind=engine)
    created, updated = sync_invoices(records, source)
    print(f"Created {created}, updated {updated}")


if __name__ == "__main__":
    main()
