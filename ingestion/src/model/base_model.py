from dataclasses import dataclass, asdict, fields
from datetime import date
from decimal import Decimal
from typing import Self, get_args
import json

from ingestion.src.utils.symbol_util import SymbolUtil


@dataclass(slots=True)
class BaseModel:

    @classmethod
    def to_dict(cls, instance) -> dict:
        return asdict(instance)

    @classmethod
    def from_dict(cls, data: dict) -> Self:
        params = {}

        for field in fields(cls):
            if not field.init or field.name not in data:
                continue

            value = data[field.name]
            types = get_args(field.type) or (field.type,)

            if value is None or value == "":
                if type(None) in types:
                    params[field.name] = None
                    continue

            if Decimal in types:
                value = Decimal(str(value))
            elif date in types and isinstance(value, str):
                value = date.fromisoformat(value)
            elif int in types:
                number = Decimal(str(value))
                if number != number.to_integral_value():
                    raise ValueError(f"无效整数: {value}")
                value = int(number)
            elif bool in types:
                text = str(value).lower()
                if text in ("1", "true"):
                    value = True
                elif text in ("0", "false"):
                    value = False
                else:
                    raise ValueError(f"无效布尔值: {value}")

            params[field.name] = value

        return cls(**params)

    @classmethod
    def to_json(cls, instance) -> str:
        return json.dumps(cls.to_dict(instance), default=str)

    @classmethod
    def from_json(cls, json_str: str) -> Self:
        return cls.from_dict(json.loads(json_str))

    def to_payload(cls) -> dict:
        exchange, symbol = SymbolUtil.split_code(cls.code)
        data = asdict(cls)
        data.pop("code")
        data.pop("source")
        return {"exchange": exchange, "symbol": symbol, **data}

    def to_fields(cls):
        pass