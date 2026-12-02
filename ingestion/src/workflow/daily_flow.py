
import asyncio
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from prefect import flow

from ingestion.src.task.stock_task import StockTask
from ingestion.src.services.trade_calendar_service import TradeCalendarService
from ingestion.src.workflow.daily_tasks import *


def generateKey(task: StockTask):
    return f"stock:checkpoint:{task.source}:{task.dataset}:{task.params['code']}:{task.params.get('adjust_flag',3)}"


def calculate_date_range(
    checkpoint: dict,
    latest_date: date,
    interval_days: int = 90
) -> dict:
    start_date = (
        date.fromisoformat(checkpoint["end_date"])
        + timedelta(days=1)
    )

    end_date = min(
        start_date + timedelta(days=interval_days - 1),
        latest_date
    )

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat()
    }


def check_checkpoint(task: StockTask,latest_date: date) -> bool:
    key = generateKey(task)
    checkpoint = load_checkpoint.submit(key).result()

    if checkpoint is not None:
        task.params.update(
            calculate_date_range(checkpoint,latest_date)
        )
    else:
        end_date = date.fromisoformat(task.params["end_date"])
        task.params["end_date"] = min(end_date,latest_date).isoformat()

    if task.params["start_date"] > task.params["end_date"]:
        return False

    return True


def check_trade_dates(trade_dates: list[str],bars: list) -> bool:
    expected_dates = set(trade_dates)
    actual_dates = set()

    for bar in bars:
        actual_dates.add(bar.trade_date.isoformat())

    missing_dates = expected_dates - actual_dates
    unexpected_dates = actual_dates - expected_dates

    if missing_dates:
        print(f"缺少行情日期: {sorted(missing_dates)}")
        return False

    if unexpected_dates:
        print(f"存在异常行情日期: {sorted(unexpected_dates)}")
        return False

    return True


@flow(name="stock-daily")
def stock_daily_flow(tasks: list[StockTask]):
    service = TradeCalendarService()
    latest_date = (
        datetime.now(ZoneInfo("Asia/Shanghai")).date()
        - timedelta(days=1)
    )

    failed_tasks = []

    for task in tasks:
        try:
            source = task.source
            code = task.params["code"]

            if not check_checkpoint(task,latest_date):
                print(f"{code}无需更新")
                continue

            trade_dates = asyncio.run(
                service.get_trading_days(
                    source,
                    task.params["start_date"],
                    task.params["end_date"]
                )
            )

            if not trade_dates:
                print(f"{code}区间内无交易日")
                continue

            data = fetch_daily.submit(task=task).result()

            deduplicate = deduplicate_daily.submit(
                source,data
            ).result()

            validate = validate_daily.submit(
                source,deduplicate
            ).result()

            if len(validate) != len(deduplicate):
                raise ValueError("存在校验失败的数据")

            if not check_trade_dates(trade_dates,validate):
                raise ValueError("行情日期校验失败")

            ids = stock_daily_publish.submit(validate).result()

            if len(ids) != len(validate):
                raise RuntimeError("发布数量不一致")

            save_checkpoint.submit(generateKey(task),{
                "start_date": task.params["start_date"],
                "end_date": task.params["end_date"]
            }).result()

            print(f"任务完成: {task.task_id}, 发布 {len(ids)} 条")

        except Exception as exc:
            failed_tasks.append(task.task_id)
            print(f"任务失败: {task.task_id}, 原因: {exc}")

    if failed_tasks:
        raise RuntimeError(f"存在采集失败的任务: {failed_tasks}")
