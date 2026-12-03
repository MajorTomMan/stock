# M1 分阶段实施计划

> 状态:实施计划(尚未开始执行)。每条任务都落到具体文件、函数或表结构,验收项可以直接转成 issue。
> 适用分支:`dev` · 最后核对:2026-12-03
> 配套文档:[架构](ARCHITECTURE.md) · [消息契约](MESSAGE_CONTRACT.md) · [路线图](ROADMAP.md) · [采集端阶段](INGESTION_DEVELOPMENT.md)

## 0. 总览

### 0.1 阶段与依赖

| 阶段 | 目标 | 主要产出 | 依赖 | 粗估* |
| --- | --- | --- | --- | --- |
| **P0** 安全与地基 | 消除凭据泄露,代码可安装、可测试 | 环境变量化的 Redis 配置、带 Redis 的 compose、`pyproject.toml`、测试分层 | 无 | 0.5–1 天 |
| **P1** 契约落地 | 日线消息变成 v1,发布层可靠 | 信封、`exchange`+`symbol`、JSON Schema、批量发布 | P0 | 2–3 天 |
| **P2** 采集端补齐 | 发布四类消息,失败可隔离,含退市股 | 主数据/日历/批次结果发布、检查点决策函数、BaoStock 会话复用 | P1 | 4–6 天 |
| **P3** 后端消费者 | 幂等落库、判定采齐 | PG schema、消费者、覆盖率计算、最小查询 API | P1(契约)。可与 P2 并行 | 5–8 天 |
| **P4** 历史回填 | 全市场历史日线入库并验证覆盖率 | 回填配置、背压、覆盖率报告 | P2 + P3 | 3–5 天(多为等待) |
| **P5** 复权因子与公司行为 | 能从不复权价算出复权价 | 两类新消息、后端表与校验 | P3(P4 可并行) | 3–4 天 |
| **P6** 自动日更与监控 | 无人值守运行 | 正式调度、告警、运维手册、5 个交易日观察 | P4(P5 可并行) | 2–3 天 + 观察期 |

\* 单人全职粗估,不含 P4 回填运行时间;合计约 6 周。仅用于排序,不是承诺。

```text
P0 ──▶ P1 ──┬──▶ P2 ──┐
            │         ├──▶ P4 ──▶ P6
            └──▶ P3 ──┤
                      └──▶ P5 ──┘
```

**关键点**:P1 把契约定稿后,采集端(P2)与后端(P3)可以并行开发,两边只靠契约和样例对接。

### 0.2 D1(后端语言)影响范围

D1 尚未决定。它**只影响 P3、P5 的后端实现细节**(3.7 节给出两种实现的对照),P0–P2、P4、P6 的采集端部分与它无关。P3 的表结构、消费算法、SQL 都按语言无关的方式写。

### 0.3 测试分层

现状:`ingestion/tests/` 里我看过的 `test_publish.py`、`test_checkpoint.py` 是依赖真实 BaoStock 与 Redis 的联调脚本(直接起 Prefect 流程),不能当作自动化测试。计划按下表分层:

| 层 | 位置 | 依赖 | 何时跑 |
| --- | --- | --- | --- |
| 单元 | `ingestion/tests/unit/` | 无网络、无 Redis | 每次提交 |
| 契约 | `ingestion/tests/contract/` | 无网络;用 `docs/contracts/*.schema.json` 校验真实代码生成的消息 | 每次提交 |
| 集成 | `ingestion/tests/integration/`、后端集成测试 | Redis(及 PG)容器 | 合并前 |
| 故障注入 | 同上 | 容器 + 手工/脚本杀进程 | 每个阶段验收时 |
| 联调脚本 | `ingestion/scripts/`(原 `tests/` 中的演示脚本迁入) | 真实 BaoStock | 手工 |

写法:继续用 `unittest`,新增依赖只有 `jsonschema`。**把纯逻辑从 Prefect 任务里抽成普通函数**再测试,Prefect 任务保持薄薄一层——这是本计划里多处改动的共同前提。

### 0.4 环境变量清单

| 变量 | 使用方 | 默认 | 说明 |
| --- | --- | --- | --- |
| `REDIS_HOST` | 采集端、后端 | `localhost` | |
| `REDIS_PORT` | 采集端、后端 | `16379` | 沿用现有默认值 |
| `REDIS_PASSWORD` | 采集端、后端 | 无(必填) | 不再有代码内默认值 |
| `REDIS_DB` | 采集端、后端 | `0` | |
| `DATABASE_URL` | 后端 | 无(必填) | 采集端**不使用** |
| `INGESTION_CONFIG` | 采集端 | `ingestion/config.toml` | P4 起用于切换 backfill 配置 |

---

## P0 安全与地基

**目标**:凭据不再出现在代码里;干净环境能安装并跑通单元测试;本地编排里有 Redis。

### 任务

**0.1 Redis 凭据环境变量化并轮换**

- 改 `ingestion/src/utils/redis_util.py`:`RedisUtil.__init__` 的 `host/port/username/password/db` 默认值改为读环境变量(见 0.4),**删除硬编码密码**。`password` 缺失时抛出明确错误,不静默用空密码。
- 改 `ingestion/src/pulisher/impl/redis_stream_publisher.py`:`RedisUtil(password="...")` 这一处同样删除,直接 `RedisUtil()`。
- 更新 `ingestion/.env.example`,加入 `REDIS_*` 变量(只放占位值)。
- **轮换**:仓库是公开的,历史里的密码视为已泄露。先在 Redis 侧改密码,再改代码。是否用 `git filter-repo` 清理历史可以另议;轮换才是真正的修复,清理历史只是减少暴露。
- PostgreSQL 的账号密码同理(`docker-compose.yml`、`.env.example`、README 中有),在 compose 里改为 `${POSTGRES_PASSWORD}`。

**0.2 本地编排加入 Redis,端口只绑回环**

```yaml
# docker-compose.yml(位置见 ARCHITECTURE 的 D4;迁移时保持 name: backend 与命名卷不变)
name: backend
services:
  redis:
    image: redis:7
    command: ["redis-server", "--appendonly", "yes", "--requirepass", "${REDIS_PASSWORD}"]
    ports: ["127.0.0.1:16379:6379"]
    volumes: ["redis_data:/data"]
  postgres:
    # 保持现有配置,但端口改为只绑回环
    ports: ["127.0.0.1:10007:5432"]
volumes:
  redis_data:
  postgres18_data:
```

**0.3 可安装**

`ingestion/pyproject.toml` 现在是空文件,代码靠"在仓库根目录运行"才能导入 `ingestion.src.*`。建议在**仓库根目录**放 `pyproject.toml`:

```toml
[project]
name = "stock"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["baostock==0.9.3", "pandas==2.2.2", "prefect==3.9.0", "redis", "jsonschema"]

[tool.setuptools.packages.find]
include = ["ingestion*"]
```

之后 `pip install -e .` 即可在任意目录 `import ingestion.src...`。根目录 `requirements.txt` 可保留或删除,二选一,避免两处依赖清单。

**0.4 目录拼写**

`ingestion/src/pulisher/` → `ingestion/src/publisher/`(`git mv`)。先用下面命令列出所有引用点再替换:

```bash
grep -rn "pulisher" ingestion/ docs/ README.md
```

至少涉及 `workflow/daily_tasks.py`、`tests/test_publish.py`、`tests/test_checkpoint.py` 和文档。

**0.5 测试目录整理**

- 建 `ingestion/tests/unit/`、`contract/`、`integration/`,各放 `__init__.py`。
- 把依赖真实 BaoStock/Redis 的演示脚本(如 `test_publish.py`、`test_checkpoint.py`)移到 `ingestion/scripts/`,改名去掉 `test_` 前缀,避免被测试发现机制误跑。
- README 里的测试命令改为 `python -m unittest discover -s ingestion/tests/unit -t .`(以实际目录结构为准)。

**0.6 记录决策**

在 `docs/adr/` 下为 D1、D2、D4 各写一页,内容只需:背景、选项、结论、日期。D1 结论出来后再更新 P3、P5 的实现细节。

### 验收

- [ ] 全仓库搜索不到明文凭据:`grep -rniE "password\s*[=:]\s*['\"]?[^$\s{]" ingestion/ backend/` 与 `grep -rn "postgresql://.*:.*@" .` 均无真实凭据命中(只允许 `${...}` 占位符)
- [ ] 旧密码已在 Redis 与 PG 上失效
- [ ] 干净 clone → 设置环境变量 → `pip install -e .` → 单元测试通过
- [ ] `docker compose up -d` 后 Redis 需要密码才能连,端口只监听 `127.0.0.1`

---

## P1 契约落地到采集端

**目标**:`stock:daily` 上的消息完全符合契约 v1;发布层改为批量、复用连接;契约有机器可校验的 Schema。

### 任务

**1.1 JSON Schema**

新建 `docs/contracts/`,放 `daily_bar.v1.schema.json`(整条消息的信封加载荷),以及后续的 `stock_basic`、`trade_calendar`、`batch_result` 的 Schema。日线示例:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "daily_bar.v1",
  "type": "object",
  "required": ["schema_version", "type", "source", "batch_id", "published_at", "payload"],
  "properties": {
    "schema_version": {"const": 1},
    "type": {"const": "daily_bar"},
    "source": {"type": "string", "minLength": 1},
    "batch_id": {"type": "string", "minLength": 1},
    "published_at": {"type": "string", "format": "date-time"},
    "payload": {
      "type": "object",
      "required": ["exchange", "symbol", "trade_date", "adjust_flag", "open", "high", "low", "close"],
      "additionalProperties": false,
      "properties": {
        "exchange": {"enum": ["SSE", "SZSE"]},
        "symbol": {"type": "string", "pattern": "^[0-9]{6}$"},
        "trade_date": {"type": "string", "pattern": "^\\d{4}-\\d{2}-\\d{2}$"},
        "adjust_flag": {"enum": [1, 2, 3]},
        "open": {"$ref": "#/$defs/decimal"},
        "high": {"$ref": "#/$defs/decimal"},
        "low": {"$ref": "#/$defs/decimal"},
        "close": {"$ref": "#/$defs/decimal"},
        "pre_close": {"$ref": "#/$defs/decimalOrNull"},
        "volume": {"type": ["integer", "null"], "minimum": 0},
        "amount": {"$ref": "#/$defs/decimalOrNull"},
        "pct_change": {"$ref": "#/$defs/decimalOrNull"},
        "turnover_rate": {"$ref": "#/$defs/decimalOrNull"},
        "trade_status": {"enum": [0, 1, null]},
        "is_st": {"type": ["boolean", "null"]},
        "pe_ttm": {"$ref": "#/$defs/decimalOrNull"},
        "pb_mrq": {"$ref": "#/$defs/decimalOrNull"},
        "ps_ttm": {"$ref": "#/$defs/decimalOrNull"},
        "pcf_ncf_ttm": {"$ref": "#/$defs/decimalOrNull"}
      }
    }
  },
  "$defs": {
    "decimal": {"type": "string", "pattern": "^-?\\d+(\\.\\d+)?$"},
    "decimalOrNull": {"type": ["string", "null"], "pattern": "^-?\\d+(\\.\\d+)?$"}
  }
}
```

`additionalProperties: false` 仅用于采集端自检(抓拼写错误)。**消费者必须忽略未知字段**(契约第 8 节),不得用这份严格版 Schema 做生产校验。

**1.2 信封与严格序列化**

新建 `ingestion/src/model/envelope.py`:

```python
@dataclass(frozen=True, slots=True)
class Envelope:
    type: str
    source: str
    batch_id: str
    published_at: datetime          # 必须带时区
    payload: dict
    schema_version: int = 1

    def to_json(self) -> str:
        body = {"schema_version": self.schema_version, "type": self.type, "source": self.source,
                "batch_id": self.batch_id, "published_at": self.published_at.isoformat(),
                "payload": self.payload}
        return json.dumps(body, default=_encode, ensure_ascii=False)

def _encode(o):
    if isinstance(o, Decimal):
        return format(o, "f")        # 避免 1E+2 这类科学计数法
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(f"契约不允许的类型: {type(o).__name__}")
```

要点:现在的 `RedisUtil.stream_add` 用 `json.dumps(..., default=str)`,任何意外类型都会被悄悄转成字符串,契约问题会被掩盖。改为上面的严格编码,遇到未知类型直接报错。

**1.3 代码拆分**

新建 `ingestion/src/utils/symbol_util.py`:

```python
_EXCHANGES = {"sh": "SSE", "sz": "SZSE"}

def split_code(code: str) -> tuple[str, str]:
    prefix, _, symbol = code.partition(".")
    exchange = _EXCHANGES.get(prefix.lower())
    if exchange is None or len(symbol) != 6 or not symbol.isdigit():
        raise ValueError(f"无法识别的证券代码: {code!r}")
    return exchange, symbol
```

**1.4 载荷生成**

在 `ingestion/src/model/daily_bar.py` 的 `DailyBar` 上新增方法 `to_payload()`:调用 `split_code(self.code)`,用 `asdict` 的结果去掉 `code` 与 `source`,加入 `exchange`、`symbol`。注意 `BaoDailyBar` 的额外字段(`turnover_rate`、`adjust_flag`、`trade_status`、`is_st`、估值字段)已随 `asdict` 带出,不用单独处理。

**1.5 发布层重构**

- `publisher/message_publisher.py`:接口改为 `async publish(self, envelopes: Sequence[Envelope]) -> list[str]`。
- `utils/redis_util.py`:新增 `stream_add_many(stream, items: Sequence[str]) -> list[str]`,内部用 `pipeline(transaction=False)`,每 500 条执行一次;字段仍是 `{"data": <json>}`。
- `publisher/impl/redis_stream_publisher.py`:持有**一个** `RedisUtil`,提供 `async close()` 和异步上下文管理器;`transform()` 里那段"字符串转 JSON,失败只打 warning 就丢弃"的逻辑删除——静默丢消息是危险的。
- `workflow/daily_tasks.py::stock_daily_publish`:签名改为 `(bars, batch_id)`,构造 `Envelope(type="daily_bar", ...)` 后发布;一个任务内用 `async with` 管理发布器生命周期。
- `workflow/daily_flow.py::stock_daily_flow`:增加参数 `batch_id: str`,透传给发布任务。
- `workflow/daily_scheduler.py`:每轮开始生成 `batch_id = f"{source}-daily-{now:%Y%m%d-%H%M%S}"`,传给流程。

**1.6 样例生成与契约测试**

- 新建 `ingestion/scripts/emit_contract_samples.py`:用真实代码路径(`BaoDailyBar` → `to_payload` → `Envelope`)生成样例,写入 `docs/contracts/samples/`。**样例必须由代码生成,不手写**,否则会和实现漂移。
- 新建 `ingestion/scripts/read_stream.py`:最简消费者,按 `stock:daily` 读取并校验 Schema,用于本阶段验收。

### 测试用例

| 层 | 用例 |
| --- | --- |
| 单元 | `split_code("sh.600000") == ("SSE","600000")`;`split_code("sz.000001") == ("SZSE","000001")`(前导零保留);`split_code("bj.430047")` 抛 `ValueError` |
| 单元 | `to_payload`:`Decimal("10.50")` 序列化为 `"10.50"`;`volume=0` 与 `volume=None` 序列化后可区分(`0` 与 `null`);`Decimal("1E+2")` 序列化为 `"100"` |
| 单元 | 编码器遇到 `set` 等未知类型时抛 `TypeError`;载荷里混入 `float` 时,契约测试因不满足 Decimal 字符串格式而失败(`json.dumps` 不会把 `float` 交给 `default`,所以必须靠 Schema 拦截) |
| 单元 | 用假 Redis 发布 1200 条,pipeline 执行 3 次(500+500+200) |
| 契约 | 用 `BaoDailyBar` 样本(正常日、停牌日)生成消息,对 Schema 校验通过;故意缺 `batch_id` 则校验失败 |

### 验收

- [ ] 契约 v1(日线部分)与后端确认定稿,版本记入 `MESSAGE_CONTRACT.md`
- [ ] 单元与契约测试全部通过
- [ ] 对 3 只股票(含深市、沪市)跑一次真实流程,`read_stream.py` 读到的每条消息都通过 Schema 校验
- [ ] 同一批次的所有消息 `batch_id` 相同;`symbol` 前导零完整

---

## P2 采集端补齐

**目标**:采集端能发布四类消息;任务包含退市证券;单条坏数据不再拖垮整只股票;BaoStock 与 Redis 连接复用。

P2 分三组,组间顺序为 2A → 2B → 2C 的依赖较弱,可以交叉做,但**2A 开头的实测验证必须最先做**。

### 2A 数据:主数据、日历、退市股

**2A.0 先做实测验证(半天,结论决定后续改法)**

写一个一次性脚本 `ingestion/scripts/probe_bao_basic.py`,回答以下问题并把结论写进 `docs/adr/` 或本文件:

| 问题 | 怎么验证 | 影响 |
| --- | --- | --- |
| `query_stock_basic` 是否返回已退市证券(`status` 为 0)? | 统计返回行的 `status` 分布;挑一只已知退市股按代码单查 | 决定"含退市股"能否只靠去掉 `status == 1` 过滤实现 |
| `type` 各取值含义 | 统计 `type` 分布并对照官方文档 | 决定 `security_types` 过滤集合,当前代码只取 `type == 1` |
| 日历是否包含当年未来日期 | 查当年 12 月 31 日 | 决定日历发布的覆盖年份 |
| 退市股的 `outDate` 是否总是有值 | 统计退市股中 `outDate` 为空的数量 | 决定任务生成时的日期裁剪是否可靠 |

**2A.1 证券主数据发布**

- 新建 `workflow/basic_flow.py`,流程 `stock_basic_flow(batch_id)`:取主数据 → 构造载荷 → 发布到 `stock:basic`。
- 载荷映射(契约 5.2):`code` → `exchange` + `symbol`;`name` → `name`;`ipo_date` → `list_date`;`out_date` → `delist_date`;`security_type`、`status` 原样。`BaoStockBasic` 已有这些字段(见 `constant/dict.py` 的 `stock_basic` 映射),不需要改模型。
- 删除 `BaoStock.fetch_basic`(方法体是 `result = self`,未完成)与 `query_stock_basic`(返回 `None`),两者均无调用方。保留 `fetch_stock_basic`。
- 调度:`stock_daily_scheduler` 每轮开头先运行 `stock_basic_flow`。主数据每次全量发布,后端按 `(source, exchange, symbol)` 幂等 upsert。

**2A.2 任务生成包含退市股**

- 改 `workflow/daily_tasks.py::generate_tasks`:去掉 `stock.status == 1`,保留类型过滤,并把类型集合做成配置 `collection.security_types = [1]`。
- `TaskGenerator.generate_daily_tasks` 已经用 `ipo_date`、`out_date` 裁剪日期区间,无需修改。补一条处理:`ipo_date` 为空的证券记入批次报告并跳过(目前是静默地按起始日期处理)。

**2A.3 交易日历发布**

- 在 `TradeCalendarService` 增加 `async publish_calendar(source, years)`:对每个年份调用现有的 `get_calendar`,把 `{日期: 是否交易日}` 展开为 `trade_calendar` 消息,发布到 `stock:calendar`。
- 年份范围:`collection.start_date` 的年份到当前年份。
- 调度:在 `stock_basic_flow` 之后、日线流程之前运行。
- 保持 `is_trading_day` 缺日期时抛错的严格行为,但在流程里捕获并写进批次报告,而不是让整轮失败。

**发布顺序**:主数据 → 日历 → 日线 → 批次结果。后端覆盖率计算依赖前两者。

### 2B 批次结果与失败语义

**2B.1 批次报告**

新建 `workflow/batch_report.py`:

```python
@dataclass
class BatchReport:
    batch_id: str
    dataset: str
    source: str
    started_at: datetime
    expected_count: int = 0
    published_count: int = 0
    missing: list[MissingItem] = field(default_factory=list)   # (exchange, symbol, trade_date, reason)
    warnings: list[str] = field(default_factory=list)
    limited_by_config: bool = False                            # task_limit > 0 时为 True

    def status(self) -> str: ...   # SUCCESS / PARTIAL / FAILED
    def to_envelope(self, now) -> Envelope: ...
```

`expected_count` 取各个实际运行的任务的应有交易日数之和(`daily_flow.py` 里已经算出 `trade_dates`);被检查点判定"无需更新"的任务不计入。流程用 `try/finally` 保证**无论成功失败都会发布** `batch_result`。

**2B.2 校验与去重改造**

- `validate_daily` 返回 `(valid, rejected)`,`rejected` 里每项带原因文本,而不是只记日志后丢弃。
- 去重发现"同键不同值"(例如 `test_publish.py` 里 A 与 C:同业务键,收盘价不同)时,保留首条(现有行为),同时往 `warnings` 记一条。这是数据异常信号,不应该静默。
- 删除 `daily_flow.py` 里 `len(validate) != len(deduplicate)` 就整体抛错的逻辑。

**2B.3 检查点决策函数(纯函数)**

把 `daily_flow.py` 里"校验日期、决定检查点"的逻辑抽成纯函数,方便单测:

```python
# workflow/checkpoint_policy.py
def decide(expected: list[date], published: set[date], rejected: set[date],
           latest: date, grace_days: int) -> Decision:
    """返回 new_end(检查点可推进到的最后日期,None 表示不推进)与 missing 列表。"""
```

决策表:

| 情况 | 发布 | 检查点 | `missing` 记录 |
| --- | --- | --- | --- |
| 窗口内所有应有交易日都有行情 | 全部 | 推进到窗口末日 | 无 |
| 个别日期校验被拒 | 其余 | 推进(已解释,不会卡死) | 该日期,`VALIDATION_FAILED` |
| 拉取抛异常(重试仍失败) | 无 | **不推进** | 窗口内每个应有日期,`FETCH_FAILED` |
| 应有交易日上游没返回,且该日在 `latest - grace_days` 之内 | 已有的 | 推进到该日**之前**一天 | 该日期,`UPSTREAM_EMPTY`(下一轮会重试) |
| 同上,但该日早于 `latest - grace_days` | 已有的 | 越过该日继续推进 | 该日期,`UPSTREAM_EMPTY`(视为上游确无数据) |
| 窗口内没有交易日 | 无 | **推进**(现有代码直接 `continue` 不推进,导致每轮重复判断) | 无 |
| 返回了窗口外或非交易日的行情 | 不发布这些 | 不影响 | 记 `warnings` |

`collection.upstream_grace_days` 新增配置,默认 3。取舍说明:上游当日数据可能还没产出,近期缺失不应被当成永久缺口;过了宽限期仍缺,就如实记录并前进,避免一只股票永远卡住。

**2B.4 配置新增**

`config.toml` 与 `config.py` 的校验同步增加:`collection.security_types`、`collection.upstream_grace_days`、`collection.request_delay_seconds`(两只股票之间的等待,默认 0,BaoStock 的限流阈值未知,先留旋钮)。

### 2C 会话与连接复用

**2C.1 BaoStock 会话**

现状:`BaoStock.__init__` 登录、`__del__` 登出;`StockSourceFactory.get` 每次返回新实例;`TradeCalendarService.get_calendar` 与 `generate_tasks` 又各自 `BaoStock()`。全市场运行时登录次数与任务数同量级。

改法:

- 新建 `source/bao/session.py`,提供 `BaoSession` 上下文管理器:进入时登录一次,退出时登出。
- `BaoStock.__init__` 不再登录;`__del__` 删除;日线、主数据、日历的调用都在同一个 `BaoSession` 内进行。
- `StockSourceFactory` 对同一 `source` 缓存实例。拉取遇到登录或网络类异常时,清缓存并重新登录一次,其余交给 Prefect 任务既有的重试。
- 注意 `baostock` 的登录状态是模块级全局变量,**不是线程安全的**。保持 `scheduler.concurrency_limit = 1`,任务串行执行。

**2C.2 Redis 连接**

检查点读写(`load_checkpoint`/`save_checkpoint`)目前每次 `async with RedisUtil()` 新建并关闭连接,逻辑上没问题,但在全市场运行时开销偏大。可在 P2 后期合并为一个流程级共享客户端,优先级低于发布层的连接复用(P1 已做)。

### 测试用例

| 层 | 用例 |
| --- | --- |
| 单元 | `generate_tasks`:退市股(有 `out_date`)被包含,日期区间被裁剪到 `out_date`;`ipo_date` 为空的被跳过并记录 |
| 单元 | `decide()`:对上面决策表的每一行各写一个用例,含边界(缺失日恰好在宽限期边界) |
| 单元 | `validate_daily`:一批数据中 1 条非法,返回 `valid` 少 1 条、`rejected` 多 1 条且带原因 |
| 单元 | 去重"同键不同值":保留首条并产生一条警告 |
| 单元 | `BatchReport.status()`:无缺失 → SUCCESS;有缺失 → PARTIAL;全部任务失败 → FAILED |
| 集成 | 用假数据源(不联网)跑完整流程到真实 Redis:含正常股、含一条坏数据的股、含拉取失败的股、含一只退市股;断言四类消息都发布,且全部通过 Schema |
| 故障注入 | 发布 300 条后杀进程,重启重跑:检查点未推进,重发后消费端按唯一键只保留一份(与 P3 联合验证) |

### 验收

- [ ] 2A.0 的四个实测结论已记录
- [ ] 小范围(含一只退市股、一只 ST)跑通后,独立消费者读到四类消息,批次结果的 `expected_count`、`published_count` 与消费者实际收到的条数能对上
- [ ] 一条坏数据不再让整只股票失败,批次结果里有对应的 `VALIDATION_FAILED` 条目
- [ ] 全流程 BaoStock 登录次数为 1(看日志)
- [ ] `task_limit > 0` 时批次结果的 `limited_by_config` 为 `true`

---

## P3 后端消费者与落库

**目标**:消费四个流,幂等落库;能回答"某个交易日是否采齐";提供前端所需的最小只读 API。

本节与实现语言无关。语言相关的差异见 3.7。

### 3.1 PostgreSQL schema

迁移文件名:Flyway 用 `V1__market_base.sql`,Alembic 用初始 revision;内容相同。

```sql
CREATE SCHEMA IF NOT EXISTS market;

-- 来源优先级:数值越小优先级越高。SSE/SZSE 官方 10,BaoStock 50(沿用既有设计)
CREATE TABLE market.source_priority (
  source   text PRIMARY KEY,
  priority int  NOT NULL
);
INSERT INTO market.source_priority VALUES ('sse',10),('szse',10),('bao',50);

CREATE TABLE market.instrument (
  exchange     text NOT NULL,
  symbol       text NOT NULL,
  name         text,
  security_type int,
  list_date    date,
  delist_date  date,
  status       int,
  source       text NOT NULL,
  published_at timestamptz NOT NULL,
  updated_at   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (exchange, symbol)
);

CREATE TABLE market.trade_calendar (
  market         text NOT NULL,          -- 'CN-A'
  calendar_date  date NOT NULL,
  is_trading_day boolean NOT NULL,
  source         text NOT NULL,
  published_at   timestamptz NOT NULL,
  PRIMARY KEY (market, calendar_date)
);

-- 来源事实层
CREATE TABLE market.daily_observation (
  source        text NOT NULL,
  exchange      text NOT NULL,
  symbol        text NOT NULL,
  trade_date    date NOT NULL,
  adjust_flag   smallint NOT NULL,
  open numeric(18,6) NOT NULL, high numeric(18,6) NOT NULL,
  low  numeric(18,6) NOT NULL, close numeric(18,6) NOT NULL,
  pre_close     numeric(18,6),
  volume        bigint,
  amount        numeric(24,4),
  pct_change    numeric(12,6),
  turnover_rate numeric(12,6),
  trade_status  smallint,
  is_st         boolean,
  pe_ttm numeric(20,6), pb_mrq numeric(20,6), ps_ttm numeric(20,6), pcf_ncf_ttm numeric(20,6),
  batch_id      text NOT NULL,
  published_at  timestamptz NOT NULL,
  received_at   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (source, exchange, symbol, trade_date, adjust_flag)
);

-- 对外行情层(canonical):每个 (exchange, symbol, trade_date, adjust_flag) 只有一行
CREATE TABLE market.daily (
  exchange      text NOT NULL,
  symbol        text NOT NULL,
  trade_date    date NOT NULL,
  adjust_flag   smallint NOT NULL,
  open numeric(18,6) NOT NULL, high numeric(18,6) NOT NULL,
  low  numeric(18,6) NOT NULL, close numeric(18,6) NOT NULL,
  pre_close     numeric(18,6),
  volume        bigint,
  amount        numeric(24,4),
  pct_change    numeric(12,6),
  turnover_rate numeric(12,6),
  trade_status  smallint,
  is_st         boolean,
  chosen_source text NOT NULL,
  source_priority int NOT NULL,
  published_at  timestamptz NOT NULL,
  PRIMARY KEY (exchange, symbol, trade_date, adjust_flag)
);
CREATE INDEX daily_by_date ON market.daily (trade_date);

CREATE TABLE market.ingestion_batch (
  batch_id        text PRIMARY KEY,
  dataset         text NOT NULL,
  source          text NOT NULL,
  status          text NOT NULL,
  scope           jsonb NOT NULL,
  date_start      date,
  date_end        date,
  expected_count  int  NOT NULL,
  published_count int  NOT NULL,
  started_at      timestamptz,
  finished_at     timestamptz,
  received_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE market.batch_missing (
  batch_id   text NOT NULL REFERENCES market.ingestion_batch,
  exchange   text NOT NULL,
  symbol     text NOT NULL,
  trade_date date NOT NULL,
  reason     text NOT NULL,
  PRIMARY KEY (batch_id, exchange, symbol, trade_date)
);

CREATE TABLE market.coverage_daily (
  trade_date  date NOT NULL,
  adjust_flag smallint NOT NULL,
  expected    int NOT NULL,
  actual      int NOT NULL,
  known_gap   int NOT NULL,      -- 采集端已报告缺失(有 reason)
  unknown_gap int NOT NULL,      -- 既没数据也没有任何说明
  computed_at timestamptz NOT NULL,
  PRIMARY KEY (trade_date, adjust_flag)
);
```

设计要点:

- **日线表不设外键指向 `instrument`**。四个流的到达顺序不保证,强外键会让先到的日线被拒。引用完整性在覆盖率计算里检查,不在写入时强制。
- `batch_missing` 对 `ingestion_batch` 有外键,所以处理 `batch_result` 时要在同一事务里先写批次、再写缺失明细。
- `daily_observation` 保留每个来源各自的记录;`daily` 只存被选中的那一份。目前只有 `bao` 一个来源,`daily` 与 `daily_observation` 内容一致,但分层现在就建好,接入新来源时不需要改结构。
- `daily` 里不放估值指标:估值与市值计划放进独立的 `market_daily_metric`(ROADMAP 4.1),先只保存在 `daily_observation`。

### 3.2 消费算法

配置:

| 项 | 默认 | 说明 |
| --- | --- | --- |
| 消费组 | `backend-market` | 四个流各建一次,`XGROUP CREATE <stream> <group> 0 MKSTREAM`,已存在则忽略 |
| 消费者名 | `<hostname>-<pid>` | |
| 单次读取条数 | 500 | |
| 阻塞时间 | 1000 ms | |
| 接管空闲阈值 | 60000 ms | 超过此时间未确认的消息可被接管 |
| 接管检查间隔 | 30 s | |
| 最大投递次数 | 5 | 超过则进死信 |

主循环(伪代码):

```text
loop:
    msgs = XREADGROUP GROUP g c COUNT 500 BLOCK 1000 STREAMS <四个流> > > > >
    每 30 秒:  msgs += XAUTOCLAIM <流> g c 60000 0-0 COUNT 500     # 接管已死消费者的未确认消息

    for m in msgs:
        若 m 的投递次数 > 5:  送死信, 确认, 跳过
        解析 JSON + 校验信封/载荷/唯一键字段
        失败 → XADD <流>:dlq (original_id, data, error); XACK; 跳过

    rows = 按唯一键去重,同键保留 published_at 最大者      # 见下方"同一语句不能两次修改同一行"
    try:
        BEGIN
          按类型批量 upsert(见 3.3)
        COMMIT
    except 数据库不可用/超时:
        退避等待后重试;不确认
    except 数据错误(类型、约束):
        二分或逐条重试,把真正的坏消息送死信并确认,其余正常提交

    XACK 已提交的 id;  XDEL 这些 id                          # 只有一个消费组,确认后可安全删除
```

两个容易踩的坑:

1. **同一条 `INSERT ... ON CONFLICT DO UPDATE` 语句里,同一个键出现两次会报错**(PostgreSQL 不允许一条语句两次修改同一行)。所以提交前必须在内存里按唯一键去重,保留 `published_at` 最大的那条。
2. **确认必须在提交之后**。如果顺序反了,消费者在两步之间崩溃就会丢数据。反过来(提交后、确认前崩溃)只会造成重复投递,而 upsert 是幂等的,没有副作用。

### 3.3 Upsert 规则

来源事实层:只允许更新的 `published_at` 覆盖旧的(严格大于,同一时间戳的重放是空操作):

```sql
INSERT INTO market.daily_observation (source, exchange, symbol, trade_date, adjust_flag,
    open, high, low, close, pre_close, volume, amount, pct_change, turnover_rate,
    trade_status, is_st, pe_ttm, pb_mrq, ps_ttm, pcf_ncf_ttm, batch_id, published_at)
VALUES (...)
ON CONFLICT (source, exchange, symbol, trade_date, adjust_flag) DO UPDATE SET
    open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low, close = EXCLUDED.close,
    pre_close = EXCLUDED.pre_close, volume = EXCLUDED.volume, amount = EXCLUDED.amount,
    pct_change = EXCLUDED.pct_change, turnover_rate = EXCLUDED.turnover_rate,
    trade_status = EXCLUDED.trade_status, is_st = EXCLUDED.is_st,
    pe_ttm = EXCLUDED.pe_ttm, pb_mrq = EXCLUDED.pb_mrq, ps_ttm = EXCLUDED.ps_ttm,
    pcf_ncf_ttm = EXCLUDED.pcf_ncf_ttm,
    batch_id = EXCLUDED.batch_id, published_at = EXCLUDED.published_at, received_at = now()
WHERE EXCLUDED.published_at > market.daily_observation.published_at;
```

对外行情层:优先级数值小者胜出;同优先级时较新的 `published_at` 胜出。`source_priority` 在写入时从 `market.source_priority` 查出:

```sql
INSERT INTO market.daily (exchange, symbol, trade_date, adjust_flag, open, high, low, close,
    pre_close, volume, amount, pct_change, turnover_rate, trade_status, is_st,
    chosen_source, source_priority, published_at)
VALUES (..., $source, (SELECT priority FROM market.source_priority WHERE source = $source), $published_at)
ON CONFLICT (exchange, symbol, trade_date, adjust_flag) DO UPDATE SET
    open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low, close = EXCLUDED.close,
    pre_close = EXCLUDED.pre_close, volume = EXCLUDED.volume, amount = EXCLUDED.amount,
    pct_change = EXCLUDED.pct_change, turnover_rate = EXCLUDED.turnover_rate,
    trade_status = EXCLUDED.trade_status, is_st = EXCLUDED.is_st,
    chosen_source = EXCLUDED.chosen_source, source_priority = EXCLUDED.source_priority,
    published_at = EXCLUDED.published_at
WHERE EXCLUDED.source_priority <  market.daily.source_priority
   OR (EXCLUDED.source_priority = market.daily.source_priority
       AND EXCLUDED.published_at > market.daily.published_at);
```

`instrument` 与 `trade_calendar` 同理,以 `published_at` 为版本,较旧的不覆盖较新的。

### 3.4 批次结果与覆盖率

收到 `batch_result` 时,在一个事务里:upsert `ingestion_batch` → 先删后插该批次的 `batch_missing`(批次结果重发时保持幂等)→ 对 `date_start..date_end` 范围重算 `coverage_daily`。

覆盖率不依赖 `batch_id` 与行的对应关系(重放会让行的 `batch_id` 变化),而是按"日历 × 证券主数据"推出应有集合:

```sql
WITH days AS (
  SELECT calendar_date AS d FROM market.trade_calendar
  WHERE market = 'CN-A' AND is_trading_day AND calendar_date BETWEEN $1 AND $2
),
gaps AS (
  SELECT DISTINCT exchange, symbol, trade_date
  FROM market.batch_missing WHERE reason <> 'NO_TRADING_DAY'
)
INSERT INTO market.coverage_daily (trade_date, adjust_flag, expected, actual, known_gap, unknown_gap, computed_at)
SELECT d.d, 3,
       count(*),
       count(m.symbol),
       count(*) FILTER (WHERE m.symbol IS NULL AND g.symbol IS NOT NULL),
       count(*) FILTER (WHERE m.symbol IS NULL AND g.symbol IS NULL),
       now()
FROM days d
JOIN market.instrument i
  ON i.security_type = 1 AND i.list_date <= d.d AND (i.delist_date IS NULL OR d.d <= i.delist_date)
LEFT JOIN market.daily m
  ON m.exchange = i.exchange AND m.symbol = i.symbol AND m.trade_date = d.d AND m.adjust_flag = 3
LEFT JOIN gaps g
  ON g.exchange = i.exchange AND g.symbol = i.symbol AND g.trade_date = d.d
GROUP BY d.d
ON CONFLICT (trade_date, adjust_flag) DO UPDATE SET
  expected = EXCLUDED.expected, actual = EXCLUDED.actual,
  known_gap = EXCLUDED.known_gap, unknown_gap = EXCLUDED.unknown_gap, computed_at = EXCLUDED.computed_at;
```

"采齐"的定义(写进代码注释与 API 文档):

| 状态 | 条件 |
| --- | --- |
| `COMPLETE` | `unknown_gap = 0` 且 `known_gap = 0` |
| `GAPS_KNOWN` | `unknown_gap = 0` 且 `known_gap > 0`——缺口都有记录的原因 |
| `INCOMPLETE` | `unknown_gap > 0`——有数据既没到、也没人解释,通常说明采集没跑 |

另设夜间任务,对最近 30 个交易日重算一遍覆盖率,覆盖"后来补采到了数据"的情况。

### 3.5 最小只读 API

前端目前期望的接口(见 `backend/python/README.md`)是实现目标。最小集合与数据来源:

| 接口 | 数据来源 |
| --- | --- |
| `GET /health` | 进程存活 + 数据库连通 |
| `GET /api/instruments?q=&page=` | `market.instrument` |
| `GET /api/instruments/{symbol}` | `market.instrument` |
| `GET /api/instruments/{symbol}/daily?before=&limit=750` | `market.daily`,按 `trade_date` 倒序分页 |
| `GET /api/market/overview` | `market.daily` 最新交易日的汇总 |
| `GET /api/coverage?from=&to=` | `market.coverage_daily`(新增,运维用) |

日线查询形状:

```sql
SELECT trade_date, open, high, low, close, pre_close, volume, amount, pct_change, trade_status, chosen_source
FROM market.daily
WHERE exchange = $1 AND symbol = $2 AND adjust_flag = 3 AND trade_date < $3
ORDER BY trade_date DESC LIMIT $4;
```

响应字段名以前端 `frontend/src/api.js` 与组件实际使用的为准,实现前先对一遍。`symbol` 在路径里只带 6 位代码时存在跨交易所歧义的可能(沪深代码段目前不重叠,但不应依赖这一点),建议路径用 `SSE.600000` 形式,或增加 `exchange` 查询参数。

### 3.6 迁移与配置

- 迁移工具与 schema 所有权:后端独占 `market.*`。采集端的 compose/配置里不再出现 PostgreSQL。
- 后端配置:`DATABASE_URL`、`REDIS_*`、消费组名、各阈值,全部走环境变量或后端自己的配置文件。

### 3.7 D1 两种实现的对照

| 方面 | Spring Boot | Python |
| --- | --- | --- |
| Redis 流消费 | Spring Data Redis 的 Stream 支持(`StreamMessageListenerContainer`),或直接用 Lettuce 的 `XREADGROUP` | `redis-py` asyncio 的 `xreadgroup` / `xautoclaim`(`RedisUtil` 里已有同类封装可参考) |
| 批量 upsert | `JdbcTemplate.batchUpdate` 或 `NamedParameterJdbcTemplate` | `asyncpg` 的 `executemany`,或 `psycopg` 的 `execute_values` |
| 迁移 | Flyway | Alembic |
| API | Spring MVC | FastAPI |
| 对既有计划的影响 | Java 提前到 M1;`backend/java` 的 README 与 ROADMAP 3.3/3.4 需同步;是否保留 FastAPI 要同时决定 | `backend/python/` 即落点;ROADMAP 现有分工基本不变 |
| 回测读行情 | 通过 API 或只读数据库角色 | 同进程内可直接复用查询代码,但回测仍应走只读角色 |

### 测试用例

| 层 | 用例 |
| --- | --- |
| 单元 | 解析:缺 `batch_id`、`symbol` 非 6 位数字、`schema_version` 不支持 → 判为坏消息 |
| 单元 | 内存去重:同键两条,保留 `published_at` 大者 |
| 集成 | **重放幂等**:同一批 1000 条消息投递两遍,`daily_observation` 与 `daily` 行数不变 |
| 集成 | **旧不覆盖新**:先发 `published_at = T2` 的记录,再发 `T1 < T2` 的同键记录,库里仍是 T2 的值 |
| 集成 | **优先级**:同键先写 `bao`(50),再写 `sse`(10),`daily` 里是 `sse`;反过来顺序结果相同 |
| 集成 | **同批同键两条**:一个读取批次里出现同键两条,不触发"不能两次修改同一行" |
| 集成 | **覆盖率**:造 3 只证券 × 2 个交易日,删掉 1 行并在 `batch_missing` 里登记 → `known_gap = 1`;再删 1 行不登记 → `unknown_gap = 1` |
| 故障注入 | 消费者在事务提交后、确认前被杀 → 重启后重复投递,库内无重复、无丢失 |
| 故障注入 | 数据库停机 → 消息保持未确认,恢复后自动继续,无死信 |
| 故障注入 | 混入一条类型错误的坏消息 → 它进 `<流>:dlq`,同批其余消息正常入库 |
| 故障注入 | 消费者进程被杀,另一个实例在空闲阈值后接管其未确认消息 |

### 验收

- [ ] 迁移脚本能在空库上一次执行成功
- [ ] 上面的集成与故障注入用例全部通过
- [ ] 用 P2 产出的小范围数据端到端跑通:`coverage_daily` 里该区间状态符合预期
- [ ] 前端能读到最小 API 返回的数据并画出 K 线
- [ ] 流的 `XLEN` 在消费完成后回落到接近 0(证明确认后删除生效)

---

## P4 历史回填

**目标**:全市场(含退市股)历史日线入库,覆盖率有报告,抽样与独立来源核对一致。

### 任务

**4.1 回填专用配置**

现状的 `collection.interval_days = 90` 适合日更,但用于回填会让请求数暴增:一只从 1990 年起的股票,35 年约需 140 个窗口,每个窗口一次 BaoStock 请求。回填应该用大窗口。

- `config.py`:`CONFIG_PATH` 改为 `Path(os.environ.get("INGESTION_CONFIG", <默认路径>))`。
- 新增 `ingestion/config.backfill.toml`:`start_date = "1990-12-19"`,`end_date = "today"`,`interval_days = 3650`,`task_limit = 0`。
- `config.py` 支持 `end_date = "today"`(解析为当天,按 `scheduler.timezone`)。这同时是 P6 日更需要的:现在无检查点的新上市股票会被 `end_date` 的固定值截断(`daily_flow.py` 里 `min(end_date, latest_date)`)。
- 运行:`INGESTION_CONFIG=ingestion/config.backfill.toml python -m ingestion.src.workflow.daily_scheduler`。回填期间调度改成一次性运行,不要用 5 分钟 cron。

**4.2 背压**

回填速度由采集端决定,消费者落后时 Redis 内存会涨。采集端在每只股票发布前检查流长度:

```python
def wait_for_capacity(redis, stream, max_len, resume_len, poll_seconds):
    if xlen(stream) <= max_len: return
    while xlen(stream) > resume_len: sleep(poll_seconds)
```

配置:`backpressure.max_stream_len = 200000`、`resume_len = 50000`、`poll_seconds = 5`。这依赖消费者"确认后删除"(3.2),否则 `XLEN` 不会下降。

**4.3 试点(先小后大)**

挑 20 只覆盖典型情况的样本,而不是随便取前 20 只:

| 类型 | 目的 |
| --- | --- |
| 1990 年代上市的老股 | 验证长历史窗口 |
| 已退市股 | 验证 `out_date` 裁剪与退市前最后一日 |
| 当前 ST / 曾经 ST | 验证 `is_st` |
| 近一年新上市 | 验证 `ipo_date` 裁剪 |
| 长期停牌过的 | 验证 `trade_status = 0` 与 `null` 成交量 |
| 科创板、创业板各若干 | 验证不同板块 |

记录每只股票的耗时、消息数、BaoStock 请求数,用于外推全量耗时。

**4.4 全量回填**

按交易所或按代码区间分批运行,每批结束检查 `coverage_daily`。中断后直接重跑——检查点保证已完成的窗口被跳过。

**4.5 重做某些股票**

检查点键为 `stock:checkpoint:bao:daily:<code>:3`(`code` 为 `sh.600000` 形式)。删除键即可让该股票从配置的起始日重新采集;因为后端幂等,不会产生重复数据:

```bash
redis-cli -p 16379 -a "$REDIS_PASSWORD" --scan --pattern 'stock:checkpoint:bao:daily:sh.6000*'   # 先看
redis-cli -p 16379 -a "$REDIS_PASSWORD" DEL stock:checkpoint:bao:daily:sh.600000:3
```

**4.6 容量与耗时评估(估算,以试点实测为准)**

| 项 | 估算方法 |
| --- | --- |
| 总行数 | 约 5000 只证券 × 平均上市交易日数,数量级在 1 千万行 |
| 经过 Redis 的数据量 | 每条消息约几百字节 → 总计数 GB,经背压后任一时刻 Redis 内只有几十万条 |
| 数据库体积 | 试点后用 `pg_total_relation_size('market.daily_observation')` 除以试点行数,外推全量;`daily` 约再加一份 |
| 回填耗时 | 试点耗时 × 证券总数;BaoStock 的限流阈值未知,先观察,必要时调大 `request_delay_seconds` |

**4.7 抽样核对**

覆盖率只能证明"有数据",不能证明"数据对"。抽 20 个 (证券, 交易日) 点,与交易所官网或另一来源人工比对开高低收与成交量,结果记入 `docs/verification/backfill-YYYYMMDD.md`。

### 验收

- [ ] 试点 20 只通过,耗时外推已记录
- [ ] 全量回填完成,每个批次的 `batch_result` 均已入库
- [ ] 近 3 年每个交易日 `unknown_gap = 0`
- [ ] 全历史范围内 `unknown_gap` 占比低于一个明确阈值(建议先定 0.5%,**阈值需要你确认**),且按年份列出剩余缺口
- [ ] 每一条 `known_gap` 都有 `reason`;`FETCH_FAILED` 的缺口已补采到清零
- [ ] 抽样 20 点核对一致,或不一致项已查明原因

---

## P5 复权因子与公司行为

**目标**:能从不复权价推出复权价,并通过与来源自带复权价的交叉校验。

### 5.0 先做实测验证

BaoStock 提供复权因子与分红接口(接口名与字段以官方文档和实测为准,下面是待核对的假设):

| 假设 | 验证方式 |
| --- | --- |
| `query_adjust_factor(code, start_date, end_date)` 返回除权除息日与前复权/后复权因子 | 对 3 只有过分红送转的股票调用,打印字段与取值 |
| `query_dividend_data(code, year, yearType)` 返回分红送转明细 | 同上 |
| 因子的语义(因子乘以不复权价得到哪种复权价、在两个除权日之间是否恒定) | 用 `adjustflag=2` 的日线收盘价反推,见 5.4 |

验证结论确定后,再把下面两类消息定稿并并入契约(新增消息类型属于兼容变更,不升主版本)。

### 5.1 消息(草案,待 5.0 后修订)

`adjust_factor`(流 `stock:adjust`),唯一键 `(source, exchange, symbol, effective_date)`:

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `effective_date` | date | 因子起始生效日(除权除息日) |
| `fore_factor` | decimal | 前复权因子 |
| `back_factor` | decimal | 后复权因子 |
| `factor` | decimal | 来源给出的综合因子(若有) |

`corporate_action`(流 `stock:action`),唯一键 `(source, exchange, symbol, ex_date, action_type)`:`ex_date`、`action_type`(现金分红/送股/转增/配股…)、每股派息、送转比例等,具体字段待 5.0 后确定。

### 5.2 采集端

- 新模型 `AdjustFactor`、`CorporateAction`,并加入 `ModelMapper.MAPPINGS`(当前只登记了 `BaoDailyBar` 与 `BaoStockBasic`,未登记的模型会抛 `No mapping found`)与 `constant/dict.py` 的字段映射。
- 新数据集 `adjust`、`action`,复用日线的流程骨架:检查点键 `stock:checkpoint:bao:adjust:<code>`,窗口推进、批次结果、失败语义完全一致。
- 因子只在除权日变化,但仍按窗口增量采集,实现最简单;请求量与日线同量级,可以接受。

### 5.3 后端

- 新增表 `market.adjust_factor`(主键 `source, exchange, symbol, effective_date`)与 `market.corporate_action`。
- 复权价视图(因子语义经 5.0 确认后再定稿)。思路是:取每个交易日当天生效的那条因子,与不复权价相乘:

```sql
-- 示意:语义以 5.0 的结论为准
SELECT d.*, d.close * f.fore_factor AS close_qfq
FROM market.daily d
LEFT JOIN LATERAL (
  SELECT fore_factor FROM market.adjust_factor a
  WHERE a.exchange = d.exchange AND a.symbol = d.symbol AND a.effective_date <= d.trade_date
  ORDER BY a.effective_date DESC LIMIT 1
) f ON true
WHERE d.adjust_flag = 3;
```

### 5.4 交叉校验(这一步决定因子是否可信)

BaoStock 的日线本身可以取 `adjustflag=2`(前复权)的价格。对 20 只样本股、各取一段区间同时采集 `adjust_flag=3` 与 `adjust_flag=2`,断言:

`|不复权收盘价 × 因子 − 来源前复权收盘价| / 来源前复权收盘价 < 1e-4`

容差先定 1e-4,看实测误差分布再调整。该校验写成集成测试,放在 `ingestion/tests/integration/`。

### 验收

- [ ] 5.0 的实测结论已记录,契约已并入 `adjust_factor`、`corporate_action`
- [ ] 交叉校验在 20 只样本上通过
- [ ] 覆盖率:有过除权除息的股票,其因子序列无缺口(相邻因子的日期落在已知分红记录上)
- [ ] 重放同一批因子消息,库内无重复

---

## P6 自动日更与监控

**目标**:不打开开发电脑,数据每个交易日自动更新,异常能被发现。

### 6.1 正式配置

| 项 | 建议值 | 说明 |
| --- | --- | --- |
| `scheduler.cron` | `0 19 * * 1-5` | 周一到周五收盘后;节假日由日历判定"无交易日"后自然跳过 |
| `scheduler.timezone` | `Asia/Shanghai` | 不变 |
| `collection.data_delay_days` | 先 `1` | 保守起步;连续观察后实测"当日数据最早何时可取",再考虑改为 `0` 并前移 cron |
| `collection.end_date` | `"today"` | 依赖 4.1 |
| `collection.task_limit` | `0` | 去掉调试限制 |
| `collection.interval_days` | `90` | 日更窗口 |

### 6.2 运行形态(D4)

"不打开开发电脑"意味着需要一台常开的机器。具体放哪里由你决定,不在文档里预设;无论放哪里,至少需要以下进程,建议都用同一份 compose 管理并设 `restart: unless-stopped`:

`redis`(AOF 开启)、`postgres`、`backend`(消费者 + API)、`scheduler`(Prefect `serve` 进程)。

### 6.3 监控与告警

| 指标 | 来源 | 告警条件 | 说明 |
| --- | --- | --- | --- |
| 流积压 | `XLEN stock:daily` | 持续 10 分钟高于阈值 | 消费者慢或挂了 |
| 未确认消息 | `XPENDING` | 存在超过 5 分钟的未确认消息 | 消费者卡住 |
| 死信 | `XLEN <流>:dlq` | 大于 0 | 有消息无法处理,需人工看 |
| 最新交易日覆盖率 | `coverage_daily` | 次日 09:00 仍 `INCOMPLETE` | 采集没跑或失败 |
| 批次状态 | `ingestion_batch` | 非 `SUCCESS` | |
| 批次缺失 | 计划运行时间后 26 小时无新批次 | 无新 `batch_result` | 调度器挂了 |
| 日历缺口 | `trade_calendar` | 未来 30 天内无日历数据 | 日历发布失败 |

第一版实现:后端提供 `GET /api/health/ingestion` 返回上述各项的当前值与是否异常,并在日志里输出;通知渠道(邮件、Webhook 等)作为后续小任务,先不阻塞。

### 6.4 运维手册(写入 `docs/RUNBOOK.md`)

至少包含以下场景,每个场景写"症状、判断方法、操作步骤、验证方法":

| 场景 | 要点 |
| --- | --- |
| 补采某只股票或某段日期 | 删除对应检查点键 → 重跑;后端幂等 |
| 处理死信 | 读 `<流>:dlq` → 判断是数据问题还是代码问题 → 修复后把原消息重新 `XADD` 回主流 |
| Redis 数据丢失 | 流是传输通道,丢了只需清掉检查点后重采;后端已落库的数据不受影响 |
| 来源更正了历史行情 | 采集端重发(新的 `published_at`),后端自动以较新者覆盖 |
| 新增数据源 | 实现 `StockSource`、登记 `ModelMapper`/`HandlerFactory`、在 `source_priority` 加一行 |
| 消费者崩溃重启 | 依赖未确认消息接管,无需手工干预;检查死信与积压 |

### 6.5 五个交易日观察

观察期内每天记录一行,**至少包含一个节假日前后的交易日**:

| 日期 | 应有交易日数 | 批次状态 | `unknown_gap` | `known_gap` | 死信数 | 备注 |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

### 验收

- [ ] 连续 5 个交易日无人工干预,每日批次均为 `SUCCESS` 或 `PARTIAL`(缺口均有原因),`unknown_gap = 0`
- [ ] 观察期内包含一次节假日,日历与检查点行为符合预期
- [ ] 刻意制造一次故障(停掉消费者 1 小时再恢复),告警触发且恢复后数据无缺失
- [ ] `RUNBOOK.md` 的每个场景都实际演练过一遍

---

## M1 完成定义

对应 ROADMAP 第 7 节,以下全部满足才算 M1 完成:

- [ ] P0–P6 各阶段验收项全部勾选
- [ ] 任意一只正常 A 股(含退市股)可以通过 API 查到其全部历史日线
- [ ] 任意一个交易日可以通过 `coverage_daily` 回答"是否采齐、缺什么、为什么缺"
- [ ] 复权价可以由不复权价与因子推出,并通过交叉校验
- [ ] 采集端代码与配置中不含数据库依赖,也不含任何凭据
- [ ] 文档中所有 `[设计中]` 标注已更新为实际状态

## 风险与未知项

这些点在文档里都按"假设"处理,需要在对应阶段最开头实测确认:

| 风险 / 未知 | 在哪个阶段确认 | 若假设不成立 |
| --- | --- | --- |
| BaoStock 主数据是否包含退市证券 | P2 的 2A.0 | 需要另找退市名单来源,或接入 SSE/SZSE 官方主数据(即 D2) |
| BaoStock 的请求频率限制 | P4 试点 | 调大 `request_delay_seconds`,回填耗时变长 |
| 当日数据最早可取时间 | P6 观察期 | 保持 `data_delay_days = 1` |
| 复权因子的语义与字段 | P5 的 5.0 | 修订 5.1 的消息定义与 5.3 的视图 |
| 数据量估算 | P4 试点 | 调整 Redis 与 PG 的磁盘、内存规划 |
| **BaoStock 是唯一来源** | 贯穿 | 数据错误无法交叉验证。ROADMAP 已要求不能让任何来源成为唯一来源,P4 之后应开始长期数据源调研 |
| Redis 单点 | P6 | AOF + 流只作通道,最坏情况是重采;不需要高可用 |

## 新增与修改文件一览

用于拆 issue。

| 阶段 | 新增 | 修改 |
| --- | --- | --- |
| P0 | `pyproject.toml`(根)、`docs/adr/*`、`ingestion/scripts/`、`ingestion/tests/{unit,contract,integration}/` | `utils/redis_util.py`、`pulisher/impl/redis_stream_publisher.py`(含目录改名)、`.env.example`、compose、README |
| P1 | `model/envelope.py`、`utils/symbol_util.py`、`docs/contracts/*.schema.json`、`scripts/emit_contract_samples.py`、`scripts/read_stream.py` | `model/daily_bar.py`、`publisher/*`、`utils/redis_util.py`、`workflow/daily_tasks.py`、`daily_flow.py`、`daily_scheduler.py` |
| P2 | `workflow/basic_flow.py`、`workflow/batch_report.py`、`workflow/checkpoint_policy.py`、`source/bao/session.py`、`scripts/probe_bao_basic.py` | `workflow/daily_tasks.py`、`daily_flow.py`、`services/trade_calendar_service.py`、`source/bao/bao_stock.py`、`source/stock_source_factory.py`、`config.toml`、`config.py` |
| P3 | 后端工程、迁移脚本 `V1__market_base.sql`、消费者、API、监控任务 | 无(采集端不动) |
| P4 | `config.backfill.toml`、背压函数、`docs/verification/*` | `config.py`、`daily_flow.py` |
| P5 | `AdjustFactor`/`CorporateAction` 模型、`adjust`/`action` 流程、后端表与视图、交叉校验测试 | `factories/model_mapper.py`、`constant/dict.py`、`MESSAGE_CONTRACT.md` |
| P6 | `docs/RUNBOOK.md`、`/api/health/ingestion`、生产 compose | `config.toml` |
