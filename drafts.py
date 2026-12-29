import os
import sys
from datetime import date
from typing import Literal

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field, ValidationError, ValidationInfo, field_validator
from sqlalchemy import select

from app.db import SessionLocal, engine
from app.draft_model import Draft
from app.models import Invoice

load_dotenv()

MODEL = "gemini-3.5-flash-lite"

LANGUAGES = {
    "English": "English",
    "Hindi": "Hindi, written in Devanagari script",
    "Hinglish": "Hinglish (Hindi written in English letters, mixed with English words)",
}

TONES = {
    "friendly": "friendly and gentle",
    "firm": "firm but polite",
    "final_notice": "serious, clearly saying this is a final notice, with no legal threats",
}


def days_late(invoice):
    return (date.today() - date.fromisoformat(invoice["due_date"])).days


# tone policy: under 15 friendly, 15 to 45 firm, over 45 final notice
def tone_for(days):
    if days < 15:
        return "friendly"
    if days <= 45:
        return "firm"
    return "final_notice"


def plain_amount(value):
    # 3000.00 -> "3000", 1500.50 -> "1500.5"
    return f"{float(value):.2f}".rstrip("0").rstrip(".")


# 1. The shape we want back from the AI
class ReminderDraft(BaseModel):
    subject: str = Field(min_length=5, max_length=120)
    body: str = Field(min_length=20)
    tone: Literal["friendly", "firm", "final_notice"]
    language: Literal["English", "Hindi", "Hinglish"]
    invoice_ids: list[str] = Field(min_length=1)

    # our own checks, so the AI cannot send wrong details
    @field_validator("tone", "language")
    @classmethod
    def must_be_what_we_asked(cls, value, info: ValidationInfo):
        expected = info.context[info.field_name]
        if value != expected:
            raise ValueError(f"{info.field_name} must be '{expected}'")
        return value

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
        amount = plain_amount(info.context["invoice"]["outstanding_amount"])
        if amount not in value.replace(",", ""):
            raise ValueError(f"body must mention the pending amount {amount}")
        return value


# 2. The instructions for the AI
def build_prompt(invoice, language):
    late = days_late(invoice)
    tone = tone_for(late)

    return f"""Write a short payment reminder email.
Write the subject and body in {LANGUAGES[language]}.
The tone must be {TONES[tone]}.
Use only the details below. Do not make up anything.
Write numbers with digits 0-9. Keep the invoice number unchanged.
Sign off as "Accounts Team".
Set tone to "{tone}", language to "{language}" and invoice_ids to ["{invoice["name"]}"].

Customer: {invoice["customer_name"]}
Invoice number: {invoice["name"]}
Pending amount: {invoice["currency"]} {plain_amount(invoice["outstanding_amount"])}
Due date: {invoice["due_date"]}
Days overdue: {late}
"""


# 3. Ask, check, and retry once if the check fails
def draft_text(invoice, language="English"):
    """Takes one invoice (dict) and returns a checked ReminderDraft."""
    if language not in LANGUAGES:
        raise ValueError(f"language must be one of {list(LANGUAGES)}")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY missing from .env")

    client = genai.Client(api_key=api_key)
    first_prompt = build_prompt(invoice, language)
    prompt = first_prompt
    context = {
        "invoice": invoice,
        "tone": tone_for(days_late(invoice)),
        "language": language,
    }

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
            return ReminderDraft.model_validate_json(response.text or "", context=context)
        except ValidationError as error:
            print(f"Attempt {attempt} failed validation")
            if attempt == 2:
                raise
            prompt = f"""{first_prompt}
Your previous answer was rejected with this error:
{error}
Return a corrected answer."""


# 4. Read the invoice from the database, draft it, save it as pending
def generate_draft(invoice_id, language="English"):
    """Saves a pending draft for one invoice and returns the draft's id."""
    with SessionLocal() as session:
        row = session.get(Invoice, invoice_id)
        if row is None:
            raise ValueError(f"No invoice with id {invoice_id}")

        invoice = {
            "name": row.erp_name,
            "customer_name": row.customer.name,
            "due_date": row.due_date.isoformat(),
            "outstanding_amount": float(row.outstanding_amount),
            "currency": row.currency,
        }
        if days_late(invoice) <= 0 or invoice["outstanding_amount"] <= 0:
            raise ValueError(f"{row.erp_name} is not overdue, no reminder needed")

        result = draft_text(invoice, language)
        draft = Draft(
            invoice_id=row.id,
            subject=result.subject,
            body=result.body,
            tone=result.tone,
            language=result.language,
        )
        session.add(draft)
        session.commit()
        return draft.id



def main():
    language = sys.argv[1] if len(sys.argv) > 1 else "English"
    Draft.__table__.create(engine, checkfirst=True)

    with SessionLocal() as session:
        invoice_id = session.scalar(
            select(Invoice.id)
            .where(Invoice.due_date < date.today(), Invoice.outstanding_amount > 0)
            .order_by(Invoice.due_date)
            .limit(1)
        )
    if invoice_id is None:
        print("No overdue invoices")
        return

    draft_id = generate_draft(invoice_id, language)

    with SessionLocal() as session:
        draft = session.get(Draft, draft_id)
        print(f"\nSaved draft {draft.id} ({draft.status}, {draft.tone}, {draft.language})")
        print("Subject:", draft.subject)
        print(draft.body)


if __name__ == "__main__":
    main()