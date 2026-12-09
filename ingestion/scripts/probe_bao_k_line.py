"""手工联调 BaoStock K线接口（需要联网）。"""
from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.bao.model.minute_bar import BaoMinuteBar
from ingestion.src.source.bao.model.period_bar import BaoPeriodBar


if __name__ == "__main__":
    bao = BaoStock()
    for model, frequency in [
        (BaoDailyBar, "d"),
        (BaoPeriodBar, "w"),
        (BaoPeriodBar, "m"),
        (BaoMinuteBar, "15"),
    ]:
        bars = bao.fetch_k_line(
            code="sz.002084", target_class=model, frequency=frequency,
            start_date="2023-01-03", end_date="2023-02-03"
        )
        print(frequency, len(bars), bars[:1])
