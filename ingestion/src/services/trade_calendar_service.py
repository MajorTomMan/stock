
import asyncio
from datetime import date, timedelta
import json

from ingestion.src.config import CONFIG
from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.utils.redis_util import RedisUtil

from ingestion.src.utils.log_util import get_logger

logger = get_logger(__name__)


class TradeCalendarService:
    CACHE_TTL = CONFIG["calendar"]["cache_days"] * 24 * 60 * 60
    key = f"stock:calendar"
    def __init__(self):
        self.calendars = {}

    # 用于获取交易日历
    async def get_calendar(self, source: str, year: int) -> dict:
        key = f"{self.key}:{source}:cn:{year}"
        if key in self.calendars:
            return self.calendars[key]
        calendar = await self.load_calendar(key)
        if calendar is not None:
            logger.debug("交易日历Redis缓存命中: %s",key)
        if calendar is None:
            logger.info("交易日历缓存未命中，从BaoStock获取: %s",key)
            records = BaoStock().fetch_trade_dates(
                f"{year}-01-01",
                f"{year}-12-31"
            )
            if not records:
                raise ValueError("交易日历为空")
            calendar = {}

            for record in records:
                calendar[record["calendar_date"]] = (
                    record["is_trading_day"] == "1"
                )

            await self.save_calendar(key,calendar)

        self.calendars[key] = calendar

        return calendar
    # 用于判断是否是支持的交易日
    async def is_trading_day(self, source: str, day: str) -> bool:
        year = date.fromisoformat(day).year
        calendar = await self.get_calendar(source,year)

        if day not in calendar:
            raise ValueError(f"缺少交易日历: {day}")

        return calendar[day]
    
    async def get_trading_days(self,source: str,start_date: str,end_date: str) -> list[str]:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        trading_days = []

        while start <= end:
            day = start.isoformat()

            if await self.is_trading_day(source,day):
                trading_days.append(day)

            start += timedelta(days=1)

        return trading_days
    #加载交易日历
    async def load_calendar(self, key: str) -> dict:
        async with RedisUtil() as redis:
            result = await redis.get(key)
            if result is None:
                return None
            return json.loads(result)
    # 保存交易日历
    async def save_calendar(self, key: str, calendar: dict):
        async with RedisUtil() as redis:
            await redis.set(
                key,
                json.dumps(calendar,ensure_ascii=False),
                ex=self.CACHE_TTL
            )




if __name__ == "__main__":
    service = TradeCalendarService()
    result = asyncio.run(service.get_trading_days("bao", "2023-01-01", "2023-12-31"))
    print(result)
