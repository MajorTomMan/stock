from datetime import date, timedelta

from prefect import flow

from ingestion.tests.test_trade_calendar import (
    generateKey,
    load_calendar,
    save_calendar,
    fetch_calendar
)


class TradeCalendarService:

    def __init__(self):
        self.calendars = {}

    def get_calendar(self, year: int) -> dict:
        if year in self.calendars:
            return self.calendars[year]

        key = generateKey(year)
        calendar = load_calendar.submit(key).result()

        if calendar is None:
            print(f"{year}年交易日历缓存未命中")
            calendar = fetch_calendar(year)

            if not calendar:
                raise ValueError("交易日历为空")

            save_calendar.submit(key,calendar).result()
        else:
            print(f"{year}年交易日历缓存命中")

        self.calendars[year] = calendar

        return calendar

    def get_trading_days(self, start_date: str, end_date: str) -> list[str]:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        result = []

        while start <= end:
            calendar = self.get_calendar(start.year)
            day = start.isoformat()

            if day not in calendar:
                raise ValueError(f"缺少交易日历: {day}")

            if calendar[day]:
                result.append(day)

            start += timedelta(days=1)

        return result


@flow(name="test-calendar-range")
def main():
    service = TradeCalendarService()

    # 初始化采集
    result = service.get_trading_days("2023-01-01","2023-01-08")
    print("初始化采集:",result)

    # 非交易日增量采集
    result = service.get_trading_days("2023-01-07","2023-01-08")
    print("非交易日增量:",result)

    # 正常交易日增量采集
    result = service.get_trading_days("2023-01-07","2023-01-09")
    print("正常增量:",result)

    # 跨年份采集
    result = service.get_trading_days("2022-12-30","2023-01-03")
    print("跨年采集:",result)


if __name__ == "__main__":
    main()