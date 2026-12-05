
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

from prefect import flow
from prefect.schedules import Cron
from ingestion.src.config import CONFIG

from ingestion.src.services.trade_calendar_service import TradeCalendarService
from ingestion.src.workflow.daily_tasks import *

from ingestion.src.utils.log_util import get_logger

logger = get_logger(__name__)



@flow(name="stock-basic-flow")
def stock_basic_flow(batch_id:str):
    bao = BaoStock()
    stocks = bao.fetch_stock_basic()
    if stocks:
        envelopes = [
            Envelope(type="stock_basic", source=stock.source, batch_id=batch_id, payload=stock.to_payload())
            for stock in stocks
        ]
        asyncio.run(RedisStreamPublisher.publish("stock-basic-data",envelopes))



if __name__ == "__main__":
    now = datetime.now(ZoneInfo(CONFIG["scheduler"]["timezone"]))
    batch_id = f"bao-daily-{now:%Y%m%d-%H%M%S}"
    stock_basic_flow(batch_id=batch_id)