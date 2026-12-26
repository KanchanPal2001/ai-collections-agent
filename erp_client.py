from datetime import date
import httpx
import os
import json
from dotenv import load_dotenv

load_dotenv()

def get_frappe_config():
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

    return base_url, headers

def fetch_sales_invoices():
    base_url, headers = get_frappe_config()

    fields = [
        "name", "customer", "customer_name", "due_date",
        "grand_total", "outstanding_amount", "status"  ,"posting_date",
"currency"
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
    return response.json()["data"]

def fetch_overdue_invoices():
    base_url, headers = get_frappe_config()

    fields = [
        "name", "customer", "customer_name", "due_date",
        "grand_total", "outstanding_amount", "status" ,"posting_date",
"currency"
    ]

    response = httpx.get(
        f"{base_url}/api/resource/Sales Invoice",
        headers=headers,
        params={
            "fields": json.dumps(fields),
            "limit_page_length": 1000,
            "filters": json.dumps([
                ["due_date", "<", date.today().isoformat()],
                ["outstanding_amount", ">", 0]
            ])
        },
        timeout=30
    )

    response.raise_for_status()
    return response.json()["data"]


if __name__ == "__main__":
    invoices = fetch_sales_invoices()
    overdue = fetch_overdue_invoices()

    print("All invoices:", invoices)
    print("Overdue invoices:", overdue)