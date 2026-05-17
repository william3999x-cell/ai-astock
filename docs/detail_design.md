# docs/detail_design.md

> 当前版本：最终版 v1.0
> 状态：可作为后续 `tasks/` 任务拆分输入
> 用途：概要设计 + 详细设计文档，供 Claude Code CLI / Codex / 多 Agent 编码系统使用

---

# 0. 当前已确认结论

本节为后续 AI 编码工具必须遵守的设计约束。任何 Agent 不得在未得到用户明确确认的情况下改变这些结论。

## 0.1 技术路线

1. 后端：FastAPI。
2. 前端：React + Vite。
3. 数据库：PostgreSQL。
4. 调度：后端内置轻量调度器。
5. 部署：本地优先，不上复杂云架构。
6. 启动：一条命令启动后端、前端、调度器。
7. 报告：P0 只生成 Markdown。
8. 策略配置：P0 使用 JSON，P1 再做可视化。
9. CLI：P0 需要支持 `sync`、`scan`、`ai-decision`、`replay`、`report`、`verify`、`start`。

## 0.2 数据源路线

1. 高频行情拒绝 AkShare。
2. 行情层优先使用 mootdx。
3. mootdx 负责实时价格、五档盘口、K 线数据、成交数据。
4. 腾讯财经作为互补源，补充换手率、PE、PB、市值、涨跌停价格。
5. 同花顺热点作为当日强势股归纳参考源，但不能作为唯一交易依据。
6. 分钟线主要从 mootdx 获取，失败时允许备用源补充。
7. 用户已有全 A 历史数据，包含前复权、不复权、后复权。
8. 历史数据组织方式包括每只股票一个文件、每天一个文件。
9. P0 初始导入优先使用每只股票一个文件。
10. 后续每日增量更新主要走数据源更新，不以每天一个文件作为 P0 主导入方式。
11. 技术指标和策略判断默认使用前复权口径。
12. 模拟成交、条件单触发和交易价格参考默认使用不复权口径。
13. 后复权数据保留入库能力，但不作为 P0 主计算口径。
14. 板块指数来源采用 mootdx / 通达信体系优先，腾讯财经补充，同花顺热点仅作文本参考。

## 0.3 P0 业务边界

1. P0 扫描范围为全 A。
2. P0 增加观察池实体。
3. 底层规则先做初筛，AI 后续做精筛。
4. AI 每日最多分析 50 只候选股票。
5. 三个 AI 角色各自独立模拟账户。
6. AI 输出必须是结构化 JSON。
7. 允许做 T。
8. 默认滑点为 0.1%。
9. 默认止损为 -5% 或 1.5 × ATR，取更保守者。
10. 默认止盈为 +10% 或 2 × 风险距离。
11. 五档盘口 P0 不进入撮合，只作为可选快照或后续增强。
12. 重大异动后延迟 2 分钟允许交易。
13. AI 不每分钟分析，P0 采用半小时重评估。
14. 半小时 AI 重评估范围为：当前持仓 + 条件单股票 + 重大异动股票。
15. 非 100 股整数倍订单直接拒绝，不自动向下取整。
16. 策略评分采用默认权重 + JSON 可调。
17. Markdown 报告模板固定为：数据状态、市场概览、策略候选、观察池 Top 50、AI 决策摘要、模拟盘执行情况、风险提示、明日观察。

---

# 一、设计总览

## 1. 项目目标复述

本项目是一个个人自用、本地优先、低成本、中文友好的 A 股 AI 策略投研与模拟交易验证工作台。

系统目标不是连接券商进行实盘交易，也不是面向公众输出投资建议，而是围绕个人投研流程跑通一个真实、可追溯、可复盘的模拟验证闭环：

```text
真实数据采集 / 本地历史数据读取
  ↓
全市场盘后扫描
  ↓
底层规则初筛
  ↓
观察池沉淀
  ↓
AI 精筛与模拟交易计划
  ↓
分钟线回放与条件单撮合
  ↓
模拟盘执行
  ↓
策略表现评估
  ↓
盘后 / 双周 Markdown 报告
  ↓
策略保留、冻结、废除建议
```

AI 可以参与策略分析和模拟交易，但必须限制在模拟盘沙盒中。所有 AI 决策必须记录输入数据、输出结果、策略版本、prompt 版本、模型版本、市场环境、as_of_time 和 visible_data_until。

## 2. P0 最小闭环定义

```text
全 A 真实历史数据 / 真实 Provider
  ↓
日线与最近两周分钟线数据准备
  ↓
技术指标计算
  ↓
全市场规则初筛
  ↓
6 个内置策略打分
  ↓
观察池
  ↓
AI Top 50 精筛
  ↓
条件单 / 止盈止损 / 做 T 计划
  ↓
分钟线未来不可见回放
  ↓
模拟盘撮合
  ↓
策略表现记录
  ↓
Markdown 报告
```

P0 必须满足：

1. 能读取用户已有全 A 历史数据。
2. 初始导入优先使用每只股票一个文件。
3. 能同时识别前复权、不复权、后复权数据。
4. 技术指标与策略判断默认使用前复权。
5. 模拟成交、条件单触发和成交参考默认使用不复权。
6. 能接入 mootdx、腾讯财经、同花顺热点等真实源。
7. 能维护 Provider 健康状态和同步日志。
8. 能计算基础技术指标。
9. 能运行 6 个内置策略。
10. 能通过底层规则初筛生成观察池。
11. 能让 AI 对观察池 Top 50 做精筛。
12. 能生成结构化交易计划。
13. 能按分钟线逐步回放，保证未来 K 线不可见。
14. 能执行条件单、止盈、止损、做 T。
15. 非 100 股整数倍订单必须拒绝。
16. 能记录所有订单、成交、拒绝原因、持仓变化。
17. 能生成 Markdown 报告。
18. 能证明没有使用 mock 冒充真实能力。

## 3. 总体架构说明

P0 采用本地单体架构：

```text
React + Vite 前端
        ↓ HTTP API
FastAPI 后端
        ↓
Service 层
        ↓
Domain Engine 层
        ↓
Repository 层
        ↓
PostgreSQL
```

后端内部模块：

1. Provider Layer：真实数据采集与健康状态。
2. Data Center：本地历史数据读取、日线、分钟线、增强数据标准化。
3. Technical Feature Engine：技术指标计算。
4. Market Scan Engine：全市场规则初筛。
5. Strategy Engine：6 个内置策略评分。
6. Watchlist Engine：观察池管理。
7. AI Decision Engine：AI 精筛与交易计划。
8. Minute Replay Engine：分钟线未来不可见回放。
9. Paper Trading Engine：模拟盘撮合与持仓管理。
10. Evaluation Engine：策略表现评估。
11. Report Engine：Markdown 报告生成。
12. Scheduler：盘后任务、半小时重评估、双周评估。

## 4. 技术栈选择理由

| 类型     | 技术                 | 理由                                            |
| -------- | -------------------- | ----------------------------------------------- |
| 后端     | FastAPI              | Python 生态适合金融数据、AI 接入、快速 API 开发 |
| 前端     | React + Vite         | 本地工作台开发效率高                            |
| 数据库   | PostgreSQL           | 适合结构化行情、策略、交易、审计数据            |
| 调度     | 后端内置轻量调度器   | P0 本地优先，不需要 Celery / MQ                 |
| 配置     | .env + JSON 配置     | 简单、可控、适合本地项目                        |
| 报告     | Markdown             | 易生成、易阅读、易追踪                          |
| 策略配置 | JSON                 | 易校验、易版本化，P1 再做可视化                 |
| 策略评分 | 默认权重 + JSON 可调 | P0 先稳定跑通，后续再由用户调参                 |

## 5. 系统边界

系统包含：

1. 全 A 历史数据读取。
2. 真实行情和增强数据源接入。
3. 数据源健康监控。
4. 技术指标计算。
5. 全市场规则初筛。
6. 观察池。
7. AI 精筛。
8. 模拟交易计划生成。
9. 分钟线回放和条件单触发。
10. 模拟盘执行。
11. 策略表现评估。
12. Markdown 报告。
13. 本地前端工作台。

系统不包含：

1. 真实交易。
2. 券商接口。
3. 面向公众的荐股平台。
4. 多用户 SaaS。
5. 高频实盘交易。
6. 五档盘口撮合。
7. 完整策略工坊。
8. 完整 Electron 桌面端。
9. 完整 DSR / PBO / CPCV / ICIR。

## 6. 明确不做什么

P0 明确不做：

1. 不接真实交易。
2. 不连接券商账户。
3. 不自动下真实订单。
4. 不承诺收益。
5. 不输出“稳赚”“必涨”等话术。
6. 不用 mock、假数据、演示逻辑冒充完成。
7. 不使用 AkShare 作为高频行情源。
8. 不物理删除策略。
9. 不做全 A 盘中高频实时扫描。
10. 不让 AI 每分钟调用 LLM。
11. 不用五档盘口进行 P0 撮合。
12. 不把 P1/P2/P3 功能塞进 P0。
13. 不用复权价格模拟真实成交。

---

# 二、概要设计

## 1. 模块划分

P0 模块划分如下：

1. 数据中心模块
2. Provider 健康监控模块
3. 技术指标模块
4. 全市场扫描模块
5. 策略信号模块
6. 观察池模块
7. AI 决策模块
8. 分钟线回放与条件单模块
9. 模拟盘模块
10. 策略评估模块
11. 报告中心模块
12. 前端工作台模块
13. 配置与安全模块
14. CLI 与调度模块

## 2. 模块职责

| 模块               | 职责                                                                  |
| ------------------ | --------------------------------------------------------------------- |
| 数据中心           | 读取本地全 A 历史数据，接入真实行情和增强数据，标准化入库             |
| Provider 健康监控  | 记录数据源可用性、失败原因、同步结果和降级状态                        |
| 技术指标           | 基于前复权日线计算 MA、涨跌幅、成交额、换手、量比、波动率、ATR 等指标 |
| 全市场扫描         | 对全 A 做底层规则初筛，生成基础候选                                   |
| 策略信号           | 运行 6 个内置策略，生成分数、理由和风险标签                           |
| 观察池             | 承接规则初筛结果，管理 AI 精筛范围、持仓、条件单和重大异动对象        |
| AI 决策            | 对观察池 Top 50 做精筛，生成结构化模拟交易计划                        |
| 分钟线回放与条件单 | 按分钟推进不复权价格，保证未来不可见，触发条件单和异动规则            |
| 模拟盘             | 管理账户、订单、成交、持仓、T+1、做 T、手续费、滑点、100 股规则       |
| 策略评估           | 统计收益、胜率、盈亏比、最大回撤、跑赢基准等                          |
| 报告中心           | 生成每日盘后和双周策略 Markdown 报告                                  |
| 前端工作台         | 展示数据源、扫描、观察池、策略、模拟盘、报告和个股分析                |
| 配置与安全         | 管理 .env、Provider 配置、策略 JSON、LLM Key、敏感信息                |
| CLI 与调度         | 提供 start、sync、scan、ai-decision、replay、report、verify 命令      |

## 3. 模块依赖关系

```text
数据中心
  ↓
技术指标模块
  ↓
全市场扫描模块
  ↓
策略信号模块
  ↓
观察池模块
  ↓
AI 决策模块
  ↓
分钟线回放与条件单模块
  ↓
模拟盘模块
  ↓
策略评估模块
  ↓
报告中心模块
```

Provider 健康监控、配置安全、CLI 与调度贯穿全流程。

## 4. 核心业务流程

### 4.1 数据准备流程

```text
读取本地全 A 历史数据
  ↓
优先读取每只股票一个文件
  ↓
识别复权类型：none / qfq / hfq
  ↓
标准化日线数据
  ↓
从 mootdx / 备用源同步最近两周分钟线
  ↓
用腾讯财经补充换手率、PE、PB、市值、涨跌停价格
  ↓
读取同花顺热点参考
  ↓
记录 source、fetched_at、adjust_type、raw_hash
```

### 4.2 每日盘后流程

```text
Provider 健康检查
  ↓
日线增量更新
  ↓
分钟线增量更新
  ↓
技术指标计算，默认前复权
  ↓
全市场规则初筛
  ↓
6 个内置策略评分，默认权重 + JSON 可调
  ↓
写入观察池
  ↓
观察池排序并取 Top 50
  ↓
3 个 AI 角色分别生成交易计划
  ↓
Schema 校验和风控校验
  ↓
生成条件单、止盈止损和做 T 计划
  ↓
生成 Markdown 盘后报告
```

### 4.3 分钟线回放流程

```text
创建 replay_session
  ↓
按交易日和分钟推进不复权分钟线
  ↓
更新 visible_data_until
  ↓
检查条件单
  ↓
检查止盈止损
  ↓
检查重大异动
  ↓
重大异动后等待 2 分钟
  ↓
半小时触发一次 AI 重评估
  ↓
模拟盘执行或拒绝
  ↓
记录订单、成交、拒绝原因和审计信息
```

### 4.4 双周策略评估流程

```text
汇总两周策略信号
  ↓
汇总模拟交易结果
  ↓
计算收益率、胜率、盈亏比、最大回撤
  ↓
对比上证、中证1000、所属板块指数
  ↓
判断策略表现
  ↓
生成保留 / 观察 / 冻结建议 / 废除建议
  ↓
生成 Markdown 双周报告
```

## 5. 核心数据流

```text
本地历史数据 / Provider 数据
  ↓
标准化行情数据
  ↓
技术指标，前复权
  ↓
底层规则初筛
  ↓
策略信号
  ↓
观察池
  ↓
AI 决策输入快照
  ↓
AI 决策 JSON
  ↓
条件单 / 交易计划
  ↓
分钟线回放，不复权
  ↓
模拟盘订单 / 成交 / 持仓
  ↓
策略评估
  ↓
Markdown 报告
```

## 6. 用户操作流

```text
打开首页仪表盘
  ↓
查看 Provider 状态
  ↓
查看全市场扫描批次
  ↓
查看观察池和 Top 50
  ↓
查看 AI 决策与条件单
  ↓
查看模拟盘账户表现
  ↓
查看盘后报告
  ↓
查看双周策略评估
```

## 7. 系统状态流

### 7.1 Provider 状态

```text
unknown → checking → healthy / degraded / failed / disabled
```

### 7.2 观察池状态

```text
active → ai_selected → condition_order → holding / expired / rejected
```

### 7.3 策略状态

```text
active → watching → frozen → deprecated
```

策略不得物理删除。

### 7.4 条件单状态

```text
created → waiting → triggered → submitted → filled / rejected / expired / cancelled
```

### 7.5 AI 决策状态

```text
pending → valid / invalid_schema / rejected_by_risk / executed / failed
```

## 8. 异常处理总原则

1. Provider 失败必须记录，不允许静默失败。
2. 增强源失败不阻断行情主链路。
3. AI 输出非法 JSON 不得执行。
4. 未来数据不可见是硬约束。
5. 模拟盘规则优先级高于 AI 决策。
6. 任何订单拒绝都必须记录原因。
7. 不允许 mock 成功覆盖真实失败。
8. 任务失败必须写入任务日志。
9. 策略判断不得混用不明复权口径。
10. 模拟成交不得使用复权价格。

---

# 三、详细设计

## 1. 数据中心模块

### 目标

统一读取本地全 A 历史数据，接入真实 Provider，标准化股票基础信息、日线、分钟线和增强字段。

### 输入

1. 本地历史数据：前复权、不复权、后复权。
2. 文件组织：每只股票一个文件、每天一个文件。
3. P0 初始导入优先使用每只股票一个文件。
4. 后续每日增量更新走数据源更新。
5. mootdx：实时价格、五档盘口、K 线、成交数据。
6. 腾讯财经：换手率、PE、PB、市值、涨跌停价格。
7. 同花顺热点：当日强势股参考。

### 输出

1. stock_basic。
2. daily_market_bar。
3. minute_market_bar。
4. market_extra_snapshot。
5. hot_stock_reference。
6. data_quality_report。

### 主要流程

```text
读取数据源配置
  ↓
识别数据格式和复权类型
  ↓
优先导入每只股票一个文件
  ↓
标准化字段
  ↓
校验交易日期、价格、成交量、代码格式
  ↓
去重和增量更新
  ↓
写入 PostgreSQL
  ↓
记录 source、adjust_type、fetched_at、raw_hash
```

### 关键规则

1. 高频行情拒绝 AkShare。
2. 日线数据必须记录复权类型。
3. 同一股票同一交易日存在多个复权版本时，不得互相覆盖。
4. 技术指标与策略判断默认使用前复权。
5. 模拟成交、条件单触发和交易价格参考默认使用不复权。
6. 后复权数据可保留，但不作为 P0 主计算口径。
7. 腾讯财经字段作为补充字段，不应覆盖主 K 线价格。
8. 同花顺热点只能作为参考标签，不可单独触发交易。
9. 五档盘口 P0 不进入撮合。

### 异常情况

| 异常           | 处理                                  |
| -------------- | ------------------------------------- |
| 文件字段不一致 | 生成字段映射错误报告                  |
| 复权类型不明   | 阻断导入或标记 unknown_adjust_type    |
| 数据重复       | 按唯一键去重                          |
| Provider 失败  | 写入 provider_health 和 sync_task_log |
| 分钟线缺失     | 记录缺失，不伪造数据                  |

### 测试要求

1. 每只股票一个文件导入测试。
2. 每天一个文件兼容性测试。
3. 前复权、不复权、后复权隔离测试。
4. 策略用前复权、模拟成交用不复权测试。
5. 增量更新测试。
6. mootdx dry-run 测试。
7. 腾讯财经字段补充测试。

### 子 Agent 修改范围建议

```text
backend/app/providers/**
backend/app/services/data_center/**
backend/app/repositories/market_data_repository.py
backend/app/schemas/market_data/**
tests/data_center/**
```

禁止修改：模拟盘核心规则、AI 决策 Schema、策略状态机。

---

## 2. Provider 健康监控模块

### 目标

记录每个数据源的健康状态、同步结果、失败原因和降级状态。

### 输入

1. Provider 调用结果。
2. 同步任务结果。
3. 错误信息。
4. 手动禁用配置。

### 输出

1. provider_health。
2. sync_task_log。
3. failed_symbol_report。
4. 前端健康状态卡片。

### 关键规则

1. Provider 失败不可静默。
2. 主源失败会影响任务状态。
3. 备用源失败不阻塞主链路，但必须记录。
4. 日志不得包含 API Key、Token、密码。
5. 反爬、字段变化、超时需要区分错误类型。

### 测试要求

1. healthy / degraded / failed / disabled 状态流转测试。
2. 部分失败测试。
3. 错误脱敏测试。
4. 手动禁用测试。

### 子 Agent 修改范围建议

```text
backend/app/services/provider_health/**
backend/app/repositories/provider_health_repository.py
backend/app/api/provider_health.py
tests/provider_health/**
```

---

## 3. 技术指标模块

### 目标

基于前复权日线行情计算 P0 策略需要的基础技术指标。

### 输入

1. daily_market_bar，默认 adjust_type=qfq。
2. 腾讯财经补充字段。
3. 复权类型配置。

### 输出

1. technical_feature_daily。
2. 指标缺失报告。

### P0 指标

1. MA。
2. 涨跌幅。
3. 成交额。
4. 换手率。
5. 量比。
6. 波动率。
7. ATR。

RSI、MACD、KDJ、BOLL 可作为 P0.2 或 P1 增强。

### 关键规则

1. 不允许使用未来数据。
2. P0 默认使用前复权口径计算技术指标和策略判断。
3. 计算指标必须记录 adjust_type。
4. 窗口不足时指标为空，不伪造。
5. 每条指标必须绑定 trade_date。

### 测试要求

1. 单股指标计算测试。
2. 多股批量计算测试。
3. 窗口不足测试。
4. 前视偏差测试。
5. adjust_type 记录测试。

### 子 Agent 修改范围建议

```text
backend/app/services/technical_features/**
backend/app/repositories/technical_feature_repository.py
tests/technical_features/**
```

---

## 4. 全市场扫描模块

### 目标

对全 A 做底层规则初筛，生成基础候选股票和风险标签。

### 输入

1. stock_basic。
2. daily_market_bar，默认前复权。
3. technical_feature_daily。
4. 腾讯财经补充字段。
5. 同花顺热点参考。

### 输出

1. market_scan_run。
2. market_scan_candidate。
3. abnormal_signal。
4. risk_tag。

### 主要流程

```text
创建 scan_run
  ↓
加载全 A 股票
  ↓
打风险标签：ST / 新股 / 停牌 / 北交所 / 低流动性
  ↓
运行底层规则初筛
  ↓
生成候选池
  ↓
写入扫描结果
```

### 关键规则

1. 全 A 纳入扫描。
2. 风险股不默认排除，但必须打标签。
3. 每次扫描必须有 scan_run_id。
4. 扫描失败股票必须记录。
5. 扫描不直接调用 AI。
6. 同花顺热点可以加权参考，但不能作为唯一入选原因。

### 测试要求

1. 全市场扫描 dry-run。
2. 风险标签测试。
3. scan_run 状态测试。
4. 缺失数据降级测试。

### 子 Agent 修改范围建议

```text
backend/app/services/market_scan/**
backend/app/repositories/scan_repository.py
backend/app/api/market_scan.py
tests/market_scan/**
```

---

## 5. 策略信号模块

### 目标

运行 6 个内置策略，生成策略信号、评分、理由和风险标签。

### 输入

1. market_scan_candidate。
2. technical_feature_daily。
3. hot_stock_reference。
4. strategy_config JSON。
5. strategy_weight JSON。

### 输出

1. strategy_signal。
2. signal_score。
3. signal_reason。
4. risk_tag。
5. action_suggestion。

### P0 内置策略

1. 龙头突破。
2. 小盘弹性。
3. 放量强势。
4. 回踩均线。
5. 异常放量风险。
6. 板块主线联动。

### 关键规则

1. P0 策略代码固定，参数写 JSON。
2. 策略评分采用默认权重 + JSON 可调。
3. 不做可视化策略工坊。
4. 不做 AI 自动生成策略。
5. 每条信号必须绑定 strategy_version 和 scan_run_id。
6. 输出动作限定为 buy_watch、sell_watch、hold、avoid。

### 测试要求

1. 6 个策略单元测试。
2. 策略 JSON 校验测试。
3. 策略权重 JSON 测试。
4. 策略输出格式测试。
5. 多策略命中合并测试。

### 子 Agent 修改范围建议

```text
backend/app/domain/strategies/**
backend/app/services/strategy_signal/**
backend/app/config/strategies/*.json
tests/strategies/**
```

---

## 6. 观察池模块

### 目标

观察池是底层规则初筛和 AI 精筛之间的缓冲层，负责管理进入 AI 分析、条件单跟踪、持仓跟踪和重大异动跟踪的股票。

### 输入

1. market_scan_candidate。
2. strategy_signal。
3. 当前持仓。
4. 当前条件单。
5. 重大异动股票。
6. 后续可选用户手动加入。

### 输出

1. watchlist_item。
2. watch_reason。
3. watch_score。
4. ai_priority_score。
5. watch_status。
6. AI Top 50。

### 主要流程

```text
接收规则初筛候选
  ↓
合并策略命中理由
  ↓
合并持仓、条件单、重大异动股票
  ↓
计算观察优先级
  ↓
去重
  ↓
选出 AI Top 50
```

### 关键规则

1. 观察池是 P0 正式实体。
2. AI 精筛只能基于观察池，不直接面对全 A。
3. 持仓股票必须保留在观察池。
4. 条件单股票必须保留在观察池。
5. 重大异动股票必须进入观察池。
6. 同一股票多策略命中时合并理由。
7. 观察池状态包括 active、ai_selected、condition_order、holding、abnormal_tracking、expired。

### 测试要求

1. 候选入池测试。
2. 多策略命中合并测试。
3. Top 50 排序测试。
4. 持仓强制保留测试。
5. 条件单强制保留测试。
6. 重大异动入池测试。

### 子 Agent 修改范围建议

```text
backend/app/services/watchlist/**
backend/app/repositories/watchlist_repository.py
backend/app/api/watchlist.py
tests/watchlist/**
```

---

## 7. AI 决策模块

### 目标

让 3 个 AI 角色基于观察池 Top 50 进行精筛，生成结构化模拟交易计划。

### 输入

1. AI Top 50。
2. 策略信号。
3. 技术指标。
4. 当前模拟账户。
5. 当前持仓。
6. 当前条件单。
7. 可见数据截止时间。
8. AI 角色配置。
9. prompt 版本。

### 输出

1. ai_decision_snapshot。
2. 交易计划。
3. 条件单计划。
4. 止盈止损计划。
5. 拒绝原因。

### AI 角色

| 角色        | 风格                     | 账户     |
| ----------- | ------------------------ | -------- |
| 激进龙头 AI | 短线、强势、主线龙头     | 独立账户 |
| 技术趋势 AI | K 线、均线、量价         | 独立账户 |
| 风险控制 AI | 保守、回撤控制、风险优先 | 独立账户 |

### 输出 JSON 草案

```json
{
  "action": "buy_watch | buy_condition | sell_watch | sell_condition | hold | avoid",
  "stock_code": "000001",
  "confidence": 0.72,
  "position_ratio": 0.15,
  "condition_order": {
    "condition_type": "breakout | pullback | stop_loss | take_profit | abnormal_event",
    "trigger_price": 12.34,
    "trigger_direction": "gte | lte",
    "valid_until": "2026-05-20 15:00:00"
  },
  "take_profit_plan": {
    "type": "fixed_ratio | atr_based",
    "price": 13.2
  },
  "stop_loss_plan": {
    "type": "fixed_ratio | atr_based",
    "price": 11.6
  },
  "reasons": [],
  "risks": [],
  "invalid_if": []
}
```

### 关键规则

1. 每日最多分析观察池 Top 50。
2. 三个 AI 角色独立账户。
3. AI 输出必须符合 JSON Schema。
4. 非法 JSON 不执行。
5. AI 不能绕过模拟盘风控。
6. AI 不能读取 visible_data_until 之后的数据。
7. AI 不每分钟分析。
8. 半小时重评估范围为当前持仓 + 条件单股票 + 重大异动股票。
9. AI 不直接修改账户、持仓、订单或成交。

### 测试要求

1. JSON Schema 校验测试。
2. 非法输出拒绝测试。
3. visible_data_until 前视偏差测试。
4. 风控拒绝测试。
5. 半小时频率限制测试。

### 子 Agent 修改范围建议

```text
backend/app/services/ai_decision/**
backend/app/domain/ai_roles/**
backend/app/schemas/ai_decision/**
tests/ai_decision/**
```

---

## 8. 分钟线回放与条件单模块

### 目标

使用最近两周不复权分钟线进行未来不可见回放，触发条件单、止盈止损和重大异动规则。

### 输入

1. minute_market_bar，默认不复权价格。
2. condition_order。
3. 当前持仓。
4. 当前账户。
5. 重大异动规则。
6. 半小时 AI 重评估规则。

### 输出

1. replay_session。
2. visible_data_until。
3. condition_trigger_log。
4. abnormal_event_log。
5. trade_execution_request。

### 主要流程

```text
创建 replay_session
  ↓
按分钟排序
  ↓
逐分钟推进
  ↓
更新 visible_data_until
  ↓
检查条件单
  ↓
检查止盈止损
  ↓
检查重大异动
  ↓
重大异动后等待 2 分钟
  ↓
半小时触发 AI 重评估
  ↓
提交模拟盘执行
```

### 重大异动规则

P0 可先采用：

1. 5 分钟涨跌幅超过 3%。
2. 5 分钟成交量超过过去 30 分钟均量的 3 倍。
3. 价格接近涨停 / 跌停 1% 以内。
4. 跌破 AI 预设止损价。
5. 突破 AI 预设买入价。

### 关键规则

1. 回放时未来 K 线不可见。
2. 五档盘口不参与 P0 撮合。
3. 条件单触发后仍需模拟盘风控校验。
4. 重大异动后延迟 2 分钟才允许交易。
5. 半小时 AI 重评估不面对全 A。
6. 条件单和成交价格不得使用复权价格。

### 测试要求

1. 分钟推进测试。
2. 未来数据不可见测试。
3. 条件单触发测试。
4. 止盈止损测试。
5. 重大异动 2 分钟延迟测试。
6. 半小时重评估测试。
7. 回放中断恢复测试。
8. 不复权价格撮合测试。

### 子 Agent 修改范围建议

```text
backend/app/domain/minute_replay/**
backend/app/services/minute_replay/**
backend/app/repositories/minute_replay_repository.py
tests/minute_replay/**
```

---

## 9. 模拟盘模块

### 目标

为每个 AI 角色提供独立模拟账户，执行交易计划和条件单，记录订单、成交、持仓、收益和拒绝原因。

### 输入

1. AI 交易计划。
2. 条件单触发结果。
3. 分钟线当前可见不复权价格。
4. 涨跌停价格。
5. 账户状态。
6. 持仓状态。

### 输出

1. paper_account。
2. paper_order。
3. paper_trade。
4. paper_position。
5. risk_reject_log。

### 关键规则

1. 每个 AI 账户初始资金 200,000 元。
2. 手续费万五。
3. 滑点默认 0.1%。
4. 支持 T+1。
5. 支持做 T。
6. 支持涨跌停限制。
7. 支持 100 股整数倍校验。
8. 非 100 股整数倍订单直接拒绝，不自动向下取整。
9. 必须区分 total_shares、available_shares、frozen_shares。
10. 持仓变化只能由成交驱动。
11. 模拟成交不得使用复权价格。
12. 条件单触发不等于一定成交，触发后仍必须经过模拟盘风控校验。

### A 股模拟交易约束

#### 买入规则

| 场景                           | 处理                                  | 拒绝原因建议                   |
| ------------------------------ | ------------------------------------- | ------------------------------ |
| 股票停牌                       | 拒绝买入                              | suspended_buy_blocked          |
| 当前价格达到或高于涨停价       | 拒绝买入                              | limit_up_buy_blocked           |
| 当前价格高于涨停价             | 视为数据异常，拒绝买入并记录          | price_above_limit_up           |
| 买入数量不是 100 股整数倍      | 拒绝买入                              | invalid_lot_size               |
| 现金不足                       | 拒绝买入                              | insufficient_cash              |
| 超过单股仓位限制               | 拒绝买入                              | single_position_limit_exceeded |
| 超过账户总仓位限制             | 拒绝买入                              | total_position_limit_exceeded  |
| 当前分钟价格缺失               | 拒绝买入                              | price_missing                  |
| 当前股票无涨跌停价格且无法校验 | 拒绝买入或降级为风险拒绝，P0 默认拒绝 | limit_price_missing            |

#### 卖出规则

| 场景                           | 处理                                  | 拒绝原因建议                  |
| ------------------------------ | ------------------------------------- | ----------------------------- |
| 股票停牌                       | 拒绝卖出                              | suspended_sell_blocked        |
| 当前价格达到或低于跌停价       | 拒绝卖出                              | limit_down_sell_blocked       |
| 当前价格低于跌停价             | 视为数据异常，拒绝卖出并记录          | price_below_limit_down        |
| 可用股数不足                   | 拒绝卖出                              | insufficient_available_shares |
| 当天买入部分                   | 不可卖出                              | t1_sell_blocked               |
| 已有 available_shares          | 可以卖出                              | -                             |
| 卖出数量不是 100 股整数倍      | P0 直接拒绝，不模拟零股卖出           | invalid_lot_size              |
| 当前分钟价格缺失               | 拒绝卖出                              | price_missing                 |
| 当前股票无涨跌停价格且无法校验 | 拒绝卖出或降级为风险拒绝，P0 默认拒绝 | limit_price_missing           |

> 说明：真实 A 股卖出可能存在零股处理，但 P0 为降低复杂度，统一采用“非 100 股整数倍订单直接拒绝”。后续 P1 可单独增加零股卖出规则。

### 条件单触发与成交规则

条件单触发只代表价格条件满足，不代表订单一定成交。

```text
条件价格触发
  ↓
检查是否停牌
  ↓
检查涨停 / 跌停限制
  ↓
检查 T+1 和可用股数
  ↓
检查现金、仓位和 100 股规则
  ↓
检查价格是否缺失或异常
  ↓
计算手续费和滑点
  ↓
生成成交或拒绝记录
```

### 涨跌停处理规则

```text
买入：
- 如果 current_price >= limit_up_price，拒绝买入
- 拒绝原因：limit_up_buy_blocked

卖出：
- 如果 current_price <= limit_down_price，拒绝卖出
- 拒绝原因：limit_down_sell_blocked
```

### 停牌处理规则

```text
如果当前股票日线标记停牌，或当前分钟没有有效价格：
- 拒绝买入
- 拒绝卖出
- 条件单保持等待或标记当日不可执行
- 必须记录 suspended 或 price_missing 原因
```

### 做 T 规则

```text
当天买入股份不可当天卖出。
已有 available_shares 可以当天卖出。
卖出后允许当天买回。
当天买回部分进入 frozen_shares，次日转为 available_shares。
AI 不得卖出 unavailable_shares。
```

### 测试要求

1. 买入测试。
2. 卖出测试。
3. T+1 测试。
4. 做 T 测试。
5. 手续费测试。
6. 滑点测试。
7. 涨停不能买入测试。
8. 跌停不能卖出测试。
9. 停牌不能交易测试。
10. 条件单触发后仍被涨跌停拒绝测试。
11. 条件单触发后因 T+1 被拒绝测试。
12. 仓位限制测试。
13. 非 100 股整数倍订单拒绝测试。
14. 不复权价格成交测试。
15. 价格缺失拒绝测试。
16. 涨跌停价格缺失拒绝测试。

### 子 Agent 修改范围建议

```text
backend/app/domain/paper_trading/**
backend/app/services/paper_trading/**
backend/app/repositories/paper_trading_repository.py
backend/app/api/paper_trading.py
tests/paper_trading/**
```

---

## 10. 策略评估模块

### 目标

统计策略和 AI 角色在模拟盘中的表现，生成保留、观察、冻结或废除建议。

### 输入

1. strategy_signal。
2. paper_trade。
3. paper_position。
4. account_equity_curve。
5. 基准指数。
6. 所属板块指数。

### 输出

1. strategy_evaluation。
2. ai_role_evaluation。
3. deprecation_suggestion。
4. biweekly_report_data。

### 关键规则

1. 连续 20 周表现不理想只生成建议废除。
2. 用户确认后才进入 deprecated。
3. 永不物理删除策略。
4. 样本数不足不能判定策略失效。
5. 必须区分策略表现和 AI 角色表现。
6. 对比基准包括上证、中证1000、所属板块指数。

### 测试要求

1. 收益率测试。
2. 胜率测试。
3. 盈亏比测试。
4. 最大回撤测试。
5. 样本不足测试。
6. 建议废除但不自动废除测试。

### 子 Agent 修改范围建议

```text
backend/app/services/strategy_evaluation/**
backend/app/repositories/evaluation_repository.py
tests/strategy_evaluation/**
```

---

## 11. 报告中心模块

### 目标

生成 Markdown 格式的盘后报告和双周策略报告。

### 输入

1. Provider 状态。
2. 数据同步结果。
3. 扫描结果。
4. 观察池。
5. 策略信号。
6. AI 决策。
7. 模拟盘结果。
8. 策略评估结果。

### 输出

1. daily_after_market_report.md。
2. biweekly_strategy_report.md。
3. report_metadata。

### 固定 Markdown 报告结构

1. 数据状态。
2. 市场概览。
3. 策略候选。
4. 观察池 Top 50。
5. AI 决策摘要。
6. 模拟盘执行情况。
7. 风险提示。
8. 明日观察。

### 关键规则

1. P0 只做 Markdown。
2. 不做 PDF / HTML 高级导出。
3. 不做飞书和邮箱推送。
4. 报告必须说明数据缺失、Provider 失败和降级情况。
5. 报告不能输出收益承诺。
6. “目标价”应表述为“模拟观察区间”或“策略验证参考区间”。

### 测试要求

1. Markdown 生成测试。
2. 缺失数据展示测试。
3. 禁用荐股话术测试。
4. 报告元信息测试。

### 子 Agent 修改范围建议

```text
backend/app/services/reports/**
backend/app/templates/reports/**
backend/app/repositories/report_repository.py
backend/app/api/reports.py
tests/reports/**
```

---

# 四、数据设计草案

## 1. 核心实体

1. stock_basic
2. daily_market_bar
3. minute_market_bar
4. market_extra_snapshot
5. hot_stock_reference
6. provider_health
7. sync_task_log
8. technical_feature_daily
9. market_scan_run
10. market_scan_candidate
11. strategy
12. strategy_version
13. strategy_signal
14. watchlist_item
15. ai_role
16. ai_decision_snapshot
17. paper_account
18. paper_order
19. paper_trade
20. paper_position
21. condition_order
22. replay_session
23. abnormal_event_log
24. strategy_evaluation
25. report
26. config_secret

## 2. 实体关系

```text
stock_basic 1 - N daily_market_bar
stock_basic 1 - N minute_market_bar
stock_basic 1 - N technical_feature_daily
market_scan_run 1 - N market_scan_candidate
market_scan_candidate N - N strategy_signal
strategy 1 - N strategy_version
strategy_version 1 - N strategy_signal
strategy_signal N - N watchlist_item
watchlist_item 1 - N ai_decision_snapshot
ai_role 1 - 1 paper_account
paper_account 1 - N paper_order
paper_order 1 - N paper_trade
paper_account 1 - N paper_position
condition_order 1 - N paper_order
replay_session 1 - N abnormal_event_log
strategy_version 1 - N strategy_evaluation
```

## 3. 关键字段

### stock_basic

| 字段       | 说明     |
| ---------- | -------- |
| stock_code | 股票代码 |
| stock_name | 股票名称 |
| exchange   | 交易所   |
| list_date  | 上市日期 |
| is_st      | 是否 ST  |
| is_active  | 是否有效 |
| source     | 数据来源 |
| fetched_at | 采集时间 |

### daily_market_bar

| 字段                | 说明             |
| ------------------- | ---------------- |
| stock_code          | 股票代码         |
| trade_date          | 交易日           |
| open/high/low/close | OHLC             |
| volume              | 成交量           |
| amount              | 成交额           |
| adjust_type         | none / qfq / hfq |
| source              | 数据来源         |
| fetched_at          | 采集时间         |

### minute_market_bar

| 字段                | 说明                 |
| ------------------- | -------------------- |
| stock_code          | 股票代码             |
| trade_datetime      | 分钟时间             |
| open/high/low/close | 分钟 OHLC            |
| volume              | 成交量               |
| amount              | 成交额               |
| adjust_type         | P0 成交回放默认 none |
| source              | 数据来源             |
| fetched_at          | 采集时间             |

### market_extra_snapshot

| 字段             | 说明       |
| ---------------- | ---------- |
| stock_code       | 股票代码   |
| trade_date       | 交易日     |
| turnover_rate    | 换手率     |
| pe               | 市盈率     |
| pb               | 市净率     |
| market_cap       | 市值       |
| limit_up_price   | 涨停价     |
| limit_down_price | 跌停价     |
| source           | 腾讯财经等 |

### watchlist_item

| 字段               | 说明                                                                           |
| ------------------ | ------------------------------------------------------------------------------ |
| stock_code         | 股票代码                                                                       |
| watch_date         | 入池日期                                                                       |
| source_type        | scan / strategy / holding / condition_order / abnormal / manual                |
| watch_reason       | 入池原因                                                                       |
| watch_score        | 观察分数                                                                       |
| ai_priority_score  | AI 精筛优先级                                                                  |
| status             | active / ai_selected / condition_order / holding / abnormal_tracking / expired |
| scan_run_id        | 来源扫描批次                                                                   |
| strategy_signal_id | 来源策略信号                                                                   |

### ai_decision_snapshot

| 字段               | 说明             |
| ------------------ | ---------------- |
| ai_role_id         | AI 角色          |
| watchlist_item_id  | 观察池记录       |
| as_of_time         | 决策时间         |
| visible_data_until | 可见数据截止时间 |
| prompt_version     | Prompt 版本      |
| model_name         | 模型名称         |
| input_snapshot     | 输入快照 JSON    |
| output_json        | 输出 JSON        |
| validation_status  | 校验状态         |
| reject_reason      | 拒绝原因         |

### paper_position

| 字段             | 说明             |
| ---------------- | ---------------- |
| account_id       | 模拟账户         |
| stock_code       | 股票代码         |
| total_shares     | 总持仓           |
| available_shares | 可卖持仓         |
| frozen_shares    | 当日买入冻结持仓 |
| avg_cost         | 平均成本         |
| market_value     | 市值             |

## 4. 数据生命周期

| 数据          | 生命周期                    |
| ------------- | --------------------------- |
| 股票基础信息  | 长期保存                    |
| 日线行情      | 长期保存                    |
| 分钟线        | P0 最近两周，可配置保留周期 |
| Provider 日志 | 至少 90 天                  |
| 观察池记录    | 长期保存，用于复盘          |
| AI 决策快照   | 长期保存                    |
| 模拟交易记录  | 长期保存                    |
| 策略版本      | 长期保存，不物理删除        |
| Markdown 报告 | 长期保存                    |

## 5. 数据一致性要求

1. daily_market_bar 唯一键：stock_code + trade_date + adjust_type + source。
2. minute_market_bar 唯一键：stock_code + trade_datetime + adjust_type + source。
3. technical_feature_daily 必须记录 adjust_type，P0 默认 qfq。
4. 模拟成交必须参考不复权价格，避免使用复权价格成交。
5. strategy_signal 必须绑定 scan_run_id。
6. watchlist_item 必须记录来源。
7. ai_decision_snapshot 必须绑定 watchlist_item_id 和 ai_role_id。
8. paper_trade 必须绑定 paper_order。
9. paper_position 只能由成交结果驱动。
10. 策略状态变更必须留痕。

## 6. 数据安全要求

1. API Key、Token、Webhook、SMTP 密码不得硬编码。
2. 敏感配置不得写日志。
3. 本地配置文件加入 .gitignore。
4. 数据库连接串不得硬编码。
5. 前端不得明文展示密钥。

## 7. 暂不需要实现的数据

1. 多用户表。
2. 券商账户表。
3. 实盘订单表。
4. 策略可视化节点表。
5. 高级反过拟合统计表。
6. Electron 桌面配置表。

---

# 五、接口设计草案

## 1. API 分组

1. /api/dashboard
2. /api/providers
3. /api/data-sync
4. /api/market-scan
5. /api/strategies
6. /api/watchlist
7. /api/ai-decisions
8. /api/minute-replay
9. /api/paper-trading
10. /api/reports
11. /api/stocks
12. /api/config

## 2. 核心接口列表

| 方法 | 路径                              | 用途               |
| ---- | --------------------------------- | ------------------ |
| GET  | /api/dashboard/overview           | 首页总览           |
| GET  | /api/providers/health             | Provider 健康状态  |
| POST | /api/data-sync/run                | 手动触发数据同步   |
| POST | /api/market-scan/run              | 手动触发全市场扫描 |
| GET  | /api/market-scan/runs             | 扫描批次列表       |
| GET  | /api/strategies                   | 策略列表           |
| GET  | /api/strategies/signals           | 策略信号列表       |
| GET  | /api/watchlist                    | 观察池列表         |
| POST | /api/watchlist/refresh            | 刷新观察池         |
| POST | /api/ai-decisions/run             | 触发 AI 精筛       |
| GET  | /api/ai-decisions                 | AI 决策记录        |
| POST | /api/minute-replay/run            | 触发分钟线回放     |
| GET  | /api/minute-replay/sessions       | 回放会话列表       |
| GET  | /api/paper-trading/accounts       | 模拟账户列表       |
| GET  | /api/paper-trading/orders         | 委托列表           |
| GET  | /api/paper-trading/trades         | 成交列表           |
| GET  | /api/paper-trading/positions      | 持仓列表           |
| GET  | /api/reports                      | 报告列表           |
| POST | /api/reports/generate             | 生成报告           |
| GET  | /api/stocks/{stock_code}/analysis | 个股分析           |

## 3. 统一返回格式

成功：

```json
{
  "success": true,
  "data": {},
  "error": null,
  "trace_id": "..."
}
```

失败：

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "PROVIDER_FAILED",
    "message": "数据源不可用",
    "detail": {}
  },
  "trace_id": "..."
}
```

## 4. 错误处理方式

| 错误            | 处理                              |
| --------------- | --------------------------------- |
| 参数错误        | 400                               |
| 数据不存在      | 404                               |
| Provider 失败   | 业务错误码 + task_log             |
| AI JSON 非法    | 不执行交易，记录 invalid_schema   |
| 风控拒绝        | 不执行交易，记录 rejected_by_risk |
| 非 100 股整数倍 | 不执行交易，记录 invalid_lot_size |
| 危险操作未确认  | 409                               |

## 5. 权限要求

P0 不做登录系统，但：

1. 默认只监听 localhost。
2. 配置接口不返回明文密钥。
3. 危险操作需要 confirm 字段。
4. P1 再考虑本地密码或 Token。

---

# 六、前端 / 交互设计草案

## 1. 页面列表

P0 页面：

1. 首页仪表盘。
2. 数据源 / 同步状态页。
3. 全市场扫描页。
4. 观察池页。
5. 策略库页。
6. 模拟盘页。
7. 报告中心页。
8. 个股分析页。

## 2. 页面用途

| 页面         | 用途                                              |
| ------------ | ------------------------------------------------- |
| 首页仪表盘   | 今日状态、Provider、候选数量、AI 决策、模拟盘摘要 |
| 数据源页     | 查看 mootdx、腾讯财经、同花顺热点等状态           |
| 全市场扫描页 | 查看扫描批次、底层规则初筛结果                    |
| 观察池页     | 查看入池股票、来源、理由、AI 优先级、状态         |
| 策略库页     | 查看 6 个内置策略、状态、版本、表现               |
| 模拟盘页     | 查看 3 个 AI 账户、持仓、委托、成交、条件单       |
| 报告中心页   | 查看 Markdown 盘后报告和双周报告                  |
| 个股分析页   | 输入股票代码查看综合分析                          |

## 3. 页面跳转关系

```text
首页
 ├─ 数据源页
 ├─ 全市场扫描页
 │    └─ 观察池页
 │         └─ 个股分析页
 ├─ 策略库页
 ├─ 模拟盘页
 │    └─ AI 决策详情
 └─ 报告中心页
```

## 4. 状态设计

每个页面必须有：

1. 加载状态。
2. 空状态。
3. 错误状态。
4. 部分数据缺失状态。
5. Provider 降级提示。
6. 最近更新时间。

## 5. 适配要求

P0 优先桌面浏览器。移动端只保证基本可浏览，不做复杂适配。

---

# 七、权限与安全设计

## 1. 用户角色

P0 只有单用户：项目所有者本人。

## 2. 登录与认证

P0 不做登录系统。

安全边界：

1. 默认监听 localhost。
2. 不开放公网。
3. 敏感配置只在本地保存。

## 3. 敏感数据处理

敏感数据：

1. LLM API Key。
2. 数据源 Token。
3. 飞书 Webhook。
4. 邮箱 SMTP 密码。
5. 数据库连接串。

要求：

1. 不硬编码。
2. 不写日志。
3. 前端只显示掩码。
4. 配置文件加入 .gitignore。

## 4. 危险操作限制

危险操作必须二次确认：

1. 重新导入核心数据。
2. 修改 Provider 配置。
3. 修改 LLM 配置。
4. 修改策略状态。
5. 标记策略 deprecated。
6. 清理日志或数据。

请求必须带：

```json
{
  "confirm": true,
  "confirm_text": "I understand"
}
```

---

# 八、测试设计

## 1. 单元测试范围

必须覆盖：

1. 历史数据字段映射。
2. 复权类型隔离。
3. 策略使用前复权、模拟成交使用不复权。
4. 技术指标计算。
5. 策略评分。
6. 观察池合并与 Top 50 选择。
7. AI JSON Schema 校验。
8. 未来数据不可见。
9. 条件单触发。
10. 条件单触发后仍需模拟盘风控校验。
11. 重大异动 2 分钟延迟。
12. 半小时 AI 重评估频率限制。
13. T+1。
14. 做 T。
15. 手续费和滑点。
16. 涨停不能买入。
17. 跌停不能卖出。
18. 停牌不能交易。
19. 条件单触发后因涨跌停被拒绝。
20. 条件单触发后因 T+1 被拒绝。
21. 非 100 股整数倍订单拒绝。
22. 涨跌停价格缺失拒绝。
23. 策略评估。

## 2. 接口测试范围

1. Provider 健康接口。
2. 数据同步接口。
3. 全市场扫描接口。
4. 观察池接口。
5. 策略信号接口。
6. AI 决策接口。
7. 分钟线回放接口。
8. 模拟盘接口。
9. 报告接口。

## 3. 前后端联调测试

必须验证：

1. 首页能显示真实状态。
2. Provider 页能显示真实健康状态。
3. 扫描页能显示真实 scan_run。
4. 观察池页能显示真实入池原因。
5. 策略页能显示真实信号。
6. 模拟盘页能显示真实账户、持仓、订单、成交。
7. 报告中心能显示 Markdown。

## 4. 数据库迁移测试

后续编码时必须测试：

1. 空库初始化。
2. 增量迁移。
3. 重复执行迁移。
4. 不 drop 核心表。
5. 不清空已有行情数据。

## 5. 最小闭环验收测试

P0 验收链路：

```text
读取真实全 A 历史数据
  ↓
区分前复权 / 不复权 / 后复权
  ↓
同步最近两周分钟线
  ↓
用前复权计算技术指标
  ↓
全市场规则初筛
  ↓
运行 6 个策略
  ↓
生成观察池
  ↓
AI Top 50 精筛
  ↓
生成条件单和交易计划
  ↓
用不复权分钟线回放
  ↓
模拟盘成交 / 拒绝
  ↓
生成 Markdown 报告
  ↓
记录策略表现
```

## 6. 不允许只做 mock 测试的部分

1. Provider 连通性。
2. 本地全 A 历史数据读取。
3. 日线数据入库。
4. 分钟线数据读取。
5. 全市场扫描 dry-run。
6. P0 最小闭环。

---

# 九、部署与运行设计

## 1. 本地启动命令

```bash
python tools/dev.py start
```

启动流程：

```text
检查 Python
  ↓
检查 Node
  ↓
检查 PostgreSQL
  ↓
检查 .env
  ↓
检查迁移状态
  ↓
启动 FastAPI
  ↓
启动 React/Vite
  ↓
启动调度器
  ↓
输出健康检查地址
```

## 2. CLI 命令范围

P0 需要：

```bash
python tools/dev.py sync
python tools/dev.py scan
python tools/dev.py ai-decision
python tools/dev.py replay
python tools/dev.py report
python tools/dev.py verify
python tools/dev.py start
```

## 3. 配置文件

建议：

```text
.env
config/providers.json
config/strategies/*.json
config/strategy_weights.json
config/ai_roles.json
config/risk_rules.json
config/replay_rules.json
config/report_templates.json
```

## 4. 环境变量

至少包含：

```text
DATABASE_URL
LLM_API_KEY
LLM_MODEL
MOOTDX_CONFIG
TENCENT_PROVIDER_CONFIG
LOG_LEVEL
APP_ENV
```

## 5. 日志输出

日志类型：

1. 应用日志。
2. Provider 日志。
3. 同步任务日志。
4. AI 决策日志。
5. 模拟盘执行日志。
6. 分钟线回放日志。
7. 错误日志。

日志不得包含敏感信息。

## 6. 后续部署建议

P0 只做本地运行。P1/P2 再考虑局域网访问、轻量服务器、Electron 桌面端。

---

# 十、风险与待确认

## 1. 当前设计风险

### 1.1 P0 复杂度仍然较高

P0 包含全 A 数据、分钟线、AI 精筛、观察池、模拟盘和报告，必须分阶段实现。

### 1.2 全 A 最近两周分钟线风险高

风险：

1. 数据量大。
2. 数据源压力大。
3. 同步时间长。
4. 失败概率高。

应对：

1. 分批同步。
2. 断点续跑。
3. failed_symbols 报告。
4. 可配置降级为观察池 + 持仓 + 条件单股票。

### 1.3 AI 半小时重评估成本风险

应限制为当前持仓、条件单股票、重大异动股票，不面对全 A。

### 1.4 多复权数据口径风险

前复权、不复权、后复权同时存在。最终设计已经明确：策略用前复权，模拟成交用不复权。后续实现必须写测试防止混用。

## 2. 技术风险

1. mootdx 稳定性需要验证。
2. 腾讯财经字段结构可能变化。
3. 同花顺热点可能反爬或结构变化。
4. LLM JSON 输出可能不稳定。
5. 模拟盘容易出现前视偏差。

## 3. 数据风险

1. 历史文件字段可能不统一。
2. 每只股票文件和每天文件可能重复。
3. 日线和分钟线可能价格口径不一致。
4. 板块指数来源需要在任务中落到具体代码映射。
5. 涨跌停价格可能缺失。

## 4. 成本风险

1. LLM 调用成本。
2. 全 A 分钟线同步成本。
3. 本地存储成本。
4. 数据源维护成本。

## 5. 维护风险

1. AI 编码工具容易扩大 P0。
2. 多 Agent 容易互相踩数据模型文件。
3. 策略和模拟盘容易耦合。
4. 报告中心容易直接依赖数据库表。
5. 数据源失效需要持续维护。

## 6. 可留到任务阶段细化的问题

这些问题不影响当前设计定稿，但进入具体任务时需要细化：

1. 全 A 历史数据的实际字段名与编码格式。
2. mootdx 分钟线同步的具体频率限制与失败重试参数。
3. 腾讯财经字段接口的实际返回结构。
4. 板块指数在 mootdx / 通达信体系中的具体代码映射。
5. 6 个内置策略的初始默认权重数值。
6. Markdown 报告每一段的具体字段清单。
7. LLM 模型供应商与 prompt 版本命名规则。

---

# 十一、设计审查

## 1. 模块边界可能不清楚的地方

### 1.1 全市场扫描 vs 策略信号

全市场扫描只做底层规则初筛，策略信号模块负责 6 个策略评分。不能把策略逻辑写进扫描模块。

### 1.2 策略信号 vs 观察池

策略信号是判断结果，观察池是管理 AI 精筛范围的状态容器。不能让观察池反向承担策略评分。

### 1.3 AI 决策 vs 模拟盘

AI 只生成计划和条件单，不直接修改账户、持仓、成交。

### 1.4 分钟线回放 vs 模拟盘撮合

分钟线回放只负责推进时间、更新 visible_data_until、触发条件。模拟盘负责风控校验和成交。

## 2. 模块之间可能耦合过重的地方

1. AI 决策容易直接依赖模拟盘内部表。
2. 报告中心容易直接拼业务表。
3. 策略信号容易直接读取 Provider 数据。
4. 前端容易直接暴露数据库字段。

建议通过 Service DTO 隔离。

## 3. 多 Agent 并行风险

不适合多个 Agent 同时改：

1. 数据模型。
2. AI JSON Schema。
3. 模拟盘核心规则。
4. 策略配置格式。
5. API 统一返回格式。

适合并行的任务：

1. Provider 模块。
2. 技术指标模块。
3. 策略模块。
4. 观察池模块。
5. 报告模块。
6. 前端页面模块。

## 4. 容易被 AI 编码工具误解的地方

1. “AI 交易”不是实盘交易。
2. “目标区间”不是目标价承诺。
3. “策略废除”不是删除策略。
4. “分钟线回放”不是高频实盘交易。
5. “全 A 分钟线”不是每分钟全市场实时拉取。
6. “五档盘口”P0 不参与撮合。
7. “同花顺热点”只是参考源。
8. “真实数据”不能用 mock 冒充。
9. “前复权用于策略”不等于“复权价格可以用于模拟成交”。

## 5. 可能导致过度开发的地方

1. 全 A 盘中高频扫描。
2. 五档盘口撮合。
3. AI 每分钟分析。
4. 策略工坊可视化。
5. 高级反过拟合中心。
6. Electron 桌面端。
7. 多角色辩论。

## 6. 缺少测试闭环的地方

最终任务拆分时必须补齐：

1. 复权口径隔离测试。
2. 策略使用前复权、模拟成交使用不复权的测试。
3. 非 100 股整数倍订单拒绝测试。
4. 未来数据不可见测试。
5. 重大异动 2 分钟延迟测试。
6. 半小时重评估频率限制测试。
7. 观察池 Top 50 测试。
8. 策略建议废除但不自动废除测试。
9. mock 不可冒充真实验收的集成测试。

---

# 十二、P0 最小实现路径

建议后续 `tasks/` 按这个顺序拆：

```text
1. 项目骨架与配置系统
2. 数据模型草案与迁移
3. 本地全 A 历史数据读取，优先支持每只股票一个文件
4. 复权口径管理：前复权用于策略，不复权用于模拟成交
5. mootdx / 腾讯财经 / 同花顺热点 Provider
6. Provider 健康监控
7. 技术指标计算
8. 全市场规则初筛
9. 6 个内置策略，默认权重 + JSON 可调
10. 观察池模块
11. AI JSON 决策模块
12. 模拟盘账户、订单、成交、持仓
13. 非 100 股整数倍订单拒绝规则
14. 分钟线回放与条件单
15. 重大异动 2 分钟延迟交易规则
16. 策略评估
17. Markdown 报告
18. CLI 命令
19. 前端 8 个页面
20. P0 真实闭环验收
```

---

# 十三、最终验收标准

P0 完成时，必须满足以下验收标准：

1. 能从本地真实全 A 历史数据读取日线行情。
2. 初始导入优先支持每只股票一个文件。
3. 能区分前复权、不复权、后复权。
4. 技术指标和策略判断默认使用前复权。
5. 模拟成交和条件单触发默认使用不复权价格。
6. 能通过真实 Provider 获取或补充行情与增强字段。
7. Provider 健康状态、同步日志、失败原因可见。
8. 能完成一次全市场规则初筛。
9. 能运行 6 个内置策略。
10. 能生成观察池并选出 AI Top 50。
11. 三个 AI 角色能分别生成结构化 JSON 决策。
12. 非法 AI 输出不能进入模拟盘。
13. 分钟线回放过程中未来 K 线不可见。
14. 重大异动后延迟 2 分钟才允许交易。
15. 半小时 AI 重评估只面向当前持仓、条件单股票和重大异动股票。
16. 模拟盘能执行 T+1、做 T、手续费、滑点、涨跌停、仓位和 100 股规则。
17. 涨停时不能买入，跌停时不能卖出。
18. 停牌时不能买入或卖出。
19. 条件单触发后仍必须经过停牌、涨跌停、T+1、现金、持仓、仓位、100 股规则校验。
20. 非 100 股整数倍订单直接拒绝。
21. 所有订单、成交、拒绝原因、持仓变化可追溯。
22. 能生成 Markdown 盘后报告和双周策略报告。
23. 策略可被标记为冻结或废除建议，但不得物理删除。
24. 所有订单拒绝必须记录明确拒绝原因。
25. 不能使用 mock、假数据或演示逻辑冒充真实能力。
26. 不接真实交易，不连接券商，不输出收益承诺。

---

# 十四、给后续 AI 编码工具的硬性限制

1. 不允许跳过本设计文档。
2. 不允许擅自扩大 P0。
3. 不允许把 P1/P2/P3 功能塞进 P0。
4. 不允许使用 mock 冒充真实 Provider 或真实闭环。
5. 不允许接真实交易或生成券商交易接口。
6. 不允许物理删除策略。
7. 不允许删除数据库或清空核心数据。
8. 不允许让 AI 直接修改持仓和成交。
9. 不允许让 AI 读取 visible_data_until 之后的数据。
10. 不允许用复权价格模拟真实成交。
11. 不允许把同花顺热点作为唯一交易依据。
12. 不允许让五档盘口进入 P0 撮合。
13. 不允许让 AI 每分钟调用 LLM。
14. 不允许输出“稳赚”“必涨”“保证收益”等内容。
15. 所有新增模块必须包含测试、运行说明和验收方式。
16. 不允许省略涨停不能买入、跌停不能卖出、停牌不能交易等 A 股基础模拟交易约束。
