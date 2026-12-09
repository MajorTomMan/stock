from prefect import task

from ingestion.src.config import CONFIG

from ingestion.src.constant.redis import RedisStream
from ingestion.src.handler.handler_factory import HandlerFactory
from ingestion.src.publisher.impl.redis_stream_publisher import RedisStreamPublisher
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.stock_model_factory import StockModelFactory
from ingestion.src.source.stock_source_factory import StockSourceFactory
from ingestion.src.task.stock_task import StockTask
import json

from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.task.task_generator import TaskGenerator
from ingestion.src.utils.redis_util import RedisUtil

from ingestion.src.utils.log_util import get_logger
from ingestion.src.model.envelope import Envelope
logger = get_logger(__name__)

@task(retries=CONFIG["retry"]["times"], retry_delay_seconds=CONFIG["retry"]["delays"])
def fetch_daily(task:StockTask):
    source_factory = StockSourceFactory()
    model_factory = StockModelFactory()
    params = task.params
    if params:
        source = task.source
        code = params.get("code")
        start_date = params.get("start_date")
        end_date = params.get("end_date")
        frequency = params.get("frequency")
        instance = source_factory.get(source=source)
        model = model_factory.get(source,frequency)
        results = instance.fetch_k_line(code=code,target_class=model,frequency=frequency,start_date=start_date,end_date=end_date)
        return results
@task
def deduplicate_daily(source:str,bars:list[BaoDailyBar]):
    handler = HandlerFactory.get(source=source,handler_type="deduplicate")
    result = handler.deduplicate(bars)
    logger.info("去重前: %s",len(bars))
    logger.info("去重后: %s",len(result))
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
            logger.warning("校验失败: %s",e)
    logger.info("校验前: %s",len(bars))
    logger.info("校验后: %s",len(valid_bars))
    return valid_bars



@task
async def stock_daily_publish(bars, batch_id):
    if not isinstance(bars, list):
        raise TypeError("只接受List格式")
    envelopes = [
        Envelope(type="daily_bar", source=bar.source, batch_id=batch_id, payload=bar.to_payload())
        for bar in bars
    ]
    return await RedisStreamPublisher.publish(RedisStream.Name, envelopes)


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


@task
def generate_tasks(frequencies:list[str],start_date: str,end_date: str) -> list[StockTask]:
    bao = BaoStock()
    stocks = bao.fetch_stock_basic()
    result = []
    frequency_tasks = []
    for stock in stocks:
        if stock.security_type == 1 and stock.status == 1:
            result.append(stock)

    for frequency in frequencies:
        tasks = TaskGenerator.generate_k_line_tasks(stocks=result,frequency=frequency,start_date=start_date,end_date=end_date)
        frequency_tasks.extend(tasks)
    return frequency_tasks