# Ingestion · 采集端

> 状态:开发中,模型与流程仍在调整。最后更新:2026-12-09

从数据源拉取 A 股 K 线和基础信息,去重、校验后发布到 Redis Stream。**采集端不连接数据库**;落库由后端消费者负责(见 [架构文档](../docs/ARCHITECTURE.md))。

当前只支持一个数据源:BaoStock。抓取层支持日、周、月、5/15/30/60 分钟K线，Prefect 调度及 Redis 发布目前仍仅针对日线。不包含实时行情、交易或回测功能。

## 当前进度

- **日线**:已接入定时流程并发布到 Redis。
- **周线、月线、分钟线**:抓取层已支持,尚未接入流程。
- **证券基础信息**:`workflow/basic_flow.py` 已有,尚未接入调度。
- **交易日历**:仅采集端内部使用(缓存到 Redis),尚未发布。

阶段目标见 [IMPLEMENTATION_PLAN.md](../docs/IMPLEMENTATION_PLAN.md)。

## 运行

在**仓库根目录**执行(导入路径为 `ingestion.src.*`):

```bash
python -m pip install -r ingestion/requirements.txt
python -m ingestion.src.workflow.daily_scheduler     # 按 cron 定时运行
python -m ingestion.deploy.local_daily               # 单只股票的本地调试入口
python -m unittest discover -s ingestion/tests/unit -t . -v
python -m unittest discover -s ingestion/tests/contract -t . -v
python -m ingestion.scripts.probe_bao_k_line       # 日、周、月、分钟线手工联调
```

依赖:Python 3.11 及以上;可访问的 Redis。连接参数来自环境变量 `REDIS_HOST`(默认 `localhost`)、`REDIS_PORT`(默认 `16379`)、`REDIS_USERNAME`、`REDIS_PASSWORD`(**必填**)、`REDIS_DB`(默认 `0`),见 `src/utils/redis_util.py` 与 `.env.example`。

## 流程

调度器 `stock_daily_scheduler` 按配置的 cron 触发,生成任务后交给 `stock_daily_flow`。对每只股票依次:

1. **检查点**:读取 `stock:checkpoint:{source}:{dataset}:{code}:{adjust_flag}`,算出本次要采集的日期窗口。无检查点时用配置的起止日期;有检查点时从 `end_date + 1` 开始,窗口长度为 `interval_days`,上限为"今天 − `data_delay_days`"。窗口为空则跳过。
2. **交易日**:通过交易日历服务取窗口内的应有交易日。窗口内没有交易日则跳过。
3. **拉取**:调用数据源拉取 K 线(目前流程里只用日线),失败按配置重试。
4. **去重**:按 `(source, code, trade_date, adjust_flag)` 去重。
5. **校验**:见下。任何一条校验失败,整只股票的任务失败。
6. **日期核对**:实际交易日必须与应有交易日完全一致,缺少或多出都算失败。
7. **发布**:批量写入 Redis Stream `stock:daily`,发布条数必须等于待发布条数。
8. **推进检查点**:全部成功后才写检查点。

单只股票失败不会中断其他股票;所有股票处理完后,如有失败任务,流程整体以异常结束并列出失败任务。

### 校验规则

代码与交易日期非空;开高低收非空且不为负;最高价不低于最低价;成交量、成交额不为负;**非停牌日**(`trade_status != 0`)的成交量与成交额非空。

### 检查点语义

检查点表示"**已发布**到哪个日期",**不表示已落库**。发布中途失败时检查点不推进,重试会重发已发布的部分,因此消费端必须按唯一键幂等写入。

## 目录

| 路径 | 作用 |
| --- | --- |
| `src/workflow/` | Prefect 流程:`daily_scheduler.py`(调度入口)、`daily_flow.py`(单批流程)、`daily_tasks.py`(拉取、去重、校验、发布、检查点任务)、`basic_flow.py`(证券基础信息) |
| `src/task/` | 任务模型与任务生成(按证券的上市、退市日期裁剪日期区间) |
| `src/source/` | 数据源抽象与工厂;`bao/` 为 BaoStock 实现,含日/周/月/分钟 K 线与基础信息的数据模型、去重与校验处理器 |
| `src/handler/` | 处理器抽象与工厂 |
| `src/services/trade_calendar_service.py` | 交易日历(来自 BaoStock,按年缓存到 Redis) |
| `src/publisher/` | 消息发布抽象与 Redis Stream 实现(批量发布 `Envelope`) |
| `src/model/` | 公共数据模型(`BaseModel`、`KLineBar`、`StockBasic`、`Envelope`) |
| `src/utils/`、`src/constant/` | Redis 封装、日志、常量 |
| `src/config.py` | 加载并校验 `config.toml` |
| `deploy/local_daily.py` | 本地调试入口 |
| `tests/unit/` | 离线单元测试 |
| `tests/contract/` | 消息契约测试 |
| `tests/integration/` | Redis/数据库集成测试(待补充) |
| `scripts/` | 手工运行的联调与演示脚本,可能访问真实服务 |

## 配置

首次运行前,将 `ingestion/.env.example` 复制为 `ingestion/.env`,填写真实 Redis 密码。采集包导入时统一加载该文件,不依赖当前工作目录;外部环境变量优先于 `.env`。不要提交真实 `.env`。

[`config.toml`](config.toml) 在进程导入时加载,**修改后需重启**。

| 配置项 | 含义 |
| --- | --- |
| `collection.start_date` / `end_date` | 首次采集区间。有检查点后按检查点推进 |
| `collection.interval_days` | 单次采集窗口的天数 |
| `collection.task_limit` | 每轮最多处理的股票数,`0` 为不限制 |
| `collection.data_delay_days` | 最新可采日期 = 今天 − N 天 |
| `scheduler.name` / `cron` / `timezone` | 调度名称、cron 表达式、时区 |
| `scheduler.concurrency_limit` | 并发上限 |
| `calendar.cache_days` | 交易日历在 Redis 的缓存天数 |
| `retry.times` / `retry.delays` | 重试次数与每次间隔秒数,两者长度必须一致 |
| `logging.level` | 日志级别 |

当前仓库里的值是**调试配置**(cron 每 5 分钟、`task_limit = 10`、`end_date` 为 2023 年底),上线前需改为正式值。

## 发布的消息

向 `stock:daily` 发布契约 v1 的 `daily_bar` 消息(信封 + 载荷,`code` 拆为 `exchange` 与 `symbol`,见 [消息契约](../docs/MESSAGE_CONTRACT.md))。每条消息只有一个字段 `data`,值为 JSON 字符串;Decimal 与日期序列化为字符串,缺失值为 `null`。Schema 见 `docs/contracts/daily_bar.v1.schema.json`,契约测试见 `tests/contract/`。

证券基础信息发布到 `stock-basic-data`(开发中),字段名和流名与契约尚未对齐,见契约第 2 节。

## 已知问题

这些是 `dev` 上真实存在的问题,按重要性排序,阶段目标见 [IMPLEMENTATION_PLAN.md](../docs/IMPLEMENTATION_PLAN.md)。

1. **凭据仍有残留**:PostgreSQL 的账号密码以明文出现在 `docker-compose.yml` 与 `.env.example`;Redis 旧密码虽已从源码移除,但仍在 git 历史中。仓库为公开仓库,须视为已泄露:确认 Redis 密码已轮换,PostgreSQL 密码改为 `${POSTGRES_PASSWORD}` 并轮换。
2. **任务只包含在市股票**,退市证券不会被回填,历史数据有幸存者偏差。
3. **一条校验失败会让整只股票任务失败,检查点不再推进**,没有隔离机制。
4. **每个任务都重新登录 BaoStock**,全市场运行时开销大且脆弱。
5. 检查点读写每次新建 Redis 连接(逻辑正确,全市场运行时开销偏大)。
6. **Redis Stream 没有修剪策略**,消费者落后时内存会持续增长。
7. 交易日历**没有发布**;证券基础信息有发布流程但尚未接入调度,后端目前拿不到。
8. 依赖版本尚未全部固定(`redis` 未指定版本)。
9. `docker-compose.yml` 位于本目录且只含 PostgreSQL,与"采集端不碰数据库"不符(ARCHITECTURE 的 D4)。
