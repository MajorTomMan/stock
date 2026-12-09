



from ingestion.src.model.k_line_bar import KLineBar


class DeduplicateHandler:
    def __init__(self, config):
        self.config = config
    # 去重依赖如下几个字段来实现去重
    # (source, code, trade_date, adjust_flag)
    @staticmethod
    def deduplicate(data:list[KLineBar]):
        pass
