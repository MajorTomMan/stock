# Backend · 落库与查询

> 状态:**设计阶段,本目录尚无可运行的服务。** 最后核对:2026-12-03

后端负责:

1. 消费采集端发布到 Redis Stream 的消息,按唯一键幂等落库(契约见 [MESSAGE_CONTRACT.md](../docs/MESSAGE_CONTRACT.md))。
2. 持有 `market.*` 的 schema 与迁移,是其**唯一写入者**。
3. 对照批次结果判定"采齐"。
4. 提供只读行情 API 给前端。
5. M2 起承载模拟交易(见 [java/](java/README.md))。

实现语言**尚未决定**,见 [架构文档 D1](../docs/ARCHITECTURE.md#5-待决事项)。

| 目录 | 状态 |
| --- | --- |
| [python/](python/README.md) | 仅占位(`market_api/__init__.py`),无应用代码 |
| [java/](java/README.md) | 仅 README |

采集端在 [ingestion/](../ingestion/README.md),**不在**本目录。
