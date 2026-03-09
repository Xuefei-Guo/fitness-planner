"""Time helpers for converting UTC-naive datetimes to local display strings."""
from datetime import datetime, timezone


def format_utc_naive_as_local(dt_value: datetime | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """Format a UTC-naive datetime as local time for UI display."""
    if dt_value is None:
        return "-"

    # Datetimes in this project are stored as naive UTC in SQLite.
    dt_utc = dt_value.replace(tzinfo=timezone.utc)
    return dt_utc.astimezone().strftime(fmt)
