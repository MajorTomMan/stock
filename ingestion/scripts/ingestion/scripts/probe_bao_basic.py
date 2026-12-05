






from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.source.bao.model.stock_basic import BaoStockBasic


bao = BaoStock()

basics:list[BaoStockBasic] = bao.fetch_stock_basic()
if basics:
    for basic in basics:
        if basic.status == 0:
            print(f"{basic.code} {basic.name} {basic.out_date}")


stocks:list[dict] = bao.fetch_trade_dates("2025-01-01","2025-12-31")

if stocks:
    print(len(stocks))
else:
    print(stocks)

