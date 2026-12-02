
from datetime import date, timedelta
import json

from ingestion.src.utils.redis_util import RedisUtil


class TradeCalendarService:
    CACHE_TTL = 3 * 24 * 60 * 60
    key = f"stock:calendar:"
    def __init__(self):
        pass

    # 用于获取交易日历
    def get_calendar(self, source: str, year: int) -> dict:
        key += f"{source}:cn:{year}"
        calendar = self.load_calendar(key)
        if calendar is None:
            print("缓存未命中，从BaoStock获取交易日历")
            calendar = self.fetch_calendar(year)
            self.save_calendar(key, calendar)
        return calendar
    # 用于判断是否是支持的交易日
    def is_trading_day(self,source:str,day: str) -> bool:
        key = f"{self.key}{source}:cn:{date.fromisoformat(day).year}"
        cached = self.load_calendar(key)
        if cached is None:
            print("缓存未命中，从BaoStock获取交易日历")
            cached = self.fetch_calendar(date.fromisoformat(day).year)
            self.save_calendar(key, cached)
        return cached.get(day, False)
    def get_trading_days(self, start_date: str, end_date: str) -> list[str]:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        trading_days = []
        for single_date in (start + timedelta(n) for n in range((end - start).days + 1)):
            if self.is_trading_day("bao", single_date.isoformat()):
                trading_days.append(single_date.isoformat())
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