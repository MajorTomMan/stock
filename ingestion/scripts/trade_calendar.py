import json

from prefect import flow, task

from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.utils.redis_util import RedisUtil


CACHE_TTL = 3 * 24 * 60 * 60


def generateKey(year: int) -> str:
    return f"stock:calendar:bao:cn:{year}"


@task
async def load_calendar(key: str) -> dict | None:
    async with RedisUtil() as redis:
        result = await redis.get(key)
        if result is None:
            return None
        return json.loads(result)


@task
async def save_calendar(key: str, calendar: dict):
    async with RedisUtil() as redis:
        await redis.set(
            key,
            json.dumps(calendar,ensure_ascii=False),
            ex=CACHE_TTL
        )


@task
def fetch_calendar(year: int) -> dict:
    bao = BaoStock()
    records = bao.fetch_trade_dates(
        f"{year}-01-01",
        f"{year}-12-31"
    )

    calendar = {}

    for record in records:
        calendar[record["calendar_date"]] = (
            record["is_trading_day"] == "1"
        )

    return calendar


@flow(name="test-trade-calendar")
def main():
    key = generateKey(2023)
    calendar = load_calendar.submit(key).result()

    if calendar is None:
        print("缓存未命中，从BaoStock获取交易日历")
        calendar = fetch_calendar(2023)

        if not calendar:
            raise ValueError("交易日历为空")

        save_calendar.submit(key,calendar).result()
    else:
        print("缓存命中，从Redis获取交易日历")

    print(f"日历总数: {len(calendar)}")

    for day in list(calendar.keys())[:10]:
        print(day,calendar[day])


if __name__ == "__main__":
    main()