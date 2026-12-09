from datetime import datetime
from zoneinfo import ZoneInfo

from prefect import flow
from prefect.schedules import Cron

from ingestion.src.config import CONFIG

from ingestion.src.workflow.daily_tasks import generate_tasks
from ingestion.src.workflow.daily_flow import stock_daily_flow

from ingestion.src.utils.log_util import get_logger

logger = get_logger(__name__)


@flow(name="stock-daily-scheduler")
def stock_daily_scheduler():
    config = CONFIG["collection"]
    frequencies = ["d","w","m","5","15","30","60"]
    tasks = generate_tasks(frequencies,config["start_date"],config["end_date"])
    limit = config["task_limit"]
    if limit > 0:
        tasks = tasks[:limit]

    # 同一轮运行的所有任务共用一个 batch_id
    now = datetime.now(ZoneInfo(CONFIG["scheduler"]["timezone"]))
    batch_id = f"bao-daily-{now:%Y%m%d-%H%M%S}"
    for item in tasks:
        item.params["batch_id"] = batch_id

    logger.info("本轮采集任务数量: %s",len(tasks))
    stock_daily_flow(tasks=tasks)


if __name__ == "__main__":
    config = CONFIG["scheduler"]

    stock_daily_scheduler.serve(
        name=config["name"],
        schedules=[
            Cron(
                config["cron"],
                timezone=config["timezone"]
            )
        ],
        global_limit=config["concurrency_limit"]
    )
