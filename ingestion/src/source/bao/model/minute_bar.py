from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ingestion.src.model.base_model import BaseModel


@dataclass(slots=True)
class BaoMinuteBar(BaseModel):
    """BaoStock 分钟线行情数据模型"""
    FIELD_SOURCE = "bao"
    FIELD_GROUP = "minute"
    
    # ===== 基础信息 =====
    trade_date: date | None = None  # 交易日期，YYYY-MM-DD
    trade_time: str | None = None  # 交易时间，YYYYMMDDHHMMSSsss
    code: str | None = None  # 证券代码，例如 sh.600000
    source: str = field(default="bao", init=True)

    # ===== 价格信息 =====
    open: Decimal | None = None  # 区间开盘价，精度4位小数，单位：元
    high: Decimal | None = None  # 区间最高价，精度4位小数，单位：元
    low: Decimal | None = None  # 区间最低价，精度4位小数，单位：元
    close: Decimal | None = None  # 区间收盘价，精度4位小数，单位：元

    # ===== 成交信息 =====
    volume: int | None = None  # 区间累计成交数量，单位：股
    amount: Decimal | None = None  # 区间累计成交金额，精度4位小数，单位：元

    # ===== 复权信息 =====
    adjust_flag: int = 3  # 1 后复权、2 前复权、3 不复权
