import json
import os
from datetime import date
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field, ValidationError, ValidationInfo, field_validator

load_dotenv()

MODEL = "gemini-3.5-flash-lite"


# 1. The shape we want back from the AI
class ReminderDraft(BaseModel):
    subject: str = Field(min_length=5, max_length=120)
    body: str = Field(min_length=20)
    tone: Literal["polite", "firm"]
    language: Literal["English"]
    invoice_ids: list[str] = Field(min_length=1)

    # our own checks, so the AI cannot send wrong invoice details
    @field_validator("invoice_ids")
    @classmethod
    def ids_must_match(cls, value, info: ValidationInfo):
        expected = info.context["invoice"]["name"]
        if value != [expected]:
            raise ValueError(f"invoice_ids must be exactly ['{expected}']")
        return value

    @field_validator("body")
    @classmethod
    def body_must_have_amount(cls, value, info: ValidationInfo):
        amount = f"{info.context['invoice']['outstanding_amount']:g}"
        if amount not in value.replace(",", ""):
            raise ValueError(f"body must mention the pending amount {amount}")
        return value


def days_late(invoice):
    return (date.today() - date.fromisoformat(invoice["due_date"])).days


# 2. The instructions for the AI
def build_prompt(invoice):
    late = days_late(invoice)
    tone = "polite" if late <= 30 else "firm"

    return f"""Write a short payment reminder email in English with a {tone} tone.
Use only the details below. Do not make up anything.
Sign off as "Accounts Team".
Set tone to "{tone}", language to "English" and invoice_ids to ["{invoice["name"]}"].

Customer: {invoice["customer_name"]}
Invoice number: {invoice["name"]}
Pending amount: {invoice["currency"]} {invoice["outstanding_amount"]}
Due date: {invoice["due_date"]}
Days overdue: {late}
"""


# 3. Ask, check, and retry once if the check fails
def draft_text(invoice):
    """Takes one invoice (dict) and returns a checked ReminderDraft."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY missing from .env")

    client = genai.Client(api_key=api_key)
    prompt = build_prompt(invoice)

    for attempt in (1, 2):
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_json_schema": ReminderDraft.model_json_schema(),
            },
        )
        print("Tokens used:", response.usage_metadata.total_token_count)

        try:
            return ReminderDraft.model_validate_json(
                response.text or "", context={"invoice": invoice}
            )
        except ValidationError as error:
            print(f"Attempt {attempt} failed validation")
            if attempt == 2:
                raise
            prompt = f"""{build_prompt(invoice)}
Your previous answer was rejected with this error:
{error}
Return a corrected answer."""


# 4. Try it on 5 overdue invoices
def main():
    # fixtures on purpose: fake data only on the free tier
    path = Path("data/sample_invoices.json")
    invoices = json.loads(path.read_text(encoding="utf-8"))

    overdue = [
        inv for inv in invoices
        if days_late(inv) > 0 and inv["outstanding_amount"] > 0
    ][:5]

    passed = 0
    for invoice in overdue:
        print(f"\n===== {invoice['name']} =====")
        try:
            draft = draft_text(invoice)
        except ValidationError as error:
            print("FAILED:", error)
            continue
        print(draft.model_dump_json(indent=2))
        passed += 1

    print(f"\n{passed} of {len(overdue)} drafts passed")


if __name__ == "__main__":
    main()