import json
import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from ingestion.src.constant.redis import RedisStream
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.task.stock_task import StockTask
from ingestion.src.workflow.daily_tasks import (
    deduplicate_daily, fetch_daily, stock_daily_publish, validate_daily,
)


class DailyTasksTest(unittest.IsolatedAsyncioTestCase):

    async def test_fetch_validate_publish(self):
        task = StockTask(task_id="test", source="bao", dataset="daily", params={
            "code": "sh.600000", "start_date": "2023-01-03", "end_date": "2023-01-03"
        })
        bar = BaoDailyBar(
            code="sh.600000", trade_date=date(2023, 1, 3),
            open=Decimal("10.00"), high=Decimal("10.20"),
            low=Decimal("9.90"), close=Decimal("10.10"),
            volume=100, amount=Decimal("1010.00"), trade_status=1
        )
        with patch("ingestion.src.workflow.daily_tasks.StockSourceFactory") as factory:
            source = factory.return_value.get.return_value
            source.fetch_k_line.return_value = [bar, bar]
            data = fetch_daily.fn(task)
            source.fetch_k_line.assert_called_once_with(
                code="sh.600000", target_class=BaoDailyBar, frequency="d",
                start_date="2023-01-03", end_date="2023-01-03"
            )

        unique = deduplicate_daily.fn("bao", data)
        valid = validate_daily.fn("bao", unique)
        self.assertEqual(valid, [bar])

        with patch("ingestion.src.workflow.daily_tasks.RedisStreamPublisher.publish",
                   new_callable=AsyncMock, return_value=["1-0"]) as publish:
            ids = await stock_daily_publish.fn(valid, "batch-1")
            self.assertEqual(ids, ["1-0"])
            stream, envelopes = publish.await_args.args
            self.assertEqual(stream, RedisStream.Name)
            self.assertEqual(len(envelopes), 1)
            message = json.loads(envelopes[0].to_json())
            self.assertEqual(message["type"], "daily_bar")
            self.assertEqual(message["source"], "bao")
            self.assertEqual(message["payload"]["frequency"], "d")
            self.assertIs(type(message["payload"]["volume"]), int)
            self.assertEqual(message["payload"]["amount"], "1010.00")


if __name__ == "__main__":
    unittest.main()
