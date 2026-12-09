from decimal import Decimal
from dataclasses import dataclass
from typing import ClassVar
from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar


@dataclass(slots=True)
class BaoPeriodBar(BaoKLineBar):
    """BaoStock 周线、月线行情数据模型"""
    FIELD_GROUP: ClassVar[str] = "period"

    # ===== 交易指标 =====
    turnover_rate: Decimal | None = None  # 换手率，精度6位小数，单位：%

    # 涨跌幅 = (区间末收盘价 - 区间首日前收盘价) / 区间首日前收盘价 × 100%
    pct_change: Decimal | None = None  # 精度6位小数，单位：%
