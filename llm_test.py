import json
import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from google import genai

load_dotenv()

MODEL = "gemini-3.5-flash-lite"


def draft_text(invoice):
    """Takes one invoice (dict) and returns a reminder email draft."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY missing from .env")

    days_late = (date.today() - date.fromisoformat(invoice["due_date"])).days

    prompt = f"""Write a short, polite payment reminder email.
Use only the details below. Do not make up anything.
Sign off as "Accounts Team".

Customer: {invoice["customer_name"]}
Invoice number: {invoice["name"]}
Pending amount: {invoice["currency"]} {invoice["outstanding_amount"]}
Due date: {invoice["due_date"]}
Days overdue: {days_late}
"""

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(model=MODEL, contents=prompt)

    usage = response.usage_metadata
    print("Input tokens :", usage.prompt_token_count)
    print("Output tokens:", usage.candidates_token_count)
    print("Total tokens :", usage.total_token_count)

    return response.text


def main():
    # fixtures on purpose: fake data only on the free tier
    path = Path("data/sample_invoices.json")
    invoices = json.loads(path.read_text(encoding="utf-8"))

    today = date.today().isoformat()
    invoice = next(
        inv for inv in invoices
        if inv["due_date"] < today and inv["outstanding_amount"] > 0
    )

    reply = draft_text(invoice)
    print("\n----- DRAFT -----\n")
    print(reply)


if __name__ == "__main__":
    main()
