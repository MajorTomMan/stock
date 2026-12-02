
import asyncio
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from prefect import flow, task
from prefect.schedules import Cron

from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.task.stock_task import StockTask
from ingestion.src.task.task_generator import TaskGenerator
from ingestion.src.utils.redis_util import RedisUtil
from ingestion.src.services.trade_calendar_service import TradeCalendarService

from ingestion.src.workflow.daily_tasks import (
    fetch_daily,
    deduplicate_daily,
    validate_daily,
    stock_daily_publish
)

from prefect.client.schemas.objects import (
    ConcurrencyLimitConfig,
    ConcurrencyLimitStrategy
)


def generateKey(task: StockTask):
    return f"stock:checkpoint:{task.source}:{task.dataset}:{task.params['code']}:{task.params.get('adjust_flag', 3)}"


@task
async def load_checkpoint(key: str) -> dict | None:
    if not key:
        raise ValueError("业务键不能为空")

    async with RedisUtil() as redis:
        result = await redis.get(key)

        if result is None:
            return None

        return json.loads(result)


@task
async def save_checkpoint(key: str,checkpoint: dict):
    if not key:
        raise ValueError("业务键不能为空")

    async with RedisUtil() as redis:
        await redis.set(
            key,
            json.dumps(checkpoint,ensure_ascii=False)
        )


# 计算新的增量采集区间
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


# 检查并更新任务时间区间
def check_checkpoint(task: StockTask,latest_date: date) -> bool:
    key = generateKey(task)
    cached_checkpoint = load_checkpoint.submit(key).result()

    if cached_checkpoint:
        print(f"{task.params['code']}的检查点为:{cached_checkpoint}")

        task.params.update(
            calculate_date_range(cached_checkpoint,latest_date)
        )
    else:
        print(f"{task.params['code']}的检查点为空")

        end_date = date.fromisoformat(task.params["end_date"])
        task.params["end_date"] = min(end_date,latest_date).isoformat()

    if task.params["start_date"] > task.params["end_date"]:
        print(f"{task.params['code']}无需更新")
        return False

    return True


# 自动生成采集任务
@task
def generate_tasks() -> list[StockTask]:
    bao = BaoStock()
    stocks = bao.fetch_stock_basic()
    result = []

    for stock in stocks:
        if stock.security_type == 1 and stock.status == 1:
            result.append(stock)

    return TaskGenerator.generate_daily_tasks(
        result,"2023-01-01","2023-12-31"
    )


# 检查行情日期完整性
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


@flow(name="bao-stock-daily")
def stock_daily_flow(tasks: list[StockTask]):
    service = TradeCalendarService()

    # 暂时只采集昨日及以前的行情
    latest_date = (
        datetime.now(ZoneInfo("Asia/Shanghai")).date()
        - timedelta(days=1)
    )

    for task in tasks:
        try:
            source = task.source
            code = task.params["code"]

            # 1. 检查采集进度
            if not check_checkpoint(task,latest_date):
                continue

            # 2. 获取区间内的交易日
            trade_dates = asyncio.run(
                service.get_trading_days(
                    source,
                    task.params["start_date"],
                    task.params["end_date"]
                )
            )

            if not trade_dates:
                print(f"{code}区间内无交易日，跳过采集")
                continue

            print(f"股票代码: {code}")
            print(f"采集区间: {task.params['start_date']} ~ {task.params['end_date']}")
            print(f"预期交易日数量: {len(trade_dates)}")

            # 3. 采集数据
            data = fetch_daily.submit(task=task).result()

            # 4. 去重
            deduplicate = deduplicate_daily.submit(source,data).result()

            # 5. 校验
            validate = validate_daily.submit(source,deduplicate).result()

            if len(validate) != len(deduplicate):
                raise ValueError("存在校验失败的数据")

            # 6. 检查交易日期完整性
            if not check_trade_dates(trade_dates,validate):
                raise ValueError("行情日期校验失败")

            # 7. 发布数据
            ids = stock_daily_publish.submit(validate).result()

            if len(ids) != len(validate):
                raise RuntimeError("发布数量不一致")

            # 8. 保存检查点
            save_checkpoint.submit(generateKey(task),{
                "start_date": task.params["start_date"],
                "end_date": task.params["end_date"]
            }).result()

            print(f"任务完成: {task.task_id}, 发布 {len(ids)} 条")

        except Exception as exc:
            print(f"任务失败: {task.task_id}, 原因: {exc}")
            continue


@flow(name="bao-stock-daily-scheduler")
def stock_daily_scheduler():
    tasks = generate_tasks()
    stock_daily_flow(tasks=tasks[:10])


if __name__ == "__main__":
    stock_daily_scheduler.serve(
        name="stock-daily-local",
        schedules=[
            Cron(
                "*/5 * * * *",
                timezone="Asia/Shanghai"
            )
        ],
        global_limit=ConcurrencyLimitConfig(
            limit=1,
            collision_strategy=ConcurrencyLimitStrategy.CANCEL_NEW
        )
    )