# Stock · A 股研究与模拟交易平台

长期目标:通过真实 A 股数据建立研究、回测和模拟交易网站。**当前处于 M1:可靠的行情数据平台。** 还没有模拟交易、实盘交易或实时行情。

> 状态:本文只描述 `dev` 分支上**可验证**的现状,未实现的部分明确标注。最后核对:2026-12-03

## 现状一览

| 模块 | 技术 | 状态 |
| --- | --- | --- |
| [ingestion/](ingestion/README.md) | Python、Prefect、BaoStock、Redis | K 线与证券基础信息采集开发中;**不连接数据库** |
| 消息通道 | Redis Stream | 已有 `stock:daily` 与证券基础信息流;契约为草案 |
| 后端消费者(落库) | 待定 | 未实现 |
| [backend/python/](backend/python/README.md) | FastAPI | 仅占位,尚无应用代码 |
| [backend/java/](backend/java/README.md) | Spring Boot | 仅 README |
| [frontend/](frontend/README.md) | Vue 3 + Vite | 界面已有;所依赖的 API 尚未实现 |

## 数据流

```text
数据源(BaoStock …) → ingestion/ → Redis Stream → 后端消费者 → PostgreSQL → 后端 API → frontend/
                      只发布消息,   传输通道       唯一写入者
                      不碰数据库
```

采集端只发布消息,后端负责落库。边界与待决事项见 [架构文档](docs/ARCHITECTURE.md)。

## 代码结构

```text
stock/
├── ingestion/        # Python:数据采集、去重、校验、发布到 Redis Stream
├── backend/
│   ├── python/       # FastAPI 占位
│   └── java/         # Spring Boot 预留(M2 起)
├── frontend/         # Vue 3 + Vite
└── docs/             # 架构、消息契约、路线图、采集开发计划
```

## 本地运行(采集端)

前置条件:Python 3.11 及以上(代码使用了 `tomllib` 与 `typing.Self`);一个可访问的 Redis,默认地址为 `localhost:16379`(见 `ingestion/src/utils/redis_util.py`)。

在仓库根目录执行:

```bash
python -m pip install -r ingestion/requirements.txt
python -m ingestion.src.workflow.daily_scheduler
```

首次运行前,将 `ingestion/.env.example` 复制为 `ingestion/.env`,填写 Redis 密码。

调度与采集参数在 [`ingestion/config.toml`](ingestion/config.toml)。详细说明与已知问题见 [ingestion/README.md](ingestion/README.md)。

单只股票的本地调试入口:`python -m ingestion.deploy.local_daily`。

## 前端

```bash
cd frontend
npm install
npm run dev
```

前端依赖的后端 API 尚未实现,目前页面会显示空状态。

## 文档

- [架构、边界与待决事项](docs/ARCHITECTURE.md)
- [消息契约(采集端 ⇄ 后端)](docs/MESSAGE_CONTRACT.md)
- [长期规划 M1–M4](docs/ROADMAP.md)
- [分阶段目标与收尾标准](docs/IMPLEMENTATION_PLAN.md)
- [采集端 README](ingestion/README.md)

## 注意

- 本地 PostgreSQL 数据位于命名卷 `backend_postgres18_data`。**不要**执行 `docker compose down -v`、`docker volume prune`、`git clean -fdx`。详见架构文档第 6 节。
- 凭据不得写入代码或提交到仓库。已知问题清单见 ingestion/README.md。
