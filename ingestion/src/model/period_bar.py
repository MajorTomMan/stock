from datetime import date
from decimal import Decimal
from dataclasses import dataclass, fields
from ingestion.src.model.base_model import BaseModel


@dataclass(slots=True)
class PeriodBar(BaseModel):
    

    def transformation(self):
        """遍历模型字段，将日期转换为字符串并返回键值对。"""
        for field in fields(self):
            if field.name == "trade_date":
                yield field.name, self.trade_date.strftime("%Y-%m-%d")
            else:
                yield field.name, getattr(self, field.name)
