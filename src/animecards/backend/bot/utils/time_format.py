from datetime import datetime, timezone


def next_open(next_open: datetime | None) -> str:
    if next_open is None:
        return "✅"

    if next_open.tzinfo is None:
        next_open = next_open.replace(tzinfo=timezone.utc)
    else:
        next_open = next_open.astimezone(timezone.utc)

    now = datetime.now(timezone.utc)
    if next_open <= now:
        return "✅"
    delta = next_open - now
    total_seconds = delta.total_seconds()
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60

    parts = []

    if hours:
        parts.append(f"{int(hours)} ч")
    if minutes:
        parts.append(f"{int(minutes)} м")
    if seconds:
        parts.append(f"{int(seconds)} с")

    return " ".join(parts)