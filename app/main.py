from datetime import date, timedelta
from decimal import Decimal

from fastapi import Depends, FastAPI
from sqlalchemy import select, text
from sqlalchemy.orm import Session, joinedload

from app import models  # noqa: F401
from app.aging import aging_bucket, days_overdue
from app.db import Base, SessionLocal, engine
from app.models import Invoice

Base.metadata.create_all(bind=engine)

app = FastAPI(title="ERPNext Collections Agent")

BUCKETS = ["1-30", "31-60", "61-90", "90+"]


def get_db():
    with SessionLocal() as session:
        yield session


@app.get("/")
def root():
    return {"message": "Hello from the collections agent"}


@app.get("/health/db")
def health_db():
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar()
    return {"database": "ok", "select_1": result}


@app.get("/invoices/overdue")
def overdue_invoices(min_days: int = 1, db: Session = Depends(get_db)):
    today = date.today()
    cutoff = today - timedelta(days=min_days)

    stmt = (
        select(Invoice)
        .options(joinedload(Invoice.customer))
        .where(Invoice.outstanding_amount > 0, Invoice.due_date <= cutoff)
        .order_by(Invoice.due_date)
    )
    invoices = db.scalars(stmt).all()

    results = []
    for inv in invoices:
        days = days_overdue(inv.due_date, today)
        results.append(
            {
                "invoice": inv.erp_name,
                "customer": inv.customer.name,
                "email": inv.customer.email,
                "due_date": inv.due_date.isoformat(),
                "outstanding_amount": float(inv.outstanding_amount),
                "days_overdue": days,
                "bucket": aging_bucket(days),
            }
        )
    return {"as_of": today.isoformat(), "count": len(results), "invoices": results}


@app.get("/invoices/aging-summary")
def aging_summary(db: Session = Depends(get_db)):
    today = date.today()
    stmt = select(Invoice).where(
        Invoice.outstanding_amount > 0, Invoice.due_date < today
    )
    invoices = db.scalars(stmt).all()

    summary = {b: {"count": 0, "total": Decimal("0")} for b in BUCKETS}
    for inv in invoices:
        bucket = aging_bucket(days_overdue(inv.due_date, today))
        summary[bucket]["count"] += 1
        summary[bucket]["total"] += inv.outstanding_amount

    grand_total = sum((b["total"] for b in summary.values()), Decimal("0"))
    return {
        "as_of": today.isoformat(),
        "buckets": {
            name: {"count": data["count"], "total": float(data["total"])}
            for name, data in summary.items()
        },
        "grand_total": float(grand_total),
    }