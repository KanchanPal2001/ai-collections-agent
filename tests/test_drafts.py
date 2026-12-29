import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

import drafts

INVOICE = {
    "name": "ACC-SINV-2026-00001",
    "customer_name": "Test Customer",
    # always 28 days late, so the tone is always "firm"
    "due_date": (date.today() - timedelta(days=28)).isoformat(),
    "outstanding_amount": 38500,
    "currency": "INR",
}

GOOD = {
    "subject": "Payment reminder",
    "body": "Please pay INR 38500 at the earliest.",
    "tone": "firm",
    "language": "English",
    "invoice_ids": ["ACC-SINV-2026-00001"],
}

CONTEXT = {"invoice": INVOICE, "tone": "firm", "language": "English"}


def check(data):
    return drafts.ReminderDraft.model_validate_json(json.dumps(data), context=CONTEXT)


@pytest.mark.parametrize(
    "days, tone",
    [(1, "friendly"), (14, "friendly"), (15, "firm"), (45, "firm"), (46, "final_notice")],
)
def test_tone_policy(days, tone):
    assert drafts.tone_for(days) == tone


def test_good_draft_passes():
    assert check(GOOD).tone == "firm"


@pytest.mark.parametrize(
    "field, bad_value",
    [
        ("subject", "Hi"),
        ("body", "Please pay INR 3499999 today."),
        ("tone", "friendly"),
        ("language", "Hindi"),
        ("invoice_ids", ["ACC-SINV-2026-9996799"]),
        ("invoice_ids", []),
    ],
)
def test_bad_field_is_rejected(field, bad_value):
    with pytest.raises(ValidationError):
        check({**GOOD, field: bad_value})


def fake_ai(monkeypatch, replies):
    """Replaces Gemini with a fake that gives our replies one by one."""
    prompts = []

    def generate_content(model, contents, config):
        prompts.append(contents)
        return SimpleNamespace(
            text=replies[len(prompts) - 1],
            usage_metadata=SimpleNamespace(total_token_count=0),
        )

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setattr(drafts.genai, "Client", lambda api_key: client)
    return prompts


def test_retry_fixes_a_bad_first_answer(monkeypatch):
    prompts = fake_ai(monkeypatch, ["this is not json", json.dumps(GOOD)])

    assert drafts.draft_text(INVOICE).subject == "Payment reminder"
    assert len(prompts) == 2
    assert "rejected with this error" in prompts[1]


def test_gives_up_after_two_bad_answers(monkeypatch):
    prompts = fake_ai(monkeypatch, ["bad", "still bad"])

    with pytest.raises(ValidationError):
        drafts.draft_text(INVOICE)
    assert len(prompts) == 2