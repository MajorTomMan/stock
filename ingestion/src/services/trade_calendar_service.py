
import asyncio
from datetime import date, timedelta
import json

from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.utils.redis_util import RedisUtil


class TradeCalendarService:
    CACHE_TTL = 3 * 24 * 60 * 60
    key = f"stock:calendar:"
    def __init__(self):
        self.calendars = {}

    # 用于获取交易日历
    async def get_calendar(self, source: str, year: int) -> dict:
        key = f"{self.key}:{source}:cn:{year}"
        calendar = await self.load_calendar(key)
        if calendar is None:
            print("缓存未命中，从BaoStock获取交易日历")
            calendar = BaoStock().fetch_trade_dates(
                f"{year}-01-01",
                f"{year}-12-31"
            )
            await self.save_calendar(key, calendar)
        if self.calendars.get(key) is None:
            self.calendars[key] = calendar
        return calendar
    # 用于判断是否是支持的交易日
    async def is_trading_day(self, source: str, day: str) -> bool:
        year = date.fromisoformat(day).year
        key = f"{self.key}:{source}:cn:{year}"
        if self.calendars.get(key) is None:
            await self.get_calendar(source, year)
        calendar = self.calendars.get(key)
        if calendar is None:
            return False
        return calendar.get(day, False)
    
    async def get_trading_days(self,source:str, start_date: str, end_date: str) -> list[str]:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        key = f"{self.key}:{source}:cn:{start.year}"
        if self.calendars.get(key) is None:
            await self.get_calendar(source, start.year)
        calendars:list = self.calendars.get(key)
        if calendars is None:
            return []
        trading_days = []
        if calendars:
            for calendar in calendars:
                if calendar["is_trading_day"] == "1":
                    calendar_date = date.fromisoformat(calendar["calendar_date"])
                    if start <= calendar_date <= end:
                        trading_days.append(calendar["calendar_date"])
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