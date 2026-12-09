from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.bao.model.minute_bar import BaoMinuteBar
from ingestion.src.source.bao.model.period_bar import BaoPeriodBar


k_line = BaoStock().fetch_k_line("sz.002084",BaoMinuteBar, "15", "2023-01-03", "2023-12-21")
print(k_line)