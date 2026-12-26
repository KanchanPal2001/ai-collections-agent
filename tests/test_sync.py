import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

import sync
from app.db import Base
from app.models import Customer, Invoice


def record(customer_name, amount):
    # same ids in both sources, on purpose
    return {
        "name": "ACC-SINV-2026-00001",
        "customer": "CUST-0001",
        "customer_name": customer_name,
        "posting_date": "2026-11-01",
        "due_date": "2026-12-01",
        "grand_total": amount,
        "outstanding_amount": amount,
        "currency": "INR",
        "status": "Overdue",
    }


@pytest.fixture
def Session(monkeypatch):
    # throwaway in-memory database, your real one is never touched
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(sync, "SessionLocal", factory)
    yield factory
    engine.dispose()


def count(Session, model):
    with Session() as s:
        return s.scalar(select(func.count()).select_from(model))


def test_running_twice_adds_no_rows(Session):
    records = [record("Fixture Co", 100)]
    assert sync.sync_invoices(records, "fixtures") == (1, 0)
    assert sync.sync_invoices(records, "fixtures") == (0, 1)
    assert count(Session, Invoice) == 1
    assert count(Session, Customer) == 1


def test_switching_source_leaves_only_that_source(Session):
    sync.sync_invoices([record("Fixture Co", 100)], "fixtures")

    for source, name, amount in [("erpnext", "ERP Co", 999), ("fixtures", "Fixture Co", 100)]:
        sync.sync_invoices([record(name, amount)], source)

        with Session() as s:
            inv = s.scalars(select(Invoice)).one()
            customer = s.scalars(select(Customer)).one()
            assert (inv.source, customer.source) == (source, source)
            assert customer.name == name
            assert inv.grand_total == amount
