# M1 分阶段实施计划

> **状态**：实施计划（尚未开始执行）。每条任务都已落到具体文件、函数或表结构，验收项可直接拆成 Issue。
> **适用分支**：`dev` · **最后核对**：2026-12-03
> **配套文档**：[架构](ARCHITECTURE.md) · [消息契约](MESSAGE_CONTRACT.md) · [路线图](ROADMAP.md) · [采集端阶段](INGESTION_DEVELOPMENT.md)

## 0. 总览

### 0.1 阶段与依赖关系

```text
P0 ──▶ P1 ──┬──▶ P2 ──┐
            │         ├──▶ P4 ──▶ P6
            └──▶ P3 ──┤
                      └──▶ P5 ──┘
```

> **关键协作点**：P1 把消息契约定稿后，**采集端（P2）** 与 **后端（P3）** 即可并行开发，双方仅通过契约和样例对接。

| 阶段 | 核心目标 | 主要产出 | 前置依赖 | 粗估工期* |
| --- | --- | --- | --- | --- |
| **P0** 安全与地基 | 消除凭据泄露，代码可安装、可测试 | 环境变量化的 Redis 配置、带 Redis 的 compose、`pyproject.toml`、测试分层 | 无 | 0.5–1 天 |
| **P1** 契约落地 | 日线消息升级为 v1，发布层可靠 | 信封结构、`exchange`+`symbol`、JSON Schema、批量发布 | P0 | 2–3 天 |
| **P2** 采集端补齐 | 发布四类消息，隔离单条坏数据，覆盖退市股 | 主数据/日历/批次结果发布、检查点决策函数、BaoStock 会话复用 | P1 | 4–6 天 |
| **P3** 后端消费者 | 幂等落库、判定数据是否采齐 | PG 表结构、消费者、覆盖率计算、最小查询 API | P1（可与 P2 并行） | 5–8 天 |
| **P4** 历史回填 | 全市场历史日线入库并验证覆盖率 | 回填配置、背压控制、覆盖率报告 | P2 + P3 | 3–5 天（多为等待） |
| **P5** 复权与公司行为 | 能从不复权价算出复权价 | 两类新消息、后端表与复权视图、交叉校验 | P3（可与 P4 并行） | 3–4 天 |
| **P6** 自动日更与监控 | 无人值守稳定运行 | 正式调度配置、告警接口、运维手册、5 个交易日观察 | P4（可与 P5 并行） | 2–3 天 + 观察期 |

*\* 注：以上为单人全职粗估（不含 P4 回填运行时间），合计约 6 周，仅用于排序参考。*

### 0.2 D1（后端语言）影响范围

D1 尚未拍板，但它**只影响 P3、P5 的后端实现细节**（3.7 节提供 Spring Boot 与 Python 的对照），与 P0–P2、P4、P6 的采集端完全无关。P3 的表结构、消费算法和 SQL 均按语言无关的方式设计。

### 0.3 测试分层规划

**现状问题**：目前 `ingestion/tests/` 中的 `test_publish.py` 和 `test_checkpoint.py` 依赖真实的 BaoStock 与 Redis（直接启动 Prefect 流程），属于联调脚本，不能作为自动化测试。

后续按以下 5 层划分：

| 测试层级 | 存放位置 | 外部依赖 | 运行时机 |
| --- | --- | --- | --- |
| **单元测试** | `ingestion/tests/unit/` | 无网络、无 Redis | 每次提交 |
| **契约测试** | `ingestion/tests/contract/` | 无网络；用 `docs/contracts/*.schema.json` 校验真实代码生成的消息 | 每次提交 |
| **集成测试** | `ingestion/tests/integration/`、后端集成测试 | Redis（及 PG）容器 | 合并前 |
| **故障注入** | 同上 | 容器 + 手工/脚本强杀进程 | 每个阶段验收时 |
| **联调脚本** | `ingestion/scripts/`（原 `tests/` 中的演示脚本迁入） | 真实 BaoStock | 手工运行 |

**编写原则**：继续使用 `unittest`，仅新增 `jsonschema` 依赖。**将纯逻辑从 Prefect 任务中抽离为普通函数**再做单测，让 Prefect 任务保持薄薄一层——这是本计划多处改造的共同前提。

### 0.4 环境变量清单

| 变量名 | 使用方 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `REDIS_HOST` | 采集端、后端 | `localhost` | Redis 主机地址 |
| `REDIS_PORT` | 采集端、后端 | `16379` | 沿用现有默认端口 |
| `REDIS_PASSWORD` | 采集端、后端 | **无（必填）** | 不再在代码中硬编码默认值 |
| `REDIS_DB` | 采集端、后端 | `0` | Redis 数据库索引 |
| `DATABASE_URL` | 后端 | **无（必填）** | 采集端**不使用**数据库 |
| `INGESTION_CONFIG` | 采集端 | `ingestion/config.toml` | P4 起用于切换回填配置文件 |

## [ ] P0：安全与地基

> **阶段目标**：代码中不再出现任何明文凭据；干净环境可一键安装并跑通单元测试；本地 Docker 编排包含 Redis。

### 任务清单

- [ ] **0.1 Redis 与 PG 凭据环境变量化并轮换密码**
  - **修改 `RedisUtil`**：在 `ingestion/src/utils/redis_util.py` 中，将 `RedisUtil.__init__` 的 `host/port/username/password/db` 默认值改为读取环境变量（见 0.4），**删除硬编码密码**；当 `password` 缺失时直接抛出明确异常，禁止静默使用空密码。
  - **修改发布器**：在 `ingestion/src/pulisher/impl/redis_stream_publisher.py` 中，删除 `RedisUtil(password="...")` 的硬编码调用，改为直接实例化 `RedisUtil()`。
  - **更新示例配置**：在 `ingestion/.env.example` 中补充 `REDIS_*` 变量（仅保留占位值）。
  - **轮换已泄露凭据**：由于仓库公开，历史提交中的密码视为已泄露。**先在 Redis 和 PostgreSQL 服务端修改密码，再提交代码改动**（是否用 `git filter-repo` 清理历史可另议，轮换才是根本修复）。
  - **PG 凭据同步改造**：检查 `docker-compose.yml`、`.env.example` 和 `README.md`，将 PostgreSQL 密码统一改为 `${POSTGRES_PASSWORD}` 引用。

- [ ] **0.2 本地 Docker 编排加入 Redis，且端口只绑回环地址**
  - 在 `docker-compose.yml`（位置遵循 ARCHITECTURE 的 D4，迁移时保持 `name: backend` 与命名卷不变）中补充 Redis 服务，并将 Redis 与 Postgres 的宿主机端口限制为仅监听 `127.0.0.1`：
  ```yaml
  name: backend
  services:
    redis:
      image: redis:7
      command: ["redis-server", "--appendonly", "yes", "--requirepass", "${REDIS_PASSWORD}"]
      ports: ["127.0.0.1:16379:6379"]
      volumes: ["redis_data:/data"]
    postgres:
      # 保持现有配置，但端口改为只绑回环
      ports: ["127.0.0.1:10007:5432"]
  volumes:
    redis_data:
    postgres18_data:
  ```

- [ ] **0.3 让项目可标准安装（补全 `pyproject.toml`）**
  - **现状问题**：`ingestion/pyproject.toml` 目前为空，代码只能靠“在仓库根目录执行”来导入 `ingestion.src.*`。
  - **改造方式**：在**仓库根目录**新建 `pyproject.toml`，配置包发现规则与依赖：
  ```toml
  [project]
  name = "stock"
  version = "0.1.0"
  requires-python = ">=3.11"
  dependencies = ["baostock==0.9.3", "pandas==2.2.2", "prefect==3.9.0", "redis", "jsonschema"]

  [tool.setuptools.packages.find]
  include = ["ingestion*"]
  ```
  - 之后执行 `pip install -e .` 即可在任意工作目录导入 `ingestion.src...`。根目录的 `requirements.txt` 建议保留或删除二选一，避免维护两份依赖清单。

- [ ] **0.4 修正目录拼写错误（`pulisher` → `publisher`）**
  - 先全局搜索所有引用位置：
  ```bash
  grep -rn "pulisher" ingestion/ docs/ README.md
  ```
  - 使用 `git mv` 将 `ingestion/src/pulisher/` 重命名为 `ingestion/src/publisher/`。
  - 同步替换所有引用（至少涉及 `workflow/daily_tasks.py`、`tests/test_publish.py`、`tests/test_checkpoint.py` 及相关文档）。

- [ ] **0.5 整理测试目录与联调脚本**
  - 新建 `ingestion/tests/unit/`、`ingestion/tests/contract/`、`ingestion/tests/integration/`，并在各自目录下添加 `__init__.py`。
  - 将依赖真实 BaoStock/Redis 的脚本（如 `test_publish.py`、`test_checkpoint.py`）迁移到 `ingestion/scripts/`，并**去掉 `test_` 文件名前缀**，防止被 `unittest` 自动发现误跑。
  - 更新 `README.md` 中的测试命令为：`python -m unittest discover -s ingestion/tests/unit -t .`（按实际目录结构微调）。

- [ ] **0.6 记录架构决策（ADR）**
  - 在 `docs/adr/` 下为 **D1**、**D2**、**D4** 各写一页简短文档，包含：背景、备选方案、最终结论、日期。
  - 待 D1 拍板后，再回来更新 P3、P5 的语言实现细节。

### 阶段验收

- [ ] 全仓库搜索不到明文凭据：`grep -rniE "password\s*[=:]\s*['\"]?[^$\s{]" ingestion/ backend/` 与 `grep -rn "postgresql://.*:.*@" .` 均无真实凭据命中（只允许 `${...}` 占位符）
- [ ] 旧密码已在 Redis 与 PostgreSQL 上失效
- [ ] 在干净克隆的环境中：设置环境变量 → `pip install -e .` → 单元测试全部通过
- [ ] 执行 `docker compose up -d` 后，Redis 必须凭密码才能连接，且端口仅监听 `127.0.0.1`

## [ ] P1：契约落地到采集端

> **阶段目标**：`stock:daily` 流上的消息完全符合契约 v1；发布层改为批量、复用连接；契约拥有机器可校验的 JSON Schema。

### 任务清单

- [ ] **1.1 定义 JSON Schema 契约文件**
  - 新建 `docs/contracts/` 目录，放入 `daily_bar.v1.schema.json`（包含信封与载荷），后续再补充 `stock_basic`、`trade_calendar`、`batch_result` 的 Schema。
  - **重要说明**：Schema 中的 `additionalProperties: false` 仅用于**采集端自检**（抓拼写错误）。**消费者必须忽略未知字段**（契约第 8 节），不得在生产环境用严格版 Schema 校验。
  - 日线 Schema 参考结构：
  ```json
  {
    "$schema": "[https://json-schema.org/draft/2020-12/schema](https://json-schema.org/draft/2020-12/schema)",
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

- [ ] **1.2 实现信封（Envelope）与严格序列化**
  - 新建 `ingestion/src/model/envelope.py`，定义不可变数据类 `Envelope` 与严格序列化方法 `to_json()`：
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
  - **为什么改**：现有的 `RedisUtil.stream_add` 使用 `json.dumps(..., default=str)`，会把意外类型悄悄转成字符串从而掩盖契约错误；改为严格编码后，遇到未知类型会直接报错。

- [ ] **1.3 实现证券代码拆分工具**
  - 新建 `ingestion/src/utils/symbol_util.py`，将 `sh.600000` 拆分为 `("SSE", "600000")`：
  ```python
  _EXCHANGES = {"sh": "SSE", "sz": "SZSE"}

  def split_code(code: str) -> tuple[str, str]:
      prefix, _, symbol = code.partition(".")
      exchange = _EXCHANGES.get(prefix.lower())
      if exchange is None or len(symbol) != 6 or not symbol.isdigit():
          raise ValueError(f"无法识别的证券代码: {code!r}")
      return exchange, symbol
  ```

- [ ] **1.4 在 `DailyBar` 上新增载荷生成方法 `to_payload()`**
  - 修改 `ingestion/src/model/daily_bar.py`，在 `DailyBar` 类中新增 `to_payload()`：
    1. 调用 `split_code(self.code)` 获取 `exchange` 和 `symbol`。
    2. 通过 `asdict` 导出字典，移除 `code` 和 `source`，写入 `exchange` 和 `symbol`。
    3. `BaoDailyBar` 的额外字段（`turnover_rate`、`adjust_flag`、`trade_status`、`is_st`、估值字段等）会随 `asdict` 自动带出，无需额外处理。

- [ ] **1.5 重构发布层（批量发布与连接复用）**
  - **`publisher/message_publisher.py`**：将接口签名改为 `async publish(self, envelopes: Sequence[Envelope]) -> list[str]`。
  - **`utils/redis_util.py`**：新增 `stream_add_many(stream, items: Sequence[str]) -> list[str]`，内部使用 `pipeline(transaction=False)`，每 **500 条**执行一次；消息字段仍为 `{"data": <json>}`。
  - **`publisher/impl/redis_stream_publisher.py`**：改为持有**一个** `RedisUtil` 实例，提供 `async close()` 和异步上下文管理器；**删除** `transform()` 中“字符串转 JSON 失败只打 warning 就丢弃”的危险逻辑。
  - **`workflow/daily_tasks.py::stock_daily_publish`**：签名改为 `(bars, batch_id)`，构造 `Envelope(type="daily_bar", ...)` 后发布，并在任务内通过 `async with` 管理发布器生命周期。
  - **`workflow/daily_flow.py::stock_daily_flow`**：新增参数 `batch_id: str`，透传给发布任务。
  - **`workflow/daily_scheduler.py`**：每轮调度开始时生成 `batch_id = f"{source}-daily-{now:%Y%m%d-%H%M%S}"` 并传入流程。

- [ ] **1.6 编写样例生成脚本与最小验证消费者**
  - 新建 `ingestion/scripts/emit_contract_samples.py`：走真实代码路径（`BaoDailyBar` → `to_payload()` → `Envelope`）生成消息样例并写入 `docs/contracts/samples/`。**严禁手写样例**，防止与代码实现漂移。
  - 新建 `ingestion/scripts/read_stream.py`：最简消费者脚本，从 `stock:daily` 读取消息并用 Schema 校验，用于本阶段验收。

### 测试用例清单

| 测试层级 | 验证点 |
| --- | --- |
| 单元 | `split_code("sh.600000") == ("SSE","600000")`；`split_code("sz.000001") == ("SZSE","000001")`（保留前导零）；`split_code("bj.430047")` 抛出 `ValueError` |
| 单元 | `to_payload`：`Decimal("10.50")` → `"10.50"`；`volume=0` 与 `volume=None` 可区分；`Decimal("1E+2")` → `"100"` |
| 单元 | 编码器遇到 `set` 等未知类型抛 `TypeError`；载荷混入 `float` 时由契约 Schema 拦截失败 |
| 单元 | 使用假 Redis 发布 1200 条消息，断言 pipeline 执行 3 次（500 + 500 + 200） |
| 契约 | 用 `BaoDailyBar` 样本（正常日、停牌日）生成消息并通过 Schema 校验；故意缺少 `batch_id` 则校验失败 |

### 阶段验收

- [ ] 契约 v1（日线部分）与后端确认定稿，版本号记入 `MESSAGE_CONTRACT.md`
- [ ] 单元测试与契约测试全部通过
- [ ] 选取 3 只股票（含沪市、深市）跑一次真实流程，`read_stream.py` 读到的每条消息均通过 Schema 校验
- [ ] 同一批次的所有消息 `batch_id` 一致，且 `symbol` 前导零完整保留

## [ ] P2：采集端补齐

> **阶段目标**：采集端能发布四类消息（主数据、日历、日线、批次结果）；任务覆盖退市证券；单条坏数据不再拖垮整只股票；BaoStock 与 Redis 连接实现复用。
> **执行顺序**：分为 2A、2B、2C 三组，组间可交叉推进，但 **2A.0 的实测验证必须最先完成**。

### 2A 数据补齐：主数据、日历、退市股

- [ ] **2A.0 先做 BaoStock 实测验证（半天，结论决定后续改法）**
  - 编写一次性探测脚本 `ingestion/scripts/probe_bao_basic.py`，核实以下 4 个问题并将结论记录到 `docs/adr/` 或本计划中：

  | 待验证问题 | 验证方法 | 对后续设计的影响 |
  | --- | --- | --- |
  | `query_stock_basic` 是否返回已退市证券（`status` 为 0）？ | 统计返回行的 `status` 分布；挑一只已知退市股按代码单查 | 决定“包含退市股”能否仅靠去掉 `status == 1` 过滤实现 |
  | `type` 字段各取值的含义 | 统计 `type` 分布并对照官方文档 | 决定 `security_types` 过滤集合（当前仅取 `type == 1`） |
  | 交易日历是否包含当年未来日期 | 查询当年 12 月 31 日 | 决定日历发布的年份覆盖范围 |
  | 退市股的 `outDate` 是否总是有值 | 统计退市股中 `outDate` 为空的数量 | 决定任务生成时的日期裁剪是否可靠 |

- [ ] **2A.1 实现证券主数据发布**
  - 新建 `workflow/basic_flow.py`，实现 `stock_basic_flow(batch_id)`：拉取全量主数据 → 构造载荷 → 发布到 `stock:basic`。
  - 字段映射（契约 5.2）：`code` → `exchange` + `symbol`；`name` → `name`；`ipo_date` → `list_date`；`out_date` → `delist_date`；`security_type`、`status` 原样保留（`BaoStockBasic` 已有这些字段，无需改模型）。
  - 清理死代码：删除无调用方的 `BaoStock.fetch_basic`（未完成）和 `query_stock_basic`（返回 `None`），保留 `fetch_stock_basic`。
  - 调度方式：`stock_daily_scheduler` 每轮开头先运行 `stock_basic_flow`（每次全量发布，后端按 `(source, exchange, symbol)` 幂等更新）。

- [ ] **2A.2 任务生成包含退市股**
  - 修改 `workflow/daily_tasks.py::generate_tasks`：去掉 `stock.status == 1` 过滤，保留类型过滤并将类型集合配置化为 `collection.security_types = [1]`。
  - `TaskGenerator.generate_daily_tasks` 已使用 `ipo_date`、`out_date` 裁剪日期区间，无需大改；补充一条防御逻辑：**`ipo_date` 为空的证券不再静默按起始日期处理，而是记入批次报告并跳过**。

- [ ] **2A.3 实现交易日历发布**
  - 在 `TradeCalendarService` 中新增 `async publish_calendar(source, years)`：按年份（从 `collection.start_date` 所在年份到当前年份）调用 `get_calendar`，将 `{日期: 是否交易日}` 展开为 `trade_calendar` 消息发布到 `stock:calendar`。
  - 调度顺序：在 `stock_basic_flow` 之后、日线流程之前运行（整体顺序：**主数据 → 日历 → 日线 → 批次结果**）。
  - 异常处理：保留 `is_trading_day` 缺日期时抛错的严格行为，但在流程层捕获并写入批次报告，避免整轮任务崩溃。

### 2B 批次结果与失败语义

- [ ] **2B.1 实现批次报告（`BatchReport`）**
  - 新建 `workflow/batch_report.py`：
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
  - `expected_count` 统计所有实际运行任务的应有交易日数之和（被检查点判定“无需更新”的任务不计入）。
  - 流程内使用 `try/finally` 确保**无论成功或失败都会发布** `batch_result`。

- [ ] **2B.2 改造数据校验与去重逻辑**
  - `validate_daily` 改为返回 `(valid, rejected)`，其中 `rejected` 每项附带具体拒绝原因，不再只打日志后静默丢弃。
  - 去重时若发现“同键不同值”（例如同业务键但收盘价不同），仍保留首条，同时向 `warnings` 追加一条告警记录。
  - **删除** `daily_flow.py` 中 `len(validate) != len(deduplicate)` 就整批抛错的逻辑。

- [ ] **2B.3 抽离检查点决策函数（纯函数）**
  - 新建 `workflow/checkpoint_policy.py`，将“校验日期、决定检查点推进位置”的逻辑抽成纯函数 `decide(...)`，便于单元测试：
  ```python
  def decide(expected: list[date], published: set[date], rejected: set[date],
             latest: date, grace_days: int) -> Decision:
      """返回 new_end（检查点可推进到的最后日期，None 表示不推进）与 missing 列表。"""
  ```
  - 决策规则如下（新增 `collection.upstream_grace_days = 3`，用于区分“上游暂未产出”与“永久缺失”）：

  | 场景 | 发布行为 | 检查点推进 | `missing` 记录 |
  | --- | --- | --- | --- |
  | 窗口内所有应有交易日都有行情 | 全部发布 | 推进到窗口末日 | 无 |
  | 个别日期校验被拒 | 发布其余数据 | 推进（已解释，不卡死） | 该日期，`VALIDATION_FAILED` |
  | 拉取抛异常（重试后仍失败） | 不发布 | **不推进** | 窗口内每个应有日期，`FETCH_FAILED` |
  | 应有交易日上游未返回，且在 `latest - grace_days` 内 | 发布已有数据 | 推进到该日**之前**一天 | 该日期，`UPSTREAM_EMPTY`（下轮重试） |
  | 应有交易日上游未返回，且早于 `latest - grace_days` | 发布已有数据 | 越过该日继续推进 | 该日期，`UPSTREAM_EMPTY`（视为确无数据） |
  | 窗口内没有任何交易日 | 不发布 | **推进**（修复原 `continue` 导致每轮重复判断的问题） | 无 |
  | 返回了窗口外或非交易日行情 | 不发布这些数据 | 不影响 | 记入 `warnings` |

- [ ] **2B.4 同步新增配置项**
  - 在 `config.toml` 与 `config.py` 校验逻辑中新增：`collection.security_types`、`collection.upstream_grace_days`、`collection.request_delay_seconds`（两只股票间的请求间隔，默认 `0`，预留限流旋钮）。

### 2C 会话与连接复用

- [ ] **2C.1 实现 BaoStock 会话复用**
  - **现状问题**：目前每只股票任务、每次查日历都会新建 `BaoStock` 并登录/登出，全市场运行时登录次数爆炸。
  - **改造方案**：
    1. 新建 `source/bao/session.py`，提供 `BaoSession` 上下文管理器（进入时登录一次，退出时登出）。
    2. `BaoStock.__init__` 不再执行登录，删除 `__del__`；日线、主数据、日历均在同一个 `BaoSession` 内调用。
    3. `StockSourceFactory` 对同一 `source` 缓存实例；遇到登录或网络类异常时清除缓存并重登一次，其余交由 Prefect 重试机制。
    4. **注意线程安全**：`baostock` 登录状态为模块级全局变量（非线程安全），需保持 `scheduler.concurrency_limit = 1` 串行执行。

- [ ] **2C.2 优化 Redis 检查点连接复用（P2 后期可选）**
  - 目前 `load_checkpoint` / `save_checkpoint` 每次均新建并关闭连接，可在 P2 后期合并为一个流程级共享客户端（优先级低于 P1 已完成的发布层复用）。

### 测试用例清单

| 测试层级 | 验证点 |
| --- | --- |
| 单元 | `generate_tasks`：包含有 `out_date` 的退市股且日期裁剪到 `out_date`；`ipo_date` 为空时跳过并记录 |
| 单元 | `decide()`：覆盖决策表中每一行场景，包含缺失日恰好落在宽限期边界的用例 |
| 单元 | `validate_daily`：混入 1 条非法数据时，`valid` 少 1 条、`rejected` 多 1 条且带原因 |
| 单元 | 去重“同键不同值”：保留首条并产生一条 warning |
| 单元 | `BatchReport.status()`：无缺失 → `SUCCESS`；有缺失 → `PARTIAL`；全失败 → `FAILED` |
| 集成 | 用假数据源（不联网）跑完整流程到真实 Redis：覆盖正常股、单条坏数据股、拉取失败股、退市股，断言四类消息均发布且通过 Schema |
| 故障注入 | 发布 300 条后强杀进程并重启重跑：检查点未推进，重发后消费端按唯一键只保留一份（与 P3 联调） |

### 阶段验收

- [ ] 2A.0 的 4 个实测结论已归档记录
- [ ] 小范围（含 1 只退市股、1 只 ST 股）跑通后，独立消费者能读到四类消息，且 `batch_result` 中的 `expected_count`、`published_count` 与实际收到条数一致
- [ ] 单条坏数据不再导致整只股票失败，批次结果中可查到对应的 `VALIDATION_FAILED` 记录
- [ ] 查看日志确认全流程 BaoStock 仅登录 1 次
- [ ] 当 `task_limit > 0` 时，批次结果的 `limited_by_config` 为 `true`

## [ ] P3：后端消费者与落库

> **阶段目标**：消费四类 Redis Stream 并幂等写入 PostgreSQL；能够准确回答“某个交易日是否采齐”；提供前端所需的最小只读 API。
> *注：本阶段设计不绑定具体编程语言（Spring Boot / Python 差异见 3.7）。*

### 任务清单

- [ ] **3.1 创建 PostgreSQL 数据库表结构（Schema）**
  - 迁移文件命名：Flyway 使用 `V1__market_base.sql`，Alembic 使用初始 revision，SQL 内容完全一致。
  - **关键设计原则**：
    - **日线表不设指向 `instrument` 的外键**：四个流到达顺序不固定，强外键会导致先到的日线被拒绝；引用完整性改为在覆盖率计算时核查。
    - **`batch_missing` 外键指向 `ingestion_batch`**：处理 `batch_result` 时需在同一事务中先写批次表、再写缺失明细。
    - **事实层与对外层分离**：`daily_observation` 保留各来源原始观测；`daily` 只保留按优先级选中的那一份。虽然当前只有 `bao` 来源，但提前建好分层以便后续平滑接入新来源。
    - **估值字段暂不进 `daily`**：估值与市值计划放入独立的 `market_daily_metric`（ROADMAP 4.1），目前先保存在 `daily_observation`。
  - 建表 SQL：
  ```sql
  CREATE SCHEMA IF NOT EXISTS market;

  -- 来源优先级：数值越小优先级越高（SSE/SZSE 官方 10，BaoStock 50）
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

  -- 对外行情层（canonical）：每个 (exchange, symbol, trade_date, adjust_flag) 仅一行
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
    known_gap   int NOT NULL,      -- 采集端已报告缺失（有 reason）
    unknown_gap int NOT NULL,      -- 既没数据也没有任何说明
    computed_at timestamptz NOT NULL,
    PRIMARY KEY (trade_date, adjust_flag)
  );
  ```

- [ ] **3.2 实现 Redis Stream 消费算法**
  - **消费参数**：消费组 `backend-market`（四个流各建一次 `XGROUP CREATE <stream> <group> 0 MKSTREAM`）、消费者名 `<hostname>-<pid>`、单次读取 `500` 条、阻塞 `1000 ms`、接管空闲阈值 `60000 ms`、接管检查间隔 `30 s`、最大投递次数 `5`（超限进死信 `<流>:dlq`）。
  - **消费主循环**：
  ```text
  loop:
      msgs = XREADGROUP GROUP g c COUNT 500 BLOCK 1000 STREAMS <四个流> > > > >
      每 30 秒:  msgs += XAUTOCLAIM <流> g c 60000 0-0 COUNT 500     # 接管已死消费者的未确认消息

      for m in msgs:
          若 m 的投递次数 > 5:  送死信, 确认, 跳过
          解析 JSON + 校验信封/载荷/唯一键字段
          失败 → XADD <流>:dlq (original_id, data, error); XACK; 跳过

      rows = 按唯一键去重,同键保留 published_at 最大者
      try:
          BEGIN
            按类型批量 upsert(见 3.3)
          COMMIT
      except 数据库不可用/超时:
          退避等待后重试;不确认
      except 数据错误(类型、约束):
          二分或逐条重试,把真正的坏消息送死信并确认,其余正常提交

      XACK 已提交的 id;  XDEL 这些 id                          # 只有一个消费组，确认后可安全删除
  ```
  - **两个必避的坑**：
    1. **提交前内存去重**：PG 不允许在一条 `INSERT ... ON CONFLICT DO UPDATE` 中两次修改同一行，因此提交前必须按唯一键去重并保留 `published_at` 最大者。
    2. **先提交、后确认**：严禁在事务提交前 `XACK`，否则崩溃会丢数据；先提交再 `XACK`，即使期间崩溃也只会重复投递，幂等写入无副作用。

- [ ] **3.3 实现各表 Upsert 规则**
  - **来源事实层 (`daily_observation`)**：仅当新消息的 `published_at` 严格大于库内时间时覆盖（同时间戳重放为空操作）：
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
  - **对外行情层 (`daily`)**：优先级数值小者胜出；同优先级时较新的 `published_at` 胜出：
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
  - **`instrument` 与 `trade_calendar`**：同样以 `published_at` 为版本，较旧不覆盖较新。

- [ ] **3.4 实现批次结果入库与覆盖率计算**
  - 收到 `batch_result` 时在同一事务中完成：upsert `ingestion_batch` → 先删后插该批次的 `batch_missing` → 对 `date_start..date_end` 重算 `coverage_daily`。
  - 覆盖率按“日历 × 主数据”推出应有集合（不依赖易变的 `batch_id`）：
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
  - **“采齐”状态定义**（写入代码注释与 API 文档）：
    - `COMPLETE`：`unknown_gap = 0` 且 `known_gap = 0`
    - `GAPS_KNOWN`：`unknown_gap = 0` 且 `known_gap > 0`（所有缺口均有记录原因）
    - `INCOMPLETE`：`unknown_gap > 0`（存在既无数据也无说明的缺口）
  - 另设夜间定时任务，对最近 30 个交易日重算覆盖率，刷新补采后的数据状态。

- [ ] **3.5 实现前端所需的最小只读 API**
  - 实现前先对照前端 `frontend/src/api.js` 与组件确认响应字段名；建议路径采用 `SSE.600000` 形式或增加 `exchange` 参数，避免 6 位代码跨交易所歧义。
  - 最小接口集合：

  | 接口 | 数据来源 |
  | --- | --- |
  | `GET /health` | 进程存活 + 数据库连通 |
  | `GET /api/instruments?q=&page=` | `market.instrument` |
  | `GET /api/instruments/{symbol}` | `market.instrument` |
  | `GET /api/instruments/{symbol}/daily?before=&limit=750` | `market.daily`（按 `trade_date` 倒序分页） |
  | `GET /api/market/overview` | `market.daily` 最新交易日汇总 |
  | `GET /api/coverage?from=&to=` | `market.coverage_daily`（运维用） |

  - 日线查询 SQL 形状：
  ```sql
  SELECT trade_date, open, high, low, close, pre_close, volume, amount, pct_change, trade_status, chosen_source
  FROM market.daily
  WHERE exchange = $1 AND symbol = $2 AND adjust_flag = 3 AND trade_date < $3
  ORDER BY trade_date DESC LIMIT $4;
  ```

- [ ] **3.6 隔离后端迁移与配置**
  - 后端独占 `market.*` 的迁移与 schema 所有权，采集端配置中不再出现 PostgreSQL。
  - 后端配置（`DATABASE_URL`、`REDIS_*`、消费组名、阈值）统一走环境变量或后端配置文件。

- [ ] **3.7 确认 D1 后按对应语言落地（Spring Boot vs Python）**

  | 对比维度 | Spring Boot | Python |
  | --- | --- | --- |
  | **Redis Stream 消费** | Spring Data Redis (`StreamMessageListenerContainer`) 或 Lettuce `XREADGROUP` | `redis-py` asyncio 的 `xreadgroup` / `xautoclaim` |
  | **批量 Upsert** | `JdbcTemplate.batchUpdate` 或 `NamedParameterJdbcTemplate` | `asyncpg` 的 `executemany` 或 `psycopg` 的 `execute_values` |
  | **数据库迁移** | Flyway | Alembic |
  | **Web API** | Spring MVC | FastAPI |
  | **对计划的影响** | Java 提前到 M1；需同步更新 `backend/java` README 与 ROADMAP 3.3/3.4 | `backend/python/` 即落点，ROADMAP 分工基本不变 |
  | **回测读取行情** | 通过 API 或只读数据库角色 | 同进程可复用查询代码，但仍建议走只读角色 |

### 测试用例清单

| 测试层级 | 验证点 |
| --- | --- |
| 单元 | 消息解析：缺 `batch_id`、`symbol` 非 6 位数字、`schema_version` 不支持 → 判为坏消息 |
| 单元 | 内存去重：同键两条保留 `published_at` 较大者 |
| 集成 | **重放幂等**：同一批 1000 条消息投递两遍，`daily_observation` 与 `daily` 行数不变 |
| 集成 | **旧不覆盖新**：先发 `T2`，再发 `T1 < T2` 的同键记录，库里仍保留 `T2` |
| 集成 | **来源优先级**：同键先写 `bao`(50) 再写 `sse`(10)，`daily` 保留 `sse`；反序结果一致 |
| 集成 | **同批同键去重**：单批次内出现同键两条，不触发 PG “不能两次修改同一行”报错 |
| 集成 | **覆盖率统计**：构造 3 只证券 × 2 个交易日，删 1 行并登记 `batch_missing` → `known_gap = 1`；再删 1 行不登记 → `unknown_gap = 1` |
| 故障注入 | 事务提交后、确认前杀掉消费者 → 重启重投后无重复、无丢失 |
| 故障注入 | 数据库停机 → 消息保持未确认，恢复后自动继续，无死信 |
| 故障注入 | 混入 1 条类型错误的坏消息 → 坏消息进 `<流>:dlq`，同批其余消息正常入库 |
| 故障注入 | 杀掉消费者进程 → 另一实例在空闲阈值后通过 `XAUTOCLAIM` 接管未确认消息 |

### 阶段验收

- [ ] 迁移脚本可在空库上一次执行成功
- [ ] 上述所有集成与故障注入测试全部通过
- [ ] 消费 P2 产出的小范围数据后，`coverage_daily` 状态符合预期
- [ ] 前端能够读取最小 API 数据并成功渲染 K 线图
- [ ] 消费完成后，Redis Stream 的 `XLEN` 回落到接近 `0`（确认后删除生效）

## [ ] P4：历史回填

> **阶段目标**：全市场（含退市股）历史日线入库，生成覆盖率报告，并通过抽样人工核对。

### 任务清单

- [ ] **4.1 新增回填专用配置与 `"today"` 日期解析**
  - **为什么改**：现有的 `interval_days = 90` 会让 1990 年至今的股票拆出 ~140 个请求窗口，回填必须用大窗口。
  - 修改 `config.py`：
    1. 将 `CONFIG_PATH` 改为读取 `Path(os.environ.get("INGESTION_CONFIG", <默认路径>))`。
    2. 支持 `end_date = "today"`（按 `scheduler.timezone` 解析为当天日期，这也是 P6 日更的必要条件）。
  - 新建 `ingestion/config.backfill.toml`：`start_date = "1990-12-19"`、`end_date = "today"`、`interval_days = 3650`、`task_limit = 0`。
  - 运行命令：`INGESTION_CONFIG=ingestion/config.backfill.toml python -m ingestion.src.workflow.daily_scheduler`（回填期间改为一次性运行，关闭 5 分钟 cron）。

- [ ] **4.2 实现采集端背压控制**
  - 为防止采集端写入过快导致消费者积压、撑爆 Redis 内存，每只股票发布前检查流长度：
  ```python
  def wait_for_capacity(redis, stream, max_len, resume_len, poll_seconds):
      if xlen(stream) <= max_len: return
      while xlen(stream) > resume_len: sleep(poll_seconds)
  ```
  - 默认配置：`backpressure.max_stream_len = 200000`、`resume_len = 50000`、`poll_seconds = 5`（依赖 P3 的“确认后删除”使 `XLEN` 下降）。

- [ ] **4.3 执行 20 只典型样本试点**
  - 不要随便取前 20 只，而是覆盖以下 6 类典型股票，并记录单股耗时、消息数与 BaoStock 请求数以推算全量耗时：
    - 1990 年代老股（验证长历史窗口）
    - 已退市股（验证 `out_date` 裁剪与退市前最后一日）
    - 当前 ST / 曾经 ST（验证 `is_st`）
    - 近一年新上市（验证 `ipo_date` 裁剪）
    - 长期停牌股（验证 `trade_status = 0` 与 `null` 成交量）
    - 科创板、创业板各若干（验证不同板块）

- [ ] **4.4 分批执行全量回填**
  - 按交易所或代码区间分批跑完，每批结束后检查 `coverage_daily`。
  - 若中途中断，直接重跑即可（检查点会自动跳过已完成窗口）。

- [ ] **4.5 掌握单只/局部股票重采操作**
  - 检查点键格式为 `stock:checkpoint:bao:daily:<code>:3`（如 `sh.600000`）。删除对应键即可从头重采，后端幂等不会产生重复行：
  ```bash
  redis-cli -p 16379 -a "$REDIS_PASSWORD" --scan --pattern 'stock:checkpoint:bao:daily:sh.6000*'
  redis-cli -p 16379 -a "$REDIS_PASSWORD" DEL stock:checkpoint:bao:daily:sh.600000:3
  ```

- [ ] **4.6 记录容量与耗时评估**
  - **总行数**：约 5000 只证券 × 平均上市交易日数（千万行量级）。
  - **Redis 流量**：总计数 GB，受背压控制，任一时刻 Redis 内存中仅保留几十万条。
  - **数据库体积**：试点后用 `pg_total_relation_size('market.daily_observation')` 除以试点行数外推全量（`daily` 约再加一倍）。
  - **耗时估算**：试点平均耗时 × 证券总数（若触发 BaoStock 限流，则调大 `request_delay_seconds`）。

- [ ] **4.7 抽样核对数据准确性**
  - 随机抽取 20 个 `(证券, 交易日)` 数据点，与交易所官网或另一独立来源人工核对开/高/低/收与成交量，结果归档至 `docs/verification/backfill-YYYYMMDD.md`。

### 阶段验收

- [ ] 20 只样本试点通过，已记录耗时外推结果
- [ ] 全量回填完成，所有批次的 `batch_result` 均已入库
- [ ] 近 3 年每个交易日 `unknown_gap = 0`
- [ ] 全历史范围内 `unknown_gap` 占比低于明确阈值（建议暂定 **0.5%**，需最终确认），并按年份列出剩余缺口
- [ ] 每条 `known_gap` 都有 `reason`；所有 `FETCH_FAILED` 缺口已补采清零
- [ ] 抽样 20 个数据点核对一致，或不一致项已查明原因

## [ ] P5：复权因子与公司行为

> **阶段目标**：能够从不复权价格推导出复权价格，并与数据源自带的前复权价格交叉校验通过。

### 任务清单

- [ ] **5.0 先做 BaoStock 复权与分红接口实测验证**
  - 对 3 只有过分红送转的股票调用以下接口，打印字段并确认假设（结论确定后再定稿契约，新增消息类型不升主版本）：

  | 待核实假设 | 验证方式 |
  | --- | --- |
  | `query_adjust_factor(code, start_date, end_date)` 返回除权除息日与前/后复权因子 | 实测打印字段与取值 |
  | `query_dividend_data(code, year, yearType)` 返回分红送转明细 | 同上 |
  | 因子的数学语义（乘以不复权价得哪种复权价、两除权日间是否恒定） | 用 `adjustflag=2` 日线收盘价反推验证（见 5.4） |

- [ ] **5.1 定稿并写入两类新消息定义（草案待 5.0 后修订）**
  - **`adjust_factor`（流 `stock:adjust`）**：唯一键 `(source, exchange, symbol, effective_date)`，包含 `effective_date`（除权除息日）、`fore_factor`（前复权因子）、`back_factor`（后复权因子）、`factor`（综合因子，若有）。
  - **`corporate_action`（流 `stock:action`）**：唯一键 `(source, exchange, symbol, ex_date, action_type)`，包含 `ex_date`、`action_type`（现金分红/送股/转增/配股等）、每股派息、送转比例等（具体字段待 5.0 后定稿）。

- [ ] **5.2 采集端适配新数据集**
  - 新增模型 `AdjustFactor` 和 `CorporateAction`，并登记到 `ModelMapper.MAPPINGS` 与 `constant/dict.py` 的字段映射中（未登记会抛 `No mapping found`）。
  - 新增数据集 `adjust` 和 `action`，复用日线流程骨架（检查点键如 `stock:checkpoint:bao:adjust:<code>`，窗口推进与批次报告语义完全一致）。

- [ ] **5.3 后端新增表结构与复权价视图**
  - 新增表 `market.adjust_factor`（主键 `source, exchange, symbol, effective_date`）与 `market.corporate_action`。
  - 创建复权价查询视图（语义以 5.0 结论为准，取每个交易日当天生效的最新因子与不复权价相乘）：
  ```sql
  -- 示意：具体乘法逻辑以 5.0 实测结论为准
  SELECT d.*, d.close * f.fore_factor AS close_qfq
  FROM market.daily d
  LEFT JOIN LATERAL (
    SELECT fore_factor FROM market.adjust_factor a
    WHERE a.exchange = d.exchange AND a.symbol = d.symbol AND a.effective_date <= d.trade_date
    ORDER BY a.effective_date DESC LIMIT 1
  ) f ON true
  WHERE d.adjust_flag = 3;
  ```

- [ ] **5.4 编写交叉校验集成测试（核心可信度验证）**
  - 选取 20 只样本股，各取一段区间同时采集 `adjust_flag=3`（不复权）与 `adjust_flag=2`（前复权），在 `ingestion/tests/integration/` 中写入断言：
    - `|不复权收盘价 × 因子 − 来源前复权收盘价| / 来源前复权收盘价 < 1e-4`（容差可按实测分布微调）。

### 阶段验收

- [ ] 5.0 实测结论已记录，契约文档已并入 `adjust_factor` 与 `corporate_action`
- [ ] 交叉校验集成测试在 20 只样本上全部通过
- [ ] 覆盖率完整：有过除权除息的股票，其因子序列无缺口（相邻因子日期落在已知分红记录上）
- [ ] 重放同一批因子消息，数据库内无重复记录

## [ ] P6：自动日更与监控

> **阶段目标**：无需打开开发电脑，每个交易日自动完成数据更新，任何异常都能及时发现与处理。

### 任务清单

- [ ] **6.1 切换为正式日更配置**

  | 配置项 | 建议值 | 说明 |
  | --- | --- | --- |
  | `scheduler.cron` | `0 19 * * 1-5` | 周一至周五收盘后；节假日由日历判定无交易日后自然跳过 |
  | `scheduler.timezone` | `Asia/Shanghai` | 保持不变 |
  | `collection.data_delay_days` | 先设为 `1` | 保守起步，观察出当日数据最早可取时间后再考虑改为 `0` 并前移 cron |
  | `collection.end_date` | `"today"` | 依赖 4.1 实现 |
  | `collection.task_limit` | `0` | 取消调试条数限制 |
  | `collection.interval_days` | `90` | 日更窗口 |

- [ ] **6.2 部署常驻运行环境（D4）**
  - 在常开机器上使用同一份 Docker Compose 管理以下 4 个核心进程，并均配置 `restart: unless-stopped`：
    - `redis`（开启 AOF）
    - `postgres`
    - `backend`（消费者 + API）
    - `scheduler`（Prefect `serve` 进程）

- [ ] **6.3 实现监控指标与告警健康接口**
  - 第一版由后端提供 `GET /api/health/ingestion` 接口返回以下 7 项指标当前值与异常状态，并输出到日志（邮件/Webhook 通知渠道后续补充，不阻塞本阶段）：

  | 监控项 | 数据来源 | 告警条件 | 含义 |
  | --- | --- | --- | --- |
  | 流积压 | `XLEN stock:daily` | 持续 10 分钟高于阈值 | 消费者变慢或挂掉 |
  | 未确认消息 | `XPENDING` | 存在超 5 分钟未确认消息 | 消费者卡死 |
  | 死信队列 | `XLEN <流>:dlq` | 大于 `0` | 存在无法处理的坏消息 |
  | 最新交易日覆盖率 | `coverage_daily` | 次日 09:00 仍为 `INCOMPLETE` | 采集未跑或失败 |
  | 批次状态 | `ingestion_batch` | 非 `SUCCESS` | 存在部分或全部缺失 |
  | 批次缺失 | 计划运行后 26 小时 | 无新 `batch_result` | 调度器挂掉 |
  | 日历缺口 | `trade_calendar` | 未来 30 天内无日历数据 | 日历发布失败 |

- [ ] **6.4 编写运维手册（`docs/RUNBOOK.md`）**
  - 每个故障场景均需写清**症状、判断方法、操作步骤、验证方法**，至少涵盖以下 6 个场景：
    1. **补采某只股票或某段日期**：删除对应检查点键 → 重跑（后端幂等）。
    2. **处理死信**：读取 `<流>:dlq` → 区分数据问题或代码问题 → 修复后将原消息重新 `XADD` 回主流。
    3. **Redis 数据丢失**：流仅作传输通道，清掉检查点重采即可，后端已落库数据不受影响。
    4. **来源更正历史行情**：采集端重发（携带更新的 `published_at`），后端自动覆盖。
    5. **新增数据源**：实现 `StockSource`、登记 `ModelMapper`/`HandlerFactory`、在 `source_priority` 新增一行。
    6. **消费者崩溃重启**：依赖 `XAUTOCLAIM` 自动接管，无需手工干预，只需检查死信与积压。

- [ ] **6.5 执行连续 5 个交易日观察**
  - 每天记录下表，**期间必须至少包含一个节假日前后的交易日**：

  | 日期 | 应有交易日数 | 批次状态 | `unknown_gap` | `known_gap` | 死信数 | 备注 |
  | --- | --- | --- | --- | --- | --- | --- |
  | | | | | | | |

### 阶段验收

- [ ] 连续 5 个交易日无人工干预，每日批次均为 `SUCCESS` 或 `PARTIAL`（缺口均有原因），且 `unknown_gap = 0`
- [ ] 观察期包含一次节假日，日历与检查点跳过行为符合预期
- [ ] 故障演练通过：刻意停掉消费者 1 小时再恢复，告警正常触发且恢复后数据无缺失
- [ ] `docs/RUNBOOK.md` 中的每个场景均已实际演练验证过一遍

## M1 最终完成定义

对应 ROADMAP 第 7 节，以下条件全部满足才算 M1 完成：

- [ ] P0–P6 各阶段验收项全部勾选完成
- [ ] 任意一只正常 A 股（含退市股）均可通过 API 查到其全部历史日线
- [ ] 任意一个交易日均可通过 `coverage_daily` 回答“是否采齐、缺什么、为什么缺”
- [ ] 复权价可由不复权价与因子推出，并通过交叉校验
- [ ] 采集端代码与配置中不含任何数据库依赖，也不含任何明文凭据
- [ ] 文档中所有 `[设计中]` 标注已更新为实际状态

## 附：核心风险与未知项

以下假设需在对应阶段最开头通过实测确认：

| 风险 / 未知项 | 确认阶段 | 若假设不成立的应对方案 |
| --- | --- | --- |
| BaoStock 主数据是否包含退市证券 | P2（2A.0） | 另找退市名单来源，或接入 SSE/SZSE 官方主数据（D2） |
| BaoStock 的请求频率限制 | P4 试点 | 调大 `request_delay_seconds`，接受回填耗时变长 |
| 当日数据最早可取时间 | P6 观察期 | 保持 `data_delay_days = 1` |
| 复权因子的语义与字段 | P5（5.0） | 修订 5.1 消息定义与 5.3 复权视图 |
| 数据量估算偏差 | P4 试点 | 调整 Redis 与 PostgreSQL 的磁盘、内存规划 |
| **BaoStock 是当前唯一来源** | 贯穿全程 | 无法做多源交叉验证；P4 之后需启动长期多数据源调研 |
| Redis 单点运行 | P6 | 开启 AOF 且流仅作传输通道，最坏情况为重采，暂不需要高可用 |

## 附：各阶段新增与修改文件一览（用于拆 Issue）

| 阶段 | 新增文件 | 修改文件 |
| --- | --- | --- |
| **P0** | `pyproject.toml`（根）、`docs/adr/*`、`ingestion/scripts/`、`ingestion/tests/{unit,contract,integration}/` | `utils/redis_util.py`、`pulisher/impl/redis_stream_publisher.py`（含目录改名）、`.env.example`、compose、README |
| **P1** | `model/envelope.py`、`utils/symbol_util.py`、`docs/contracts/*.schema.json`、`scripts/emit_contract_samples.py`、`scripts/read_stream.py` | `model/daily_bar.py`、`publisher/*`、`utils/redis_util.py`、`workflow/daily_tasks.py`、`daily_flow.py`、`daily_scheduler.py` |
| **P2** | `workflow/basic_flow.py`、`workflow/batch_report.py`、`workflow/checkpoint_policy.py`、`source/bao/session.py`、`scripts/probe_bao_basic.py` | `workflow/daily_tasks.py`、`daily_flow.py`、`services/trade_calendar_service.py`、`source/bao/bao_stock.py`、`source/stock_source_factory.py`、`config.toml`、`config.py` |
| **P3** | 后端工程、迁移脚本 `V1__market_base.sql`、消费者、API、监控任务 | 无（采集端不动） |
| **P4** | `config.backfill.toml`、背压函数、`docs/verification/*` | `config.py`、`daily_flow.py` |
| **P5** | `AdjustFactor`/`CorporateAction` 模型、`adjust`/`action` 流程、后端表与视图、交叉校验测试 | `factories/model_mapper.py`、`constant/dict.py`、`MESSAGE_CONTRACT.md` |
| **P6** | `docs/RUNBOOK.md`、`/api/health/ingestion`、生产 compose | `config.toml` |