from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ingestion.src.model.base_model import BaseModel
from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar


@dataclass(slots=True)
class BaoMinuteBar(BaoKLineBar):
    """BaoStock 分钟线行情数据模型"""
    FIELD_SOURCE = "bao"
    FIELD_GROUP = "minute"
    
    # ===== 基础信息 =====
    trade_time: str | None = None  # 交易时间，YYYYMMDDHHMMSSsss

    # ===== 成交信息 =====
    volume: int | None = None  # 区间累计成交数量，单位：股
    amount: Decimal | None = None  # 区间累计成交金额，精度4位小数，单位：元

    # ===== 复权信息 =====
    adjust_flag: int = 3  # 1 后复权、2 前复权、3 不复权
