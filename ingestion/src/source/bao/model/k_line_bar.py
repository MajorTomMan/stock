from datetime import date
from decimal import Decimal
from dataclasses import  dataclass, field, fields
from ingestion.src.model.base_model import BaseModel
from ingestion.src.model.k_line_bar import KLineBar


@dataclass(slots=True)
class BaoKLineBar(KLineBar):
    ''' K线基础模型'''
    
    ''' Bao用于区分K线的频率'''
    frequency:str = ""
    source: str = "bao"