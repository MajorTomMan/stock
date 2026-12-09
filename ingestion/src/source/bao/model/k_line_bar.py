from dataclasses import dataclass
from typing import ClassVar

from ingestion.src.model.k_line_bar import KLineBar


@dataclass(slots=True)
class BaoKLineBar(KLineBar):
    """BaoStock K线基础模型。"""
    FIELD_SOURCE: ClassVar[str] = "bao"

    source: str = "bao"
    frequency: str = ""  # K线频率，由查询参数赋值
    adjust_flag: int = 3  # 1 后复权、2 前复权、3 不复权
