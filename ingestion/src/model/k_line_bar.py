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
    # ===== 成交信息 =====
    volume: int | None = None             # 成交量，单位：股
    amount: Decimal | None = None          # 成交额，单位：元


    def unique_key(self) -> tuple:
        return (
            self.source,
            self.code,
            self.trade_date,
            self.frequency,
            self.adjust_flag
        )