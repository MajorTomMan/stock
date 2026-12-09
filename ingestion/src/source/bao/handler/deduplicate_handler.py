


from ingestion.src.handler.handlers.deduplicate_handler import DeduplicateHandler
from ingestion.src.source.bao.model.k_line_bar import BaoKLineBar



class BaoDeduplicateHandler(DeduplicateHandler):
    def __init__(self, config):
        self.config = config
        
    @staticmethod
    def deduplicate(data:list[BaoKLineBar]):
        seen = set()
        unique_bars = []
        for bar in data:
            key = bar.unique_key()
            if key not in seen:
                seen.add(key)
                unique_bars.append(bar)

        return unique_bars
        