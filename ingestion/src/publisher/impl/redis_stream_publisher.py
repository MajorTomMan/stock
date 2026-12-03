


from typing import Sequence

from ingestion.src.utils.redis_util import RedisUtil
from ingestion.src.publisher.message_publisher import MessagePublisher
import json
from ingestion.src.publisher.message_publisher import Envelope
from ingestion.src.utils.log_util import get_logger

logger = get_logger(__name__)

class RedisStreamPublisher(MessagePublisher):
    def __init__(self, stream_name):
        self.stream_name = stream_name
        self.redis_client = RedisUtil()
    async def publish(self, envelopes: Sequence[Envelope]) -> list[str]:
        # 将消息发布到 Redis Stream
        if  not isinstance(envelopes,list):
            raise TypeError("发布数据必须是列表形式")
        messages_ids = []
        msgs = self.transform(envelopes)
        for msg in msgs:
            msg_id = await self.redis_client.stream_add(stream=self.stream_name,fields=msg)
            messages_ids.append(msg_id)
        return messages_ids
    
    def transform(self,messages:list):
        temps = []
        for msg in messages:
            if isinstance(msg,str):
                try:
                    result = json.loads(msg)
                    temps.append(result)
                except:
                    raise ValueError("数据必须是Json格式")
            else:
                temps.append(msg)
        return temps


    async def stream_add_many(self, stream: str, items: Sequence[str]) -> list[str]:
        return await self.redis_client.stream_add_many(stream=stream, items=items)

    async def close(self):
        await self.redis_client.close()

    async def __aenter__(self):
        return self

    async def __aexit__(self,exc_type,exc,tb):
        await self.close()
