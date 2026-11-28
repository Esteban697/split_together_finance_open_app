from uuid import uuid4

from fastapi import Request
from pydantic import BaseModel


class Meta(BaseModel):
    request_id: str


class Envelope[T](BaseModel):
    """Standard success envelope: `{"data": ..., "meta": {"request_id": ...}}`."""

    data: T
    meta: Meta


def get_request_id(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)
    if isinstance(request_id, str):
        return request_id
    return str(uuid4())


def envelope[T](request: Request, data: T) -> Envelope[T]:
    return Envelope(data=data, meta=Meta(request_id=get_request_id(request)))
