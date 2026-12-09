# 消息契约 · 采集端 ⇄ 后端

> 状态:**v1 草案**。第 2 节列出了与当前实现尚未对齐的地方,后端据此开发前请先确认。
> 适用分支:`dev` · 最后更新:2026-12-09
> 采集端与后端只通过本契约耦合。

## 1. 传输约定

| 项 | 约定 |
| --- | --- |
| 通道 | Redis Stream。每条消息只有一个字段 `data`,值为 JSON 字符串(与当前实现一致)。 |
| 流名称 | `stock:daily`(日线,**已有**);`stock:basic`(证券主数据)、`stock:calendar`(交易日历)、`stock:batch`(批次结果)均为 **新增**。 |
| 死信 | 无法处理的消息进入 `<流名称>:dlq`,保留原始 `data` 并附失败原因。 |
| 消费组 | 建议名称 `backend-market`。 |
| 投递语义 | **至少一次**。采集端发布中途失败后重试会重发已发布部分。 |
| 顺序 | 不保证跨消息顺序。消费者不得依赖到达顺序。 |
| 编码 | UTF-8。 |

## 2. 与当前实现的对齐状态

**日线消息已按契约实现**:信封(`schema_version`、`type`、`source`、`batch_id`、`published_at`、`payload`)、`code` 拆为 `exchange` 与 `symbol`、`volume` 为整数、`frequency` 固定为 `d`。契约测试见 `ingestion/tests/contract/`。

**尚未对齐**(开发中,之后统一):

- 证券基础信息:契约字段为 `list_date`、`delist_date`,流名为 `stock:basic`;当前实现是 `ipo_date`、`out_date`,流名 `stock-basic-data`。
- 交易日历、批次结果:尚未发布。
- 周线、月线、分钟线:抓取层已支持,但契约里还没有对应的消息定义(`frequency` 目前只允许 `d`)。共用消息流的话,唯一键里需要加入频率,分钟线还需要时间。

目前没有消费者,所以不需要兼容层,哪一边改都可以。

## 3. 信封

```json
{
  "schema_version": 1,
  "type": "daily_bar",
  "source": "bao",
  "batch_id": "bao-daily-20261203-0001",
  "published_at": "2026-12-03T18:30:00+08:00",
  "payload": { }
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `schema_version` | int | 契约主版本。见第 8 节。 |
| `type` | string | `daily_bar` / `stock_basic` / `trade_calendar` / `batch_result` |
| `source` | string | 数据来源,当前只有 `bao` |
| `batch_id` | string | 一次采集批次的标识,同一批次的所有消息相同 |
| `published_at` | string | ISO 8601,带时区。**同时作为"版本"**:同一唯一键出现多条时,`published_at` 最大者为最新有效记录 |
| `payload` | object | 各类型的载荷,见下 |

## 4. 值的编码规则

- **价格、金额、比率**:JSON **字符串**(Decimal),例如 `"7.2000"`,避免浮点误差。
- **成交量**:JSON 整数,单位股。
- **日期**:`YYYY-MM-DD` 字符串。
- **布尔**:JSON `true` / `false`。
- **`null` 表示来源未提供;`0` 表示真实的零。** 两者必须保持区分,采集端不得把 `null` 填成 `0`。
- 采集端不改写来源返回的值,停牌日的字段以来源返回为准,是否停牌看 `trade_status`。

## 5. 载荷

### 5.1 `daily_bar`(流 `stock:daily`)

**唯一键:`(source, exchange, symbol, trade_date, adjust_flag)`**

| 字段 | 类型 | 可空 | 当前已有 | 说明 |
| --- | --- | --- | --- | --- |
| `exchange` | string | 否 | 新增 | `SSE` / `SZSE`。由 BaoStock 的 `sh` / `sz` 前缀映射 |
| `symbol` | string | 否 | 新增 | 6 位代码,保留前导零 |
| `trade_date` | date | 否 | 是 | 交易日 |
| `frequency` | string | 否 | 是 | 日线固定为 `d`，v1 新增可选字段，旧消息可省略 |
| `adjust_flag` | int | 否 | 是 | 复权口径:1 后复权,2 前复权,3 不复权。当前只采集 3 |
| `open` / `high` / `low` / `close` | decimal | 否 | 是 | 元/股 |
| `pre_close` | decimal | 是 | 是 | 前收盘价,元/股 |
| `volume` | int | 是 | 是 | 成交量,股。停牌日可能为 `null` |
| `amount` | decimal | 是 | 是 | 成交额,元。停牌日可能为 `null` |
| `pct_change` | decimal | 是 | 是 | 涨跌幅,% |
| `turnover_rate` | decimal | 是 | 是 | 换手率,% |
| `trade_status` | int | 是 | 是 | 1 正常交易,0 停牌 |
| `is_st` | bool | 是 | 是 | 是否 ST |
| `pe_ttm` / `pb_mrq` / `ps_ttm` / `pcf_ncf_ttm` | decimal | 是 | 是 | 估值指标。是否拆为独立的 metric 消息待定 |

示例(**示例数据,非真实行情**):

```json
{
  "schema_version": 1,
  "type": "daily_bar",
  "source": "bao",
  "batch_id": "bao-daily-20261203-0001",
  "published_at": "2026-12-03T18:30:00+08:00",
  "payload": {
    "exchange": "SSE",
    "symbol": "600000",
    "trade_date": "2023-01-03",
    "adjust_flag": 3,
    "frequency": "d",
    "open": "10.00", "high": "10.20", "low": "9.90", "close": "10.10",
    "pre_close": "10.00",
    "volume": 1234500,
    "amount": "12467250.00",
    "pct_change": "1.0000",
    "turnover_rate": "0.3000",
    "trade_status": 1,
    "is_st": false,
    "pe_ttm": null, "pb_mrq": null, "ps_ttm": null, "pcf_ncf_ttm": null
  }
}
```

停牌日示例(来源未提供成交量,故为 `null` 而非 `0`):

```json
{
  "exchange": "SZSE", "symbol": "000004", "trade_date": "2023-01-04", "adjust_flag": 3, "frequency": "d",
  "open": "10.10", "high": "10.10", "low": "10.10", "close": "10.10", "pre_close": "10.10",
  "volume": null, "amount": null, "pct_change": null, "turnover_rate": null,
  "trade_status": 0, "is_st": false,
  "pe_ttm": null, "pb_mrq": null, "ps_ttm": null, "pcf_ncf_ttm": null
}
```

### 5.2 `stock_basic`(流 `stock:basic`)`[设计中]`

**唯一键:`(source, exchange, symbol)`**

| 字段 | 类型 | 可空 | 说明 |
| --- | --- | --- | --- |
| `exchange` / `symbol` | string | 否 | 同上 |
| `name` | string | 是 | 证券简称 |
| `security_type` | int | 是 | 来源的证券类型。当前采集只取 `1`(股票) |
| `list_date` | date | 是 | 上市日 |
| `delist_date` | date | 是 | 退市日,在市为 `null` |
| `status` | int | 是 | 上市状态。当前采集只取 `1`(在市) |

**必须包含已退市证券。** 否则历史回填与回测会有幸存者偏差。

### 5.3 `trade_calendar`(流 `stock:calendar`)`[设计中]`

**唯一键:`(source, market, calendar_date)`**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `market` | string | 当前固定为 `CN-A`(沪深共用) |
| `calendar_date` | date | 日期 |
| `is_trading_day` | bool | 是否开市 |

### 5.4 `batch_result`(流 `stock:batch`)`[设计中]`

**唯一键:`(batch_id)`**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `dataset` | string | `daily_bar` / `stock_basic` / `trade_calendar` |
| `scope` | object | 证券范围:`{"exchanges": ["SSE","SZSE"], "symbol_count": 5000, "limited_by_config": false}`。配置了任务上限时 `limited_by_config` 必须为 `true`,不得假装全量 |
| `date_start` / `date_end` | date | 目标日期范围(实际范围) |
| `expected_count` | int | 按日历与上市区间应交付的条数 |
| `published_count` | int | 实际发布的条数 |
| `status` | string | `SUCCESS` / `PARTIAL` / `FAILED` |
| `missing` | array | 缺失明细,见下 |
| `started_at` / `finished_at` | string | ISO 8601 |

`missing` 的元素:`{"symbol": "600000", "exchange": "SSE", "trade_date": "2023-01-05", "reason": "UPSTREAM_EMPTY"}`

`reason` 取值:

| 值 | 含义 |
| --- | --- |
| `UPSTREAM_EMPTY` | 上游没有返回该数据 |
| `FETCH_FAILED` | 拉取失败(重试后仍失败) |
| `VALIDATION_FAILED` | 校验未通过,数据已被隔离 |
| `NO_TRADING_DAY` | 该日不开市,无需行情 |

## 6. 采集端的保证

- 发布前已按 `(source, code, trade_date, adjust_flag)` 去重。
- 发布前已通过基础校验:代码与日期非空;OHLC 非空且不为负;最高价不低于最低价;成交量、成交额不为负;非停牌日的成交量与成交额非空。
- 校验未通过的数据**不发布**,并在批次结果中以 `VALIDATION_FAILED` 记录。

## 7. 后端消费者的要求

1. 使用消费组读取。**在数据库事务提交成功之后**才确认消息(XACK)。
2. 按唯一键 upsert。同一唯一键以 `published_at` 最大者为准,较旧的消息不得覆盖较新的。
3. 超过空闲阈值仍未确认的消息要能被接管重处理(如 XAUTOCLAIM)。
4. 无法解析、缺少唯一键字段或 `schema_version` 不被支持的消息,写入死信流并确认原消息,不得阻塞队列。
5. 判定采齐:收到 `batch_result` 后,用库中实际行数对照 `expected_count` 与 `missing`。
6. **只修剪已确认的消息**:例如确认后删除,或按最小未确认 ID 做 `XTRIM MINID`。不得对含未确认消息的范围使用 `MAXLEN`。

## 8. 版本规则

- 新增**可选**字段:兼容,不升 `schema_version`。
- 重命名、删除字段,或改变类型、唯一键、空值含义:**升主版本**。
- 消费者遇到不支持的 `schema_version`,一律进死信,不得猜测解析。

## 9. 运维要求

- Redis 必须开启 AOF 持久化。流虽然只是传输通道,丢失后需要重新采集。
- 为未确认积压和消费延迟设置告警。
- 连接凭据必须来自环境变量,不得写入代码。
