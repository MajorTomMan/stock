"""Small BaoStock → preview Prefect example (run as a module)."""


import asyncio
from datetime import date, timedelta
import json

from prefect import flow, task
from prefect.schedules import Cron

from ingestion.src.model.daily_bar import DailyBar
from ingestion.src.pulisher.impl.redis_stream_publisher import RedisStreamPublisher
from ingestion.src.handler.handler_factory import HandlerFactory
from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.bao.model.stock_basic import BaoStockBasic
from ingestion.src.source.stock_source_factory import StockSourceFactory

from ingestion.src.constant.redis import RedisStream
from ingestion.src.task.stock_task import StockTask
from ingestion.src.task.task_generator import TaskGenerator
from ingestion.src.utils.redis_util import RedisUtil



def generateKey(task:StockTask):
    return f"stock:checkpoint:{task.source}:{task.dataset}:{task.params["code"]}:{task.params.get("adjust_flag", 3)}"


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
async def save_checkpoint(key: str, checkpoint: dict) -> None:
    if not key:
        raise ValueError("业务键不能为空")

    async with RedisUtil() as redis:
        await redis.set(
            key,
            json.dumps(checkpoint, ensure_ascii=False)
        )



def check_checkpoint(task: StockTask) -> bool:
    key = generateKey(task)
    cached_checkpoint = load_checkpoint.submit(key).result()

    if cached_checkpoint:
        print(f"{task.params['code']}的检查点为:{cached_checkpoint}")

        task.params.update(
            calculate_date_range(cached_checkpoint)
        )
    else:
        print(f"{task.params['code']}的检查点为空")

    if task.params["start_date"] > task.params["end_date"]:
        print(f"{task.params['code']}无需更新")
        return False

    return True


@task
def generate_tasks() -> list[StockTask]:
    bao = BaoStock()
    stocks = bao.fetch_stock_basic()
    if not stocks:
        print("No basic info found.")
        return []
    tasks = []
    for stock in stocks:
        if stock.security_type == 1 and stock.status == 1:
            tasks.append(stock)
    if tasks:
        return TaskGenerator.generate_daily_tasks(tasks, "2023-01-01", "2023-12-31")
    else:
        print("No valid stocks found.")
        return []
    
@flow(name="bao-stock-daily-scheduler")
def stock_daily_scheduler():
    tasks = generate_tasks()
    stock_daily_flow(tasks=tasks[:10])


@task(retries=3, retry_delay_seconds=[30, 60, 120])
def fetch_daily(task:StockTask):
    factory = StockSourceFactory()
    params = task.params
    if params:
        source = task.source
        code = params.get("code")
        start_date = params.get("start_date")
        end_date = params.get("end_date")
        instance = factory.get(source=source)
        results = instance.fetch_daily(code=code,start_date=start_date,end_date=end_date)
        return results
@task
def deduplicate_daily(source:str,bars:list[BaoDailyBar]):    
    handler = HandlerFactory.get(source=source,handler_type="deduplicate")
    result = handler.deduplicate(bars)
    print("去重前:", len(bars))
    print("去重后:", len(result))
    return result

@task
def validate_daily(source:str,bars:list[BaoDailyBar]):
    valid_bars = []
    handler = HandlerFactory.get(source=source,handler_type="validate")

    for bar in bars:
        try:
            handler.validate(bar)
            valid_bars.append(bar)
        except ValueError as e:
            print(f"校验失败: {e}")
    print("校验前:", len(bars))
    print("校验后:", len(valid_bars))
    return valid_bars

@task
def preview_daily(bars):
    print(f"Fetched {len(bars)} daily bars.")
    for bar in bars[:5]:
        #print(bar)
        pass


@task
async def stock_daily_publish(data:list):
    if not isinstance(data,list):
        raise TypeError("只接受List格式")
    publisher = RedisStreamPublisher(stream_name=RedisStream.Name)
    temp = []
    for d in data:
        temp.append(DailyBar.to_dict(d))
    return await publisher.publish(temp)

@flow(name="bao-stock-daily")
def stock_daily_flow(tasks: list[StockTask]):
    for task in tasks:
        try:
            source = task.source

            if not check_checkpoint(task):
                continue

            data = fetch_daily.submit(task=task).result()
            deduplicate = deduplicate_daily.submit(source,data).result()
            validate = validate_daily.submit(source,deduplicate).result()

            if not validate:
                print("没有可发布的数据")
                continue

            if len(validate) != len(deduplicate):
                raise ValueError("存在校验失败的数据")

            ids = stock_daily_publish.submit(validate).result()

            if len(ids) != len(validate):
                raise RuntimeError("发布数量不一致")

            save_checkpoint.submit(generateKey(task), {
                "start_date": task.params["start_date"],
                "end_date": task.params["end_date"],
            }).result()

            print(f"任务完成: {task.task_id}, 发布 {len(ids)} 条")

        except Exception as exc:
            print(f"任务失败: {task.task_id}, 原因: {exc}")
            continue




def calculate_date_range(
    checkpoint: dict,
    interval_days: int = 90
) -> dict:

    start_date = (
        date.fromisoformat(checkpoint["end_date"])
        + timedelta(days=1)
    )

    end_date = min(
        start_date + timedelta(days=interval_days - 1),
        date.today()
    )

    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }








if __name__ == "__main__":
    stock_daily_scheduler.serve(
        name="stock-daily-local",
        schedules=[
            Cron(
                "*/5 * * * *",
                timezone="Asia/Shanghai"
            )
        ],
        global_limit=1,
    )
