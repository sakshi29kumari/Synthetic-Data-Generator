from datetime import datetime, timedelta
import random

def generate(field):

    start = field.get("start_date", "2020-01-01")
    end = field.get("end_date", "2025-12-31")

    # Handle split for ISO format datetime strings
    if isinstance(start, str):
        start = start.split("T")[0]
    if isinstance(end, str):
        end = end.split("T")[0]

    try:
        start_date = datetime.strptime(start, "%Y-%m-%d")
    except Exception:
        start_date = datetime(2020, 1, 1)

    try:
        end_date = datetime.strptime(end, "%Y-%m-%d")
    except Exception:
        end_date = datetime(2025, 12, 31)

    # Ensure range start is before or equal to range end
    if start_date > end_date:
        start_date, end_date = end_date, start_date

    days = (end_date - start_date).days
    random_days = random.randint(0, max(0, days))
    result = start_date + timedelta(days=random_days)

    return result.strftime("%Y-%m-%d")