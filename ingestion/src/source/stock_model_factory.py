from ingestion.src.model.k_line_bar import KLineBar
from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.bao.model.minute_bar import BaoMinuteBar
from ingestion.src.source.bao.model.period_bar import BaoPeriodBar
from ingestion.src.source.stock_source import StockSource

class StockModelFactory:

    def __init__(self):
        self.sources = {
            "bao": {
                "d": BaoDailyBar,
                "w":BaoPeriodBar,
                "m":BaoPeriodBar,
                "5":BaoMinuteBar,
                "15":BaoMinuteBar,
                "30":BaoMinuteBar,
                "60":BaoMinuteBar,
            }
        }

    def get(self, source: str, frequency: str) -> type[KLineBar]:
        source_class = self.sources.get(source).get(frequency)

        if source_class is None:
            raise ValueError(f"不存在该类数据源: {source}")

        return source_class