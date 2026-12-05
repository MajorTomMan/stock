from collections.abc import Sequence

from ingestion.src.model.envelope import Envelope
from ingestion.src.publisher.message_publisher import MessagePublisher
from ingestion.src.utils.redis_util import RedisUtil


class RedisStreamPublisher(MessagePublisher):
    """把信封批量发布到 Redis Stream,每条消息只有一个字段 data(JSON 字符串)。"""

    def __init__(self, stream_name: str, redis_client: RedisUtil | None = None):
        self.stream_name = stream_name
        self.redis_client = redis_client or RedisUtil()

    async def publish(self, envelopes: Sequence[Envelope]) -> list[str]:
        items = [envelope.to_json() for envelope in envelopes]
        return await self.redis_client.stream_add_many(self.stream_name, items)

    async def close(self):
        await self.redis_client.close()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.close()
