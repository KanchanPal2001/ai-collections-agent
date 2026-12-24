
import httpx
import os
import random
import json

from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()

# Configuration
base_url = os.getenv("FRAPPE_BASE_URL")
api_key = os.getenv("FRAPPE_API_KEY")
api_secret = os.getenv("FRAPPE_API_SECRET")

if not all([base_url, api_key, api_secret]):
    raise ValueError("Missing Frappe configuration")

headers = {
    "Authorization": f"token {api_key}:{api_secret}"
}

TARGET_TOTAL = 20

# STEP 1: Fetch customers

response = httpx.get(
    f"{base_url}/api/resource/Customer",
    headers=headers,
    params={
        "fields": json.dumps(["name", "customer_name"]),
        "limit_page_length": 1000
    },
    timeout=30
)

response.raise_for_status()

customers = response.json()["data"]

if not customers:
    raise ValueError("No customers found in ERPNext")

print(f"Found {len(customers)} customers")

# STEP 2: Fetch existing invoices

response = httpx.get(
    f"{base_url}/api/resource/Sales Invoice",
    headers=headers,
    params={
        "fields": json.dumps(["name"]),
        "limit_page_length": 1000
    },
    timeout=30
)

response.raise_for_status()

existing_invoices = response.json()["data"]
existing_names = {invoice["name"] for invoice in existing_invoices}

print(f"Existing invoices: {len(existing_names)}")

# STEP 3: Calculate remaining invoices

remaining = max(0, TARGET_TOTAL - len(existing_names))

print(f"Remaining invoices to create: {remaining}")

if remaining == 0:
    print("Target already reached. Nothing to create.")
    raise SystemExit

# STEP 4: Generate invoices

today = date.today()
posting_date = today - timedelta(days=30)

created_count = 0

for i in range(remaining):

    customer = random.choice(customers)

    random_days = random.randint(-10, 10)
    due_date = today + timedelta(days=random_days)

    if due_date < posting_date:
        print("Invalid dates. Skipping invoice.")
        continue

    payload = {
        "customer": customer["name"],
        "posting_date": posting_date.isoformat(),
        "due_date": due_date.isoformat(),
        "items": [
            {
                "item_code": "AcousticGuitar",
                "qty": random.randint(1, 3),
                "rate": 1000
            }
        ]
    }

    print(f"\nCreating invoice {i + 1}/{remaining}")
    print("Posting Date:", posting_date)
    print("Due Date:", due_date)


    response = httpx.post(
        f"{base_url}/api/resource/Sales Invoice",
        headers=headers,
        json=payload,
        timeout=30
    )

    print("CREATE STATUS:", response.status_code)

    if response.status_code not in (200, 201):
        print("CREATE FAILED:", response.text)
        print("Skipping this invoice and trying the next one...")
        continue
        

    invoice = response.json()["data"]
    invoice_name = invoice["name"]


    if invoice_name in existing_names:
        print("Duplicate found:", invoice_name)
        continue



    submit_response = httpx.post(
        f"{base_url}/api/method/frappe.client.submit",
        headers=headers,
        json={"doc": invoice},
        timeout=30
    )

    if submit_response.status_code not in (200, 201):
        print("SUBMISSION FAILED:", invoice_name)
        print(submit_response.text)
        break


    existing_names.add(invoice_name)
    created_count += 1

    print(
        f"Created: {invoice_name} | "
        f"Customer: {customer['customer_name']} | "
        f"Due: {due_date} | "
        f"Invoice: Submitted"
    )


print("\nFinished!")
print(f"New invoices created: {created_count}")
print(f"Total invoices now: {len(existing_names)}")