from datetime import date
from decimal import Decimal
from dataclasses import dataclass, field, fields
from typing import ClassVar
from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar


@dataclass(slots=True)
class BaoPeriodBar(BaoKLineBar):
    """BaoStock 周线、月线行情数据模型"""
    FIELD_SOURCE: ClassVar[str] = "bao"
    FIELD_GROUP: ClassVar[str] = "period"

    # ===== 成交信息 =====
    volume: int | None = None  # 成交数量，单位：股
    amount: Decimal | None = None  # 成交金额，精度4位小数，单位：元

    # ===== 复权信息 =====
    adjust_flag: int = 3  # 1 后复权、2 前复权、3 不复权

    # ===== 交易指标 =====
    turnover_rate: Decimal | None = None  # 换手率，精度6位小数，单位：%

    # 涨跌幅 = (区间末收盘价 - 区间首日前收盘价) / 区间首日前收盘价 × 100%
    pct_change: Decimal | None = None  # 精度6位小数，单位：%

