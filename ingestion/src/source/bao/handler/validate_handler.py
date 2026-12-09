from datetime import date
from decimal import Decimal

from ingestion.src.constant.dict import VALIDATE_RULE
from ingestion.src.handler.handlers.validate_handler import ValidateHandler
from ingestion.src.model.base_model import BaseModel
from ingestion.src.source.bao.model.daily_bar import BaoDailyBar
from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar
from ingestion.src.source.bao.model.minute_bar import BaoMinuteBar
from ingestion.src.source.bao.model.period_bar import BaoPeriodBar
from ingestion.src.utils.log_util import get_logger

logger = get_logger(__name__)


class BaoValidateHandler(ValidateHandler):

        def __init__(self, config):
                self.config = config
                self.methods ={
                        "required":self.required,
                        "non_negative":self.non_negative,
                        "compare": self.compare
                }
        #校验项目	规则
        #基础字段	股票代码、交易日期不能为空
        #价格	OHLC 不允许负值
        #价格关系	最高价 ≥ 最低价
        #成交量	不允许负数
        #成交金额	不允许负数
        def validate(self,bar:BaoKLineBar):
                
                basic_rules:dict = VALIDATE_RULE[bar.FIELD_SOURCE]["basic"]
                bars_rules:dict = VALIDATE_RULE[bar.FIELD_SOURCE][bar.FIELD_GROUP]
                bar_dict = BaseModel.to_dict(bar)
                for rules in (basic_rules, bars_rules):
                        for rule_key, rule_values in rules.items():
                                bar_value  = bar_dict[rule_key]
                                for rule in rule_values:
                                        if isinstance(rule, dict):
                                                # 用于双参数校验,比如比较参数大小等等
                                                for k,v in rule.items():
                                                        method = self.methods[k]
                                                        try:
                                                                right = bar_dict[v]
                                                                method(bar_value,right)
                                                        except ValueError as e:
                                                                info = f"{rule_key}: {e}"
                                                                logger.error(info)
                                                                raise ValueError(info)
                                        else:
                                                method = self.methods[rule]
                                                try:
                                                        method(bar_value)
                                                except ValueError as e:
                                                        info = f"{rule_key}: {e}"
                                                        logger.error(info)
                                                        raise ValueError(info)

                # 特殊规则单独处理
                if isinstance(bar, BaoDailyBar):
                        if bar.trade_status != 0:
                                if not self.required(bar.volume):
                                        raise ValueError(f"成交量不能为空")
                                if not self.required(bar.amount):
                                        raise ValueError(f"成交额不能为空")

        def required(self,value):
                result = value is not  None
                if not result:
                        raise ValueError(f"不能为空")


        def non_negative(self,value):
                result = value is None or value >= 0
                if not result:
                        raise ValueError(f"不能为负数")

        def compare(self, left, right):
                if left is None or right is None:
                        return

                if left < right:
                        raise ValueError("不能小于比较目标")

