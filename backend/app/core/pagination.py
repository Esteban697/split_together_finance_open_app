import base64
import binascii
from datetime import datetime
from uuid import UUID

from app.core.errors import ValidationAppError


def encode_cursor(created_at: datetime, object_id: UUID) -> str:
    raw = f"{created_at.isoformat()}|{object_id}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        timestamp, object_id = raw.rsplit("|", 1)
        return datetime.fromisoformat(timestamp), UUID(object_id)
    except (ValueError, binascii.Error, UnicodeError) as exc:
        raise ValidationAppError(
            "Invalid pagination cursor.",
            details=[{"field": "cursor", "reason": "invalid"}],
        ) from exc
