from pandas import DataFrame
from prefect import flow, task

from ingestion.src.source.bao.bao_stock import BaoStock
from ingestion.src.source.bao.model.stock_basic import BaoStockBasic
from ingestion.src.task.task_generator import TaskGenerator

bao = BaoStock()

def get_all_stock_with_basic(code:str = None):
    return bao.fetch_stock_basic(code)


@flow(name="test-stock-list")
def main():
        stocks:list[BaoStockBasic] = get_all_stock_with_basic()
        result = []
        tasks = []
        if stocks:
             for stock in stocks:
                code = stock.code
                if code:
                    print(f"Stock code: {code}, Basic info: {stock}")
                    if stock.security_type == 1 and stock.status == 1:
                        result.append(stock)             
        else:
            print("No basic info found.")


        if result:
            tasks = TaskGenerator.generate_daily_tasks(result, "2023-01-01", "2023-12-31")
            print(f"Generated {len(tasks)} tasks.")

        print(len(result))
        print(len(tasks))
if __name__ == "__main__":
    main()