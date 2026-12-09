from decimal import Decimal
from typing import TypeVar

import baostock as bs
import pandas as pd

from ingestion.src.factories.model_mapper import ModelMapper
from ingestion.src.model.stock_basic import StockBasic
from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar
from ingestion.src.source.bao.model.stock_basic import BaoStockBasic
from ingestion.src.source.stock_source import StockSource

from ingestion.src.utils.log_util import get_logger

logger = get_logger(__name__)

T = TypeVar("T", bound=BaoKLineBar)

class BaoStock(StockSource):

    def __init__(self):
        self.login()

    def __del__(self):
        self.logout()

    def fetch_trade_dates(self, start_date: str, end_date: str) -> list[dict]:
        result = bs.query_trade_dates(
            start_date=start_date,
            end_date=end_date
        )
        return self.format_data(result).to_dict(orient="records")

    def fetch_k_line(self, code: str, target_class: type[T], frequency: str, start_date: str, end_date: str) -> list[T]:
        frequency = frequency.lower()
        groups = {"d": "daily", "w": "period", "m": "period",
                  "5": "minute", "15": "minute", "30": "minute", "60": "minute"}
        if groups.get(frequency) != target_class.FIELD_GROUP or frequency not in groups:
            raise ValueError(f"K线频率与模型不匹配: {frequency}, {target_class.__name__}")
        result = self.query_k_line(
            code=code, frequency=frequency,target_class=target_class, start_date=start_date, end_date=end_date
        )
        return self.parse_bars(
            target_class=target_class, frequency=frequency, df=self.format_data(result)
        )

    def fetch_basic(self,code:str = None):
        pass

    def login_with_name(self, username: str, password: str):
        return bs.login(username=username, password=password)

    def login_status(self):
        return bs.is_logged_in()

    def login(self):
        result = bs.login()
        if result.error_code != "0":
            raise RuntimeError(f"BaoStock login failed: {result.error_code} {result.error_msg}")
        return result

    def logout(self):
        if bs:
            return bs.logout()
        else:
            pass

    def query_stock_basic(self,code:str = None):
        bs.query_stock_basic(code)
        
    # 默认为d，
    # 日k线；d=日k线、w=周、m=月、5=5分钟、
    # 15=15分钟、30=30分钟、60=60分钟k线数据，
    # 不区分大小写；指数没有分钟线数据；
    # 周线每周最后一个交易日才可以获取，
    # 月线每月最后一个交易日才可以获取
    def query_k_line(self, code: str,target_class:type[BaoKLineBar],frequency:str, start_date: str, end_date: str):
        fields = target_class.to_fields()
        rs = bs.query_history_k_data_plus(
            code=code,frequency=frequency, fields=fields, start_date=start_date, end_date=end_date
        )
        logger.info("BaoStock: query_k_line %s %s %s %s %s %s %s",code,target_class,frequency,start_date,end_date,rs.error_code,rs.error_msg)
        return rs


    def format_data(self, rs):
        if rs.error_code != "0":
            raise RuntimeError(f"BaoStock: {rs.error_code} {rs.error_msg}")
        rows = []
        while rs.next():
            rows.append(rs.get_row_data())
        return pd.DataFrame(rows, columns=rs.fields)

    def parse_bars(self, target_class: type[T], frequency: str, df: pd.DataFrame) -> list[T]:
        records = df.to_dict(orient="records")
        for record in records:
            record["frequency"] = frequency
        return ModelMapper.convert_list(target_class, records)


    

    def fetch_stock_basic(self, code: str = "") -> list[BaoStockBasic]:
        stocks = self.format_data(
            bs.query_stock_basic(code=code)
        ).to_dict(orient="records")
        return ModelMapper.convert_list(BaoStockBasic, stocks)

    def fetch_stock_list(self, trade_date: str) -> list[StockBasic]:
        stocks = self.format_data(bs.query_all_stock(trade_date))
        return stocks.to_dict(orient="records")

    def _decimal(self,value: object) -> Decimal | None:
        """Preserve source precision and distinguish missing values from zero."""
        if value is None or pd.isna(value):
            return None
        text = str(value).strip()
        if text.lower() in {"", "nan", "none", "null"}:
            return None
        return Decimal(text)

    def _integer(self,value: object) -> int | None:
        number = self._decimal(value)
        if number is None:
            return None
        if number != number.to_integral_value():
            raise ValueError(f"Expected integer value, got {value!r}")
        return int(number)
