
import asyncio
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from calendar import monthrange
from prefect import flow

from ingestion.src.config import CONFIG

from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar
from ingestion.src.task.stock_task import StockTask
from ingestion.src.services.trade_calendar_service import TradeCalendarService
from ingestion.src.workflow.daily_tasks import *

from ingestion.src.utils.log_util import get_logger

logger = get_logger(__name__)


def generateKey(task: StockTask):
    return f"stock:checkpoint:kline:{task.source}:{task.params['code']}:{task.params["frequency"]}:{task.params.get('adjust_flag',3)}"


def calculate_date_range(
    checkpoint: dict,
    latest_date: date,
    interval_days: int = CONFIG["collection"]["interval_days"]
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

# 根据交易日历和 K 线周期，判断实际抓取的数据是否存在缺失或多余
def check_trade_dates(
    trade_dates: list[str],
    bars: list,
    frequency: str,
    end_date: str
) -> bool:

    expected_dates = set()
    actual_dates = set()

    if frequency in ("w", "m"):
        periods = {}

        for day in sorted(trade_dates):
            current = date.fromisoformat(day)

            if frequency == "w":
                key = (current.isocalendar().year,
                       current.isocalendar().week)
            else:
                key = (current.year, current.month)

            periods[key] = day

        # 只保留采集区间内已经结束的周期
        expected_dates = {
            day for day in periods.values()
            if day <= end_date
        }

    else:
        # 日线、分钟线的交易日期检查
        expected_dates = {
            day for day in trade_dates
            if day <= end_date
        }

    for bar in bars:
        actual_dates.add(bar.trade_date.isoformat())

    missing_dates = expected_dates - actual_dates
    unexpected_dates = actual_dates - expected_dates

    if missing_dates:
        logger.warning("缺少行情日期: %s", sorted(missing_dates))

    if unexpected_dates:
        logger.warning("存在异常行情日期: %s", sorted(unexpected_dates))

    return not missing_dates and not unexpected_dates




@flow(name="stock-daily")
def stock_daily_flow(tasks: list[StockTask]):
    service = TradeCalendarService()
    latest_date = (
        datetime.now(ZoneInfo(CONFIG["scheduler"]["timezone"])).date()
        - timedelta(days=CONFIG["collection"]["data_delay_days"])
    )

    failed_tasks = []

    for task in tasks:
        try:
            source = task.source
            code = task.params["code"]

            if not check_checkpoint(task, latest_date):
                logger.info("%s无需更新", code)
                continue

            frequency = task.params["frequency"]
            start_date = task.params["start_date"]
            end_date = task.params["end_date"]

            calendar_end = date.fromisoformat(end_date)

            if frequency == "w":
                calendar_end += timedelta(days=6 - calendar_end.weekday())

            elif frequency == "m":
                last_day = monthrange(calendar_end.year, calendar_end.month)[1]
                calendar_end = calendar_end.replace(day=last_day)

            trade_dates = asyncio.run(
                service.get_trading_days(
                    source,
                    start_date,
                    calendar_end.isoformat()
                )
            )

            if not trade_dates:
                logger.info("%s区间内无交易日",code)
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

            if not check_trade_dates(
                trade_dates,
                validate,
                frequency,
                end_date
            ):
                raise ValueError("行情日期校验失败")

            ids = stock_daily_publish.submit(validate, task.params["batch_id"]).result()

            if len(ids) != len(validate):
                raise RuntimeError("发布数量不一致")

            save_checkpoint.submit(generateKey(task),{
                "start_date": task.params["start_date"],
                "end_date": task.params["end_date"]
            }).result()

            logger.info("任务完成: %s, 发布 %s 条",task.task_id,len(ids))

        except Exception as exc:
            failed_tasks.append(task.task_id)
            logger.exception("任务失败: %s, 原因: %s",task.task_id,exc)

    if failed_tasks:
        raise RuntimeError(f"存在采集失败的任务: {failed_tasks}")
