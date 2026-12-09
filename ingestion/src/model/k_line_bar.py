from datetime import date
from decimal import Decimal
from dataclasses import  dataclass, fields
from ingestion.src.model.base_model import BaseModel


@dataclass(slots=True)
class KLineBar(BaseModel):
    ''' K线基础模型'''
    
    # ===== 基础信息 =====
    trade_date: date | None = None            # 交易日期
    code: str | None = None            # 股票代码，例如 sh.600000
    source : str | None = None                 # 数据来源，例如 BaoStock
    # ===== 价格信息 =====
    open: Decimal | None = None       # 开盘价，元/股
    high: Decimal | None = None       # 最高价，元/股
    low: Decimal | None = None        # 最低价，元/股
    close: Decimal | None = None      # 收盘价，元/股
    volume: Decimal | None = None
    amount: Decimal | None = None