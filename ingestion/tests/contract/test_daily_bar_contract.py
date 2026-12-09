import json
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from jsonschema import Draft202012Validator

from ingestion.src.model.envelope import Envelope
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar

SCHEMA = json.loads(
    (Path(__file__).resolve().parents[3] / "docs" / "contracts" / "daily_bar.v1.schema.json").read_text(encoding="utf-8")
)
VALIDATOR = Draft202012Validator(SCHEMA)


def message(bar, batch_id="bao-daily-20261203-183000") -> dict:
    env = Envelope(type="daily_bar", source=bar.source, batch_id=batch_id, payload=bar.to_payload())
    return json.loads(env.to_json())


NORMAL = BaoDailyBar(
    trade_date=date(2023, 1, 3), code="sh.600000",
    open=Decimal("10.00"), high=Decimal("10.20"), low=Decimal("9.90"), close=Decimal("10.10"),
    pre_close=Decimal("10.00"), volume=1234500, amount=Decimal("12467250.00"),
    pct_change=Decimal("1.0000"), turnover_rate=Decimal("0.3000"), trade_status=1, is_st=False,
)
SUSPENDED = BaoDailyBar(
    trade_date=date(2023, 1, 4), code="sz.000004",
    open=Decimal("10.10"), high=Decimal("10.10"), low=Decimal("10.10"), close=Decimal("10.10"),
    pre_close=Decimal("10.10"), volume=None, amount=None, trade_status=0, is_st=False,
)


class DailyBarContractTest(unittest.TestCase):
    def test_normal_day_matches_schema(self):
        VALIDATOR.validate(message(NORMAL))

    def test_suspended_day_keeps_null_volume(self):
        msg = message(SUSPENDED)
        VALIDATOR.validate(msg)
        self.assertIsNone(msg["payload"]["volume"])
        self.assertEqual(msg["payload"]["trade_status"], 0)

    def test_exchange_symbol_split_and_no_legacy_fields(self):
        payload = message(NORMAL)["payload"]
        self.assertEqual((payload["exchange"], payload["symbol"]), ("SSE", "600000"))
        self.assertNotIn("code", payload)
        self.assertNotIn("source", payload)
        self.assertEqual(payload["frequency"], "d")

    def test_frequency_is_daily_or_missing(self):
        msg = message(NORMAL)
        msg["payload"]["frequency"] = "w"
        self.assertFalse(VALIDATOR.is_valid(msg))
        del msg["payload"]["frequency"]
        VALIDATOR.validate(msg)

    def test_missing_batch_id_fails_schema(self):
        msg = message(NORMAL)
        del msg["batch_id"]
        self.assertFalse(VALIDATOR.is_valid(msg))

    def test_float_in_payload_fails_schema(self):
        msg = message(NORMAL)
        msg["payload"]["close"] = 10.1  # json.dumps 不会拦截 float,只能靠 Schema
        self.assertFalse(VALIDATOR.is_valid(msg))


if __name__ == "__main__":
    unittest.main()
