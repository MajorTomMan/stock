from abc import ABC, abstractmethod
from collections.abc import Sequence

from ingestion.src.model.base_model import BaseModel
from ingestion.src.model.daily_bar import DailyBar

class StockSource(ABC):

    def fetch_k_line(self, code,target_class:type[BaseModel], frequency, start_date, end_date):
        pass