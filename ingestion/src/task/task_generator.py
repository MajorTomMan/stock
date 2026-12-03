from datetime import date

from ingestion.src.model.stock_basic import StockBasic
from ingestion.src.task.stock_task import StockTask


class TaskGenerator:

    @classmethod
    def generate_daily_tasks(
        cls,
        stocks: list[StockBasic],
        start_date: str,
        end_date: str
    ) -> list[StockTask]:

        tasks = []

        for stock in stocks:
            start = date.fromisoformat(start_date)
            end = date.fromisoformat(end_date)

            if stock.ipo_date:
                start = max(start, stock.ipo_date)

            if stock.out_date:
                end = min(end, stock.out_date)

            if start > end:
                continue

            task = StockTask(
                task_id=f"{stock.source}-daily-{stock.code}",
                source=stock.source,
                dataset="daily",
                params={
                    "code": stock.code,
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),    
                    "batch_id": f"{stock.source}-daily-{start.isoformat()}-{end.isoformat()}"
                }
            )
            tasks.append(task)
            
        return tasks