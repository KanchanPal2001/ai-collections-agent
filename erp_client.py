
import httpx
import os
import json

from dotenv import load_dotenv

load_dotenv()


def fetch_sales_invoices():

    base_url = os.getenv("FRAPPE_BASE_URL")
    api_key = os.getenv("FRAPPE_API_KEY")
    api_secret = os.getenv("FRAPPE_API_SECRET")

    if not base_url:
        raise ValueError("FRAPPE_BASE_URL missing from .env")

    if not api_key or not api_secret:
        raise ValueError("Frappe API credentials missing from .env")

    headers = {
        "Authorization": f"token {api_key}:{api_secret}"
    }

    fields = [
        "name",
        "customer",
        "customer_name",
        "due_date",
        "grand_total",
        "outstanding_amount",
        "status"
    ]

    response = httpx.get(
        f"{base_url}/api/resource/Sales Invoice",
        headers=headers,
        params={
            "fields": json.dumps(fields),
            "limit_page_length": 1000
        },
        timeout=30
    )

    response.raise_for_status()

    invoices = response.json()["data"]

    return invoices


if __name__ == "__main__":

    invoices = fetch_sales_invoices()

    print(f"Total invoices fetched: {len(invoices)}")

    for invoice in invoices:
        print(invoice)


overdue_invoice = httpx.get(
    f"{base_url}/api/resource/Sales Invoice",
    headers=headers,
    params={
        "fields": json.dumps(invoice_fields),
        "limit_page_length": 1000,
        "filters": json.dumps([
            ["due_date", "<", today.isoformat()],
            ["outstanding_amount", ">", 0]
        ])
    },
    timeout=30
)

overdue_invoice.raise_for_status()

overdue_invoices = overdue_invoice.json()["data"]

print(f"Total overdue invoices: {len(overdue_invoices)}")

for invoice in overdue_invoices:
    print(invoice["name"], invoice["due_date"], invoice["outstanding_amount"])