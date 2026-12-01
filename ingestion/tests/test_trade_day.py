from ingestion.src.source.bao.bao_stock import BaoStock


bao = BaoStock()

dates = bao.fetch_trade_dates(
    "2026-11-01",
    "2026-11-30"
)

for item in dates:
    print(item)