from dataclasses import dataclass
from typing import ClassVar
from decimal import Decimal

from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar


@dataclass(slots=True)
class BaoDailyBar(BaoKLineBar):
    """BaoStock 日线行情数据模型"""
    FIELD_GROUP: ClassVar[str] = "daily"

    frequency: str = "d"
    pre_close: Decimal | None = None  # 前收盘价，单位：元
    pct_change: Decimal | None = None  # 涨跌幅，单位：%

    # ===== 交易指标 =====
    turnover_rate: Decimal | None = None  # 换手率，单位：%

    # ===== 交易状态 =====
    trade_status: int | None = None       # 交易状态：1 正常交易、0 停牌
    is_st: bool | None = None             # 是否为 ST 股票

    # ===== 估值指标 =====
    pe_ttm: Decimal | None = None         # 市盈率 TTM，最近12个月滚动市盈率
    pb_mrq: Decimal | None = None         # 市净率 MRQ，基于最近报告期净资产
    ps_ttm: Decimal | None = None         # 市销率 TTM，基于最近12个月营业收入
    pcf_ncf_ttm: Decimal | None = None    # 市现率 TTM，基于最近12个月净现金流
