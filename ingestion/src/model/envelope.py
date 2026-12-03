from dataclasses import dataclass
from decimal import Decimal
import json
from datetime import datetime

@dataclass(frozen=True, slots=True)
class Envelope:
    type: str
    source: str
    batch_id: str
    published_at: datetime | None = datetime.isoformat(datetime.now())        # 必须带时区
    payload: dict
    schema_version: int = 1


    def __init__(self, data: object, batch_id: str, type: str , source: str = "bao"):
        object.__setattr__(self, "type", type)
        object.__setattr__(self, "source", source)
        object.__setattr__(self, "batch_id", batch_id)
        object.__setattr__(self, "published_at", datetime.now())
        object.__setattr__(self, "payload", data)
        object.__setattr__(self, "schema_version", 1)

    def to_json(self) -> str:
        body = {"schema_version": self.schema_version, "type": self.type, "source": self.source,
                "batch_id": self.batch_id, "published_at": self.published_at.isoformat(),
                "payload": self.payload}
        return json.dumps(body, default=_encode, ensure_ascii=False)

def _encode(o):
    if isinstance(o, Decimal):
        return format(o, "f")        # 避免 1E+2 这类科学计数法
    if isinstance(o, (datetime.date, datetime)):
        return o.isoformat()
    raise TypeError(f"契约不允许的类型: {type(o).__name__}")