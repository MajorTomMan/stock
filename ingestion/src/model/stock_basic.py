from dataclasses import dataclass
from datetime import date

from ingestion.src.model.base_model import BaseModel


@dataclass(slots=True)
class StockBasic(BaseModel):
    code: str
    name: str
    source: str
    ipo_date: date | None = None
    out_date: date | None = None