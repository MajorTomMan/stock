import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from ingestion.src.factories.model_mapper import ModelMapper
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.bao.model.minute_bar import BaoMinuteBar
from ingestion.src.source.bao.model.period_bar import BaoPeriodBar


CASES = [
    (BaoDailyBar, "d", "date,code,open,high,low,close,volume,amount,adjustflag,preclose,pctChg,turn,tradestatus,isST,peTTM,pbMRQ,psTTM,pcfNcfTTM"),
    (BaoPeriodBar, "w", "date,code,open,high,low,close,volume,amount,adjustflag,turn,pctChg"),
    (BaoPeriodBar, "m", "date,code,open,high,low,close,volume,amount,adjustflag,turn,pctChg"),
    (BaoMinuteBar, "5", "date,code,open,high,low,close,volume,amount,adjustflag,time"),
    (BaoMinuteBar, "15", "date,code,open,high,low,close,volume,amount,adjustflag,time"),
    (BaoMinuteBar, "30", "date,code,open,high,low,close,volume,amount,adjustflag,time"),
    (BaoMinuteBar, "60", "date,code,open,high,low,close,volume,amount,adjustflag,time"),
]

RAW = {
    "date": "2023-01-03", "code": "sh.600000",
    "open": "10.0000", "high": "10.2000", "low": "9.9000", "close": "10.1000",
    "preclose": "10.0000", "volume": "1234500", "amount": "12467250.0000",
    "adjustflag": "3", "turn": "0.300000", "pctChg": "1.000000",
    "tradestatus": "1", "isST": "0", "peTTM": "5.0000",
    "pbMRQ": "1.0000", "psTTM": "2.0000", "pcfNcfTTM": "3.0000",
    "time": "20230103093500000",
}


class KLineModelTest(unittest.TestCase):

    def test_query_fields(self):
        for model, frequency, expected in CASES:
            with self.subTest(frequency=frequency):
                names = model.to_fields().split(",")
                self.assertCountEqual(names, expected.split(","))
                self.assertNotIn("frequency", names)
                self.assertNotIn("source", names)

    def test_model_conversion(self):
        for model, frequency, expected in CASES:
            with self.subTest(frequency=frequency):
                record = {name: RAW[name] for name in expected.split(",")}
                record["frequency"] = frequency
                bar = ModelMapper.convert(model, record)
                self.assertIs(type(bar), model)
                self.assertEqual(bar.frequency, frequency)
                self.assertEqual(bar.source, "bao")
                self.assertEqual(bar.trade_date, date(2023, 1, 3))
                self.assertEqual(bar.volume, 1234500)
                self.assertIs(type(bar.volume), int)
                self.assertEqual(bar.close, Decimal("10.1000"))
                self.assertEqual(bar.amount, Decimal("12467250.0000"))
                self.assertEqual(bar.adjust_flag, 3)
                if model is BaoMinuteBar:
                    self.assertEqual(bar.trade_time, RAW["time"])
                else:
                    self.assertEqual(bar.pct_change, Decimal("1.000000"))
                    self.assertEqual(bar.turnover_rate, Decimal("0.300000"))
                if model is BaoDailyBar:
                    self.assertEqual(bar.pre_close, Decimal("10.0000"))
                    self.assertIs(bar.is_st, False)
                self.assertEqual(model.from_json(model.to_json(bar)), bar)

    def test_frequency_is_per_instance(self):
        week = ModelMapper.convert(BaoPeriodBar, {**RAW, "frequency": "w"})
        month = ModelMapper.convert(BaoPeriodBar, {**RAW, "frequency": "m"})
        self.assertEqual((week.frequency, month.frequency), ("w", "m"))
        self.assertEqual(BaoPeriodBar().frequency, "")

    def test_empty_volume_is_none(self):
        bar = ModelMapper.convert(BaoDailyBar, {**RAW, "volume": ""})
        self.assertIsNone(bar.volume)


class FakeResult:
    """模拟 BaoStock 的查询结果，不连接真实服务。"""
    error_code = "0"
    error_msg = ""

    def __init__(self, fields):
        self.fields = fields.split(",")
        self.rows = iter([[RAW[name] for name in self.fields]])

    def next(self):
        self.row = next(self.rows, None)
        return self.row is not None

    def get_row_data(self):
        return self.row


class KLineFetchTest(unittest.TestCase):

    def test_fetch_all_frequencies(self):
        from ingestion.src.source.bao.bao_stock import BaoStock

        with patch.object(BaoStock, "login"), patch.object(BaoStock, "logout"), patch(
            "ingestion.src.source.bao.bao_stock.bs.query_history_k_data_plus",
            side_effect=lambda **kwargs: FakeResult(kwargs["fields"])
        ) as query:
            bao = BaoStock()
            for model, frequency, _ in CASES:
                with self.subTest(frequency=frequency):
                    bars = bao.fetch_k_line("sh.600000", model, frequency, "2023-01-03", "2023-01-03")
                    self.assertEqual(len(bars), 1)
                    self.assertIs(type(bars[0]), model)
                    self.assertEqual(bars[0].frequency, frequency)
                    self.assertEqual(query.call_args.kwargs["frequency"], frequency)
                    self.assertNotIn("frequency", query.call_args.kwargs["fields"].split(","))
            with self.assertRaises(ValueError):
                bao.fetch_k_line("sh.600000", BaoDailyBar, "w", "2023-01-03", "2023-01-03")
            del bao


if __name__ == "__main__":
    unittest.main()
