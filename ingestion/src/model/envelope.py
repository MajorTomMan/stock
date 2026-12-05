import json
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal


def _now() -> datetime:
    """带时区的当前时间(契约要求 published_at 带时区)。"""
    return datetime.now().astimezone()


@dataclass(frozen=True, slots=True)
class Envelope:
    """消息信封,字段与 docs/MESSAGE_CONTRACT.md 一致。"""

    type: str
    source: str
    batch_id: str
    payload: dict
    published_at: datetime = field(default_factory=_now)
    schema_version: int = 1

    def to_json(self) -> str:
        if self.published_at.tzinfo is None:
            raise ValueError("published_at 必须带时区")
        body = {
            "schema_version": self.schema_version,
            "type": self.type,
            "source": self.source,
            "batch_id": self.batch_id,
            "published_at": self.published_at.isoformat(),
            "payload": self.payload,
        }
        return json.dumps(body, default=_encode, ensure_ascii=False)


def _encode(o):
    if isinstance(o, Decimal):
        return format(o, "f")  # 避免 1E+2 这类科学计数法
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(f"契约不允许的类型: {type(o).__name__}")
