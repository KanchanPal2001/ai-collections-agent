from datetime import date


def days_overdue(due_date: date, today: date | None = None) -> int:
    today = today or date.today()
    return max((today - due_date).days, 0)


def aging_bucket(days: int) -> str:
    if days <= 0:
        return "not_due"
    if days <= 30:
        return "1-30"
    if days <= 60:
        return "31-60"
    if days <= 90:
        return "61-90"
    return "90+"