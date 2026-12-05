from dataclasses import dataclass

from ingestion.src.model.stock_basic import StockBasic


@dataclass(slots=True)
class BaoStockBasic(StockBasic):
    source: str = "bao"
    '''
    	证券类型，其中1：股票，2：指数，3：其它，4：可转债，5：ETF
    '''
    security_type: int | None = None
    '''
    	上市状态，其中1：上市，0：退市
    '''
    status: int | None = None


    