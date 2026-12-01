


from dataclasses import fields
import json

from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.bao.model.stock_basic import BaoStockBasic
from ingestion.src.constant.dict import STOCK_FIELDS
from ingestion.src.model.base_model import BaseModel
from typing import TypeVar, Any

T = TypeVar("T", bound=BaseModel)

class ModelMapper:

    MAPPINGS = {
        BaoDailyBar: STOCK_FIELDS.get("bao").get("daily"),
        BaoStockBasic: STOCK_FIELDS.get("bao").get("stock_basic"),
    }

    # 将符合字段命名的数据转换为模型
    # 将抓取到的数据转换为指定的数据模型
    # 要解决的是,字段不匹配,无法转换为数据模型的问题
    # 步骤:
    # 1. 获取模型的字段列表
    # 2. 遍历抓取到的数据,将数据的字段名与模型的字段名进行匹配,如果匹配成功,则将数据的值赋值

    @classmethod
    def convert(cls, model: type[T], data: dict[str, Any]) -> T:
        mapping = cls.MAPPINGS.get(model)
        target = {}
        if mapping:
            for field in fields(model):
                if field.name in data:
                    value = data[field.name]
                    target[field.name] = value
                else:
                    # 这代表抓取到的数据字段名和数据模型不匹配
                    # 应该尝试从字段映射表里获取正确的映射
                    mapping_key =  mapping.get(field.name)
                    if mapping_key:
                        if mapping_key in data:
                            value = data[mapping_key]
                            target[field.name] = value
        else:
            raise ValueError(f"No mapping found for model {model}")
        instance = model.from_dict(target)
        print(f"Converted data to model {model.__name__}: {instance}")
        print(f"Model_instance: {instance}")
        return instance
    @classmethod
    def convert_list(cls, model: type[T], data: list[dict[str, Any]]) -> list[T]:
        temps = []
        for item in data:
            temps.append(cls.convert(model,item))
        print(temps)
        return temps





if  __name__ == "__main__":
    data  = "{\"trade_date\": \"2023-01-03\", \"code\": \"sh.600000\", \"source\": \"bao\", \"open\": \"7.2700\", \"high\": \"7.2800\", \"low\": \"7.1700\", \"close\": \"7.2300\", \"pre_close\": \"7.2800\", \"volume\": 25892521, \"amount\": \"187094064.4100\", \"pct_change\": \"-0.686800\", \"turnover_rate\": \"0.088200\", \"adjust_flag\": 3, \"trade_status\": 1, \"is_st\": false, \"pe_ttm\": \"4.086661\", \"pb_mrq\": \"0.366316\", \"ps_ttm\": \"1.110045\", \"pcf_ncf_ttm\": \"-1.940724\"}"
    stock_basic_data = {'code': 'sh.000001', 'code_name': '上证综合指数', 'ipoDate': '1991-07-15', 'outDate': '', 'type': '2', 'status': '1'}
    ModelMapper.convert(BaoDailyBar, json.loads(data))
    ModelMapper.convert(BaoStockBasic, stock_basic_data)
