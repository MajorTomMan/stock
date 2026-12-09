from abc import ABC, abstractmethod
from typing import TypeVar

from ingestion.src.model.k_line_bar import KLineBar

T = TypeVar("T", bound=KLineBar)


class StockSource(ABC):

    @abstractmethod
    def fetch_k_line(self, code: str, target_class: type[T], frequency: str,
                     start_date: str, end_date: str) -> list[T]:
        raise NotImplementedError
