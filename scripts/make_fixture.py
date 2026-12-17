import json
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)  # har baar same data banta hai

CUSTOMERS = [
    ("CUST-0001", "Acme Traders", "accounts@acme.test"),
    ("CUST-0002", "Sharma Enterprises", "pay@sharma.test"),
    ("CUST-0003", "Bright Retail", "finance@bright.test"),
    ("CUST-0004", "Kapoor Textiles", "billing@kapoor.test"),
    ("CUST-0005", "Nova Logistics", "ap@nova.test"),
    ("CUST-0006", "Green Leaf Foods", "dues@greenleaf.test"),
]

# negative = abhi due nahi hui, positive = itne din overdue
DAYS_OVERDUE = [-10, -3, 5, 12, 18, 25, 33, 40, 48, 55, 65, 75, 90, 105, 120, 8, 28, 45, 70, 15]
PAID_INDEXES = {4, 11}  # in invoices ka payment aa chuka hai


def build_invoices():
    today = date.today()
    invoices = []
    for i, days in enumerate(DAYS_OVERDUE, start=1):
        cust_id, cust_name, email = random.choice(CUSTOMERS)
        due = today - timedelta(days=days)
        posting = due - timedelta(days=30)
        total = random.randrange(10000, 200000, 500)

        if i in PAID_INDEXES:
            outstanding = 0
            status = "Paid"
        else:
            outstanding = total // 2 if i % 5 == 0 else total
            status = "Overdue" if due < today else "Unpaid"

        invoices.append(
            {
                "name": f"ACC-SINV-2026-{i:05d}",
                "customer": cust_id,
                "customer_name": cust_name,
                "contact_email": email,
                "posting_date": posting.isoformat(),
                "due_date": due.isoformat(),
                "grand_total": total,
                "outstanding_amount": outstanding,
                "currency": "INR",
                "status": status,
            }
        )
    return invoices


def main():
    Path("data").mkdir(exist_ok=True)
    invoices = build_invoices()
    Path("data/sample_invoices.json").write_text(
        json.dumps(invoices, indent=2), encoding="utf-8"
    )
    print(f"Wrote {len(invoices)} invoices to data/sample_invoices.json")


if __name__ == "__main__":
    main()