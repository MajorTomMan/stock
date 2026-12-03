# Python Backend · 占位

> 状态:**仅占位。** 目前只有 `market_api/__init__.py`,没有 FastAPI 应用、查询代码或依赖的数据库访问层。最后核对:2026-12-03

这里是否承载落库消费者与只读 API,取决于 [架构文档 D1](../../docs/ARCHITECTURE.md#5-待决事项)。

## 前端期望的接口(目标,`[设计中]`)

前端目前按以下接口开发,返回形状以前端 `frontend/src/api.js` 的使用为准:

- `GET /health`
- `GET /api/instruments`
- `GET /api/instruments/{symbol}`
- `GET /api/instruments/{symbol}/daily`
- `GET /api/market/overview`
- `GET /api/quality/daily?date=YYYY-MM-DD`

接口只读,不启动任何采集任务。当前没有鉴权,仅用于本机开发;返回的是数据库中已采集的历史行情,不是实时行情。
