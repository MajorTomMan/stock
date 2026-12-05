from dataclasses import dataclass
from datetime import date

from ingestion.src.model.base_model import BaseModel


@dataclass(slots=True)
class StockBasic(BaseModel):
    code: str
    name: str
    source: str
    '''
       上市日期
    '''
    ipo_date: date | None = None
    '''
        退市日期
    '''
    out_date: date | None = None