


from dataclasses import fields

from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.bao.model.stock_basic import BaoStockBasic
from ingestion.src.constant.models import *



from typing import TypeVar, Any

T = TypeVar("T")

class ModelMapper:

    MAPPINGS = {
        BaoDailyBar: bao["daily"],
        BaoStockBasic: bao["stock_basic"],
    }

    @classmethod
    def convert(cls, model: type[T], data: dict[str, Any]) -> T:
        mapping = cls.MAPPINGS.get(model)
        if mapping:
            for field in fields(model):
                 print(field.name, field.type)

    @classmethod
    def convert_list(cls, model: type[T], data: dict[str, Any]) -> T:
        temps = []
        for item in data:
            temps.append(cls.convert(model,item))
        return temps





if  __name__ == "__main__":
    ModelMapper.convert(BaoStockBasic, {})
    ModelMapper.convert(BaoDailyBar, {})
    