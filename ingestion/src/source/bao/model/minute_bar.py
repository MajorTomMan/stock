from dataclasses import dataclass
from typing import ClassVar

from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar


@dataclass(slots=True)
class BaoMinuteBar(BaoKLineBar):
    """BaoStock 分钟线行情数据模型"""
    FIELD_GROUP: ClassVar[str] = "minute"

    # ===== 基础信息 =====
    trade_time: str | None = None  # 交易时间，YYYYMMDDHHMMSSsss


    def unique_key(self) -> tuple:
        return (
            *super(BaoMinuteBar, self).unique_key(),
            self.trade_time
        )