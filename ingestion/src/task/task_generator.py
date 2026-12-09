from datetime import date

from ingestion.src.model.stock_basic import StockBasic
from ingestion.src.task.stock_task import StockTask


class TaskGenerator:

    '''从股票基本信息里,生成该股票的K线抓取任务'''
    @classmethod
    def generate_k_line_tasks(
        cls,
        stocks: list[StockBasic],
        frequency:str,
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
                task_id=f"{stock.source}-kline-{stock.code}-{frequency}",
                source=stock.source,
                dataset="kline",
                params={
                    "code": stock.code,
                    "frequency": frequency,
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat()
                }
            )
            tasks.append(task)
            
        return tasks