from collections.abc import Sequence

from ingestion.src.model.envelope import Envelope
from ingestion.src.publisher.message_publisher import MessagePublisher
from ingestion.src.utils.redis_util import RedisUtil


class RedisStreamPublisher(MessagePublisher):
    """把信封批量发布到 Redis Stream,每条消息只有一个字段 data(JSON 字符串)。"""

    def __init__(self, stream_name: str, redis_client: RedisUtil | None = None):
        self.stream_name = stream_name
        self.redis_client = redis_client or RedisUtil()
    

    @classmethod
    async def publish(cls, stream_name: str, data: list):
        items = []
        try:
            for d in data:
                items.append(d.to_json())
        except:
            raise ValueError("存进Redis的数据需要先转为Json")
        async with RedisUtil() as redis:
            return await redis.stream_add_many(stream_name, items)