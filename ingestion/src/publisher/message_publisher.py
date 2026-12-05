from abc import ABC, abstractmethod
from collections.abc import Sequence

from ingestion.src.model.envelope import Envelope


class MessagePublisher(ABC):
    """消息发布器抽象接口。"""

    @abstractmethod
    async def publish(self, envelopes: Sequence[Envelope]) -> list[str]:
        """发布一批消息。

        Args:
            envelopes: 已完成去重、校验并包装好信封的消息。

        Returns:
            每条消息发布成功后的消息 ID,顺序与入参一致。

        Raises:
            Exception: 发布失败时抛出异常。
        """
