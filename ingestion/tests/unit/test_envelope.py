import json
import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from ingestion.src.model.envelope import Envelope


def make(payload, **kw):
    return Envelope(type="daily_bar", source="bao", batch_id="b1", payload=payload, **kw)


class EnvelopeTest(unittest.TestCase):
    def test_import_and_defaults(self):
        env = make({"a": 1})
        self.assertEqual(env.schema_version, 1)
        self.assertIsNotNone(env.published_at.tzinfo)

    def test_decimal_and_date_serialization(self):
        body = json.loads(make({"p": Decimal("10.50"), "big": Decimal("1E+2"), "d": date(2023, 1, 3)}).to_json())
        self.assertEqual(body["payload"], {"p": "10.50", "big": "100", "d": "2023-01-03"})

    def test_null_and_zero_stay_distinct(self):
        body = json.loads(make({"zero": 0, "none": None}).to_json())
        self.assertEqual(body["payload"]["zero"], 0)
        self.assertIsNone(body["payload"]["none"])

    def test_unknown_types_are_rejected(self):
        with self.assertRaises(TypeError):
            make({"s": {1, 2}}).to_json()

    def test_naive_published_at_is_rejected(self):
        with self.assertRaises(ValueError):
            make({}, published_at=datetime(2026, 12, 3, 18, 30)).to_json()

    def test_aware_published_at_roundtrips(self):
        ts = datetime(2026, 12, 3, 18, 30, tzinfo=timezone.utc)
        self.assertEqual(json.loads(make({}, published_at=ts).to_json())["published_at"], ts.isoformat())


if __name__ == "__main__":
    unittest.main()
