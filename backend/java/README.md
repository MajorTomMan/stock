# Java Backend · 模拟交易(M2)

> 状态:**预留边界,尚无 Java 工程或运行服务。** 最后核对:2026-12-03

计划负责账户、订单、模拟撮合、成交、持仓、资金流水、交易规则和事务一致性。

- 不采集 SSE/SZSE/BaoStock 数据,不运行 pandas 任务。
- 通过后端提供的只读路径读取 canonical 行情,**不写** `market.*`。
- 独立拥有 `trading.*`,不与其他服务共同写交易表。
- 人工订单和策略订单经过同一套模拟撮合逻辑。
- M2 正式开始时再选择 JDK 与构建工具并建立 Spring Boot 工程,当前避免空框架。

注意:若 [架构文档 D1](../../docs/ARCHITECTURE.md#5-待决事项) 选择 Spring Boot 作为落库后端,Java 模块会提前到 M1,届时本文件需要同步更新。

见 [架构文档](../../docs/ARCHITECTURE.md) 与 [路线图](../../docs/ROADMAP.md)。
