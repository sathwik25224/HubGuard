"""UTC expiration with injectable clocks and an inclusive expiry boundary."""

import re
from datetime import UTC, datetime, timedelta

from ..models import InputError


def utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise InputError("invalid_time", "An aware UTC clock is required.")
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(value: str) -> datetime:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        if timestamp(parsed) != value:
            raise ValueError
        return parsed
    except (ValueError, TypeError):
        raise InputError("invalid_time", "Invalid UTC approval timestamp.") from None


def expiry(now: datetime, duration: str) -> datetime:
    match = re.fullmatch(r"([1-9][0-9]{0,4})([dh])", duration)
    if not match:
        raise InputError(
            "invalid_expiry", "Expiry requires a positive duration such as 30d or 24h."
        )
    hours = int(match[1]) * (24 if match[2] == "d" else 1)
    if hours > 3650 * 24:
        raise InputError("invalid_expiry", "Expiry cannot exceed 3650 days.")
    return now + timedelta(hours=hours)
