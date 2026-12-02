from prefect import flow
from prefect.schedules import Cron

from ingestion.src.workflow.daily_tasks import generate_tasks
from ingestion.src.workflow.daily_flow import stock_daily_flow


@flow(name="stock-daily-scheduler")
def stock_daily_scheduler():
    tasks = generate_tasks("2023-01-01","2023-12-31")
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
        global_limit=1
    )