# SFRD-TS-02-3.5_API Key临时访问管理系统_模块概要设计说明书

> **此文档中所有章节不得为空，如不涉及需写明不涉及&原因。**

## 0.设计方法参考

> 概设的输入：总体设计里面划分好的某个具体模块、该模块需要实现的对外接口、该模块的系统流程；

> 开始撰写前，画出一个方案的大体思路交给专家评定（画一些图示等）。

> 概设的输出：设计该模块的全局的数据结构（包括结构体定义）、接口流程图、实现接口的所有内部函数（功能、流程图）

> 如果一个模块比较大，还可以划分小的模块来并行设计，可以在"概要说明"章节里面再划分子模块，分别分配给不同的人员进行设计，再合并成一份文档，但必须有一个人负责模块的总体概要设计，对本模块概要设计负总责。

### 设计原则

- **安全性优先原则**：所有设计必须优先考虑安全因素，防止Key泄露和未授权访问
- **分层设计原则**：鉴权逻辑与业务逻辑分离，中间件与核心服务分层
- **高可用原则**：Redis集群部署，支持故障自动转移
- **可扩展原则**：预留扩展点，支持未来功能扩展
- **性能优先原则**：使用缓存策略，降低鉴权延迟

### 方法论

- **领域驱动设计（DDD）**：将临时KEY管理划分为独立领域，封装业务逻辑
- **微服务架构模式**：无状态服务设计，支持水平扩展
- **中间件模式**：鉴权逻辑通过中间件实现，透明拦截业务请求

| 模块设计方法参考： | 模块设计特性参考： |
|-------------------|-------------------|
| 设计常用表格：[设计表格.xls] | [设计质量评价参考.xlsx] |

---

## 1. 介绍

### 1.1. 目的

> 简要介绍该设计要解决的问题（满足用户什么需求或者解决现有设计什么问题）。

本设计旨在解决传统永久API Key存在的严重安全隐患问题。当前系统使用永久API Key，一旦Key泄露将导致长期未授权访问风险，且Key撤销依赖人工操作，响应延迟高。

本模块提供临时Key管理能力，支持：
1. **自动失效机制**：Key可根据TTL（生存时间）或调用次数限制自动失效
2. **灵活权限控制**：根据不同业务场景设置不同的有效期和调用次数
3. **安全可控访问**：降低Key泄露带来的安全风险

**设计总体目标**：
- 支持外部协作场景的临时API访问
- 提供可靠的Key鉴权和过期检测能力
- 确保高可用、高性能、安全的临时Key管理服务

### 1.2. 定义和缩写

> 定义或解释本文档中使用的所有专用名词和缩略语。

| 术语/缩写 | 全称 | 定义说明 |
|----------|------|---------|
| 临时Key | Ephemeral API Key | 具有TTL（生存时间）和最大调用次数限制的API访问凭证，格式为 "eph_" + UUID |
| TTL | Time To Live | Key的有效生存时间，单位为秒，过期后Key自动失效 |
| remaining | 剩余调用次数 | Key剩余可调用的次数，每次成功鉴权后递减，为0时Key用尽 |
| max_requests | 最大调用次数 | Key创建时设定的最大可调用次数上限 |
| 鉴权中间件 | Authentication Middleware | 拦截所有业务请求的中间件，负责临时Key验证，实现透明鉴权 |
| API | Application Programming Interface | 应用程序编程接口 |
| DFX | Design for X | 考虑安全性、可靠性、可测试性等质量属性的设计方法 |
| P95/P99 | 95th/99th Percentile | 排除异常值后的性能指标，表示95%/99%的请求都在此响应时间以内 |

### 1.3. 参考和引用

> 列出本文档编写过程中参考的其它文档或资料

1. **需求文档**：
   - `doc/requirement/requirement.md` - API Key临时访问管理系统需求分析文档
   - 系统需求文档路径：`agent-rules/ainative_requirement_analyst/产出/`

2. **总体设计文档**：
   - 暂无（本次为全新模块设计）

3. **参考的其他文档**：
   - 《设计质量评价参考.xlsx》
   - RESTful API格式规范v3.0
   - 安全性设计checklist
   - FMEA分析输出格式定义

---

## 2. 设计任务书

> 本设计目标书在设计开始前由总体设计人员填写下发给概要设计人员，责任追溯时，如果任务书不完整有遗漏，则为总体设计人员的责任。

> 概要设计人员遵照任务书要求完成设计，需自行检查是否达到任务书的要求，在"自检"这一列填写是否通过（如对于需求点，需指明相关描述所在的章节号）。

> 性能目标和整体目标不允许写"与XX相同"一类，如果与别的项目（或版本）相同，就把别的项目（或版本）的指标复制到这里。

### 2.1. 需求跟踪（必须覆盖需求矩阵中与本模块相关的所有需求点）

> [XXX模块需求分析.md]

| 编号 | 需求点名称 | 需求类型 | 需求点说明/验收条件 | 自检 |
|------|-----------|---------|------------------|------|
| 1.1 | 创建临时Key(F001) | 全新功能 | 支持创建具有TTL和调用次数限制的临时Key，参数校验正确，幂等性创建成功 | 见第3.1章 |
| 1.2 | 查询临时Key信息(F002) | 全新功能 | 支持查询Key的状态、剩余次数、过期时间等信息 | 见第3.1章 |
| 1.3 | 临时Key鉴权(F003) | 全新功能 | 中间件拦截请求，验证Key存在性、过期时间、剩余次数，三重校验 | 见第4.5章 |
| 1.4 | 计数递减(F004) | 全新功能 | 每次鉴权通过后原子性递减剩余次数，防止负数 | 见第6.1章 |
| 1.5 | 过期Key检测与拒绝(F005) | 全新功能 | 检测Key是否过期，过期后拒绝访问 | 见第4.5章 |
| 1.6 | 用尽Key检测与拒绝(F006) | 全新功能 | 检测Key剩余次数，为0时拒绝访问 | 见第4.5章 |
| 1.7 | 过期Key清理(F007) | 全新功能 | 定时扫描并删除过期Key，释放存储空间 | 见第6.2章 |
| 1.8 | 限流控制(F008) | 全新功能 | 基于IP和Key维度限流，返回429错误 | 见第6.3章 |

### 2.2. 模块整体目标

| 编号 | 目标项概述 | 对应的评审标准 | 标准值 | 自检 |
|------|-----------|---------------|--------|------|
| 2.1 | 性能 | 并发用户数 | ≥1000并发用户 | 见第5.2章 |
| | | P95响应时间 | <500ms | 见第5.2章 |
| | | P99响应时间 | <100ms | 见第5.2章 |
| | | 创建请求QPS | ≥100 QPS | 见第5.2章 |
| | | 鉴权请求QPS | ≥1000 QPS | 见第5.2章 |
| | | 缓存命中率 | ≥80% | 见第5.2章 |
| 2.2 | 资源开销 | 内存占用(单实例) | ≤500MB | 见第5.1章 |
| | | DISK占用 | Redis存储空间按需扩展 | 见第5.1章 |
| | | Redis连接数 | 最大1000 | 见第6.1章 |
| 2.3 | 安全性要求 | 防止被越权使用或者成为攻击点 | HTTPS传输、HTTP头防注入、暴力刷接口防护 | 见第4.6.1章 |
| | | 审计日志保留时间 | ≥90天 | 见第4.6.1章 |
| | | 敏感信息脱敏 | Key仅显示前4位和后4位 | 见第4.6.1章 |
| 2.4 | 可靠性要求 | 本业务模块的可靠性要求（也即可靠性能力目标） | 可用性≥99.9%（每月停机≤43.2分钟） | 见第4.6.2章 |
| | | Redis故障恢复时间 | ≤30秒 | 见第4.6.2章 |
| | | 计数操作一致性 | 强一致性，无竞态 | 见第4.6.2章 |
| 2.5 | 可测试性要求 | 单元测试覆盖率 | ≥80% | 见第4.6.3章 |
| | | 核心场景覆盖 | 100% | 见第4.6.3章 |
| 2.6 | 可调试性要求 | 日志可追踪性 | 结构化JSON日志，含request_id | 见第4.6.4章 |
| | | 故障诊断能力 | 支持调试接口，记录内部状态 | 见第4.6.4章 |
| 2.7 | 可运维性要求 | 实时监控 | 关键指标（请求量、成功率、响应时间、错误率） | 见第4.6.5章 |
| | | 告警响应时间 | <5分钟 | 见第4.6.5章 |
| 2.8 | 可扩展性要求 | 水平扩展能力 | 无状态服务，可线性扩展 | 见第4.6.6章 |
| | | 配置化参数 | 限流、缓存、清理参数可配置 | 见第4.6.6章 |
| 2.9 | 可复用性要求 | 鉴权中间件可复用 | 可在其他业务服务中复用 | 见第4.6.7章 |
| 2.10 | 兼容性 | 允许对接的版本 | 需集成鉴权中间件的业务服务 | 见第4.9章 |
| 2.11 | 其它 | 时间同步要求 | 所有服务器NTP时间同步，偏差≤5秒 | 见第4.6.2章 |

### 2.3. 流程要求

| 该文档是否需要外部评审？ | 是 |
|---------|-----|
| 需要评审的章节 | 第4章概要说明、第6章流程设计 |
| 审核人签名 | |
| 时间 | |

---

## 4. 概要说明

### 4.1. 背景描述

#### 4.1.1. 工作原理

> 描述本模块的主要工作原理，关键需求的设计思路。

本模块基于**中间件模式**和**Redis内存存储**实现临时API Key管理能力，主要工作机制如下：

**核心机制1：临时Key生成与存储**

- **技术实现**：基于UUID v4生成唯一Key标识，前缀"eph_"便于识别。使用Redis作为主存储，Hash类型存储Key元数据，String类型存储计数器。
- **工作流程**：
  1. 系统集成工程师通过API创建临时Key，指定ttl_seconds（生存时间）和max_requests（最大调用次数）
  2. 系统验证参数合法性（范围校验、类型校验）
  3. 生成UUID作为唯一标识，拼接"eph_"前缀
  4. 计算expire_at = 当前时间戳 + ttl_seconds
  5. 将Key信息存储到Redis：`ephemeral:key:{key_id}` (Hash类型，包含key_id, max_requests, remaining, status, created_at, expire_at)
  6. 初始化计数器：`ephemeral:count:{key_id}` = max_requests (String类型)
  7. 设置Redis Key的TTL为ttl_seconds，实现自动过期
  8. 返回完整Key信息和元数据给调用方
- **关键特性**：
  - 幂等性：相同参数创建时，检查Key是否已存在（通过params哈希索引），存在则返回现有Key
  - 原子性：所有操作在Redis流水线（Pipeline）中原子执行
  - 自动过期：利用Redis原生TTL机制，过期的Key会被自动删除

**核心机制2：透明鉴权与三重校验**

- **技术实现**：鉴权逻辑封装为中间件，在业务逻辑前统一拦截所有HTTP请求。
- **工作流程**：
  1. 客户端发起业务请求，HTTP头携带`X-Ephemeral-Key`
  2. 中间件拦截请求，提取临时Key
  3. **第一重校验-存在性检查**：查询Redis中的`ephemeral:key:{key_id}`，不存在则返回403
  4. **第二重校验-过期检测**：比较Key的expire_at与当前服务器时间，expire_at < now则返回403
  5. **第三重校验-调用次数检测**：查询计数器`ephemeral:count:{key_id}`，为0则返回403
  6. 校验通过后，原子性递减计数器：Redis DECR命令
  7. 将Key信息注入请求上下文，传递给业务逻辑
  8. 业务逻辑处理，返回业务响应
- **关键特性**：
  - 透明鉴权：业务代码无需修改，只需集成中间件
  - 原子性计数：使用Redis DECR命令，确保并发场景下准确性
  - 快速失败：三重校验按顺序执行，首个失败立即返回

**核心机制3：缓存优化**

- **技术实现**：使用Redis和本地两级缓存，热点Key数据缓存60秒。
- **工作流程**：
  1. 首次请求：查询Redis，将结果存入本地内存缓存（LRU淘汰策略）
  2. 后续请求：优先查询本地缓存，缓存未命中再查询Redis
  3. 缓存更新：当Key状态变更（如计数递减）时，同时更新缓存
- **关键特性**：
  - 降低Redis查询压力，提升P95响应时间<500ms
  - 缓存命中率目标≥80%
  - 缓存短暂性（60秒），确保数据最终一致性

**技术架构定位**：
本模块在系统中作为**独立的认证授权服务**，具有以下特点：
- **特点1**：作为业务服务的底层基础设施，提供认证能力，不直接处理业务逻辑
- **特点2**：无状态设计，支持水平扩展，多实例部署时共享Redis存储
- **特点3**：中间件模式实现，与业务逻辑解耦，易于集成和复用

#### 4.1.2. 应用场景

> 对本模块在客户处的应用场景进行分析。客户应用本模块解决什么问题，客户在哪些场合、有哪些方式来应用本模块，使用过程中有哪些操作，会发生哪些事件，需要得到什么处理结果？

**主场景1：外部协作者临时接入**

- **场景描述**：外部合作公司需要临时访问本系统API进行数据对接或项目协作
- **操作流程**：
  1) 外部协作者向系统集成工程师申请临时API访问权限，说明预期使用期限和调用频次
  2) 系统集成工程师通过管理接口创建临时Key，设置TTL（如7天）和最大调用次数（如1000次）
  3) 系统生成临时Key `eph_XXX`，通过安全渠道（邮件/工单系统）传递给外部协作者
  4) 外部协作者在API调用时，将Key置于HTTP头`X-Ephemeral-Key`中
  5) 鉴权中间件自动验证Key有效性：存在性、过期时间、剩余次数
  6) 验证通过后，请求传递给业务逻辑，返回业务数据
  7) 每次成功调用，剩余次数自动递减
  8) Key过期或用尽后，后续请求自动被拒绝
  9) 外部协作者收到403错误，联系系统集成工程师申请新Key
- **关键事件**：
  - Key创建成功：生成唯一标识、设置TTL和最大调用次数
  - 首次鉴权成功：验证通过，递减计数
  - Key即将过期：expire_at临近时发出告警
  - Key过期拒绝：返回403错误，提示Key已失效
  - Key用尽拒绝：remaining=0时返回403
- **预期结果**：外部协作者在指定有效期内、指定次数限制内成功访问系统API，过期/用尽后立即失去访问权限，降低长期泄露风险

**主场景2：API测试环境**

- **场景描述**：开发团队需要为测试环境创建短期有效的Access Token，用于自动化测试或手动测试
- **操作流程**：
  1) 测试管理员创建测试用临时Key，TTL设置为24小时，最大调用次数100000
  2) 自动化测试脚本使用该Key执行测试用例
  3) 每个测试请求经过鉴权中间件验证
  4) 测试完成后，Key自动过期失效
  5) 下次测试前重新创建新Key
- **关键事件**：
  - 大量并发请求：测试场景可能触发高并发鉴权
  - 计数器竞争：并发递减remaining字段
  - 缓存高命中：测试用Key被频繁访问，提升缓存命中率
- **预期结果**：测试环境支持高并发鉴权（1000 QPS），响应时间P95<500ms，测试完成后Key自动失效

**边界场景：Key泄露发现与紧急撤销**

- **场景描述**：临时Key被意外泄露，需要立即撤销访问权限
- **处理方式**：
  1) 人工接口操作：管理员调用删除接口，手动删除Redis中的Key记录
  2) 降级策略：如果删除接口不可用，修改Key的expire_at为当前时间，立即失效
- **预期结果**：泄露的Key被立即撤销访问权限
- **降级策略**：
  - 手动删除Key后，Redis中不再存在该记录
  - 后续请求返回403 EPHEMERAL_KEY_INVALID
  - 已存在的连接继续完成，新连接被拒绝

#### 4.1.3. 对手分析

> 如果竞争对手有类似功能，本节对竞争对手的功能实现进行分析，说明对手的方案的优缺点，以及借鉴的地方。

**方案1：AWS临时访问凭证(IAM STS)**

- **方案描述**：AWS IAM STS (Security Token Service) 提供临时安全凭证，具有可配置的有效期（15分钟到12小时）和细粒度权限控制
- **优势**：
  - 权限控制精细：支持基于策略的细粒度权限控制
  - 自动过期：时间到后自动失效
  - 身份集成：与AWS IAM体系紧密集成
- **劣势**：
  - 不限制调用次数：仅限制有效期，无法限制API调用频次
  - 平台绑定：深度绑定AWS生态系统，适用场景受限
- **我们的借鉴**：
  - 学习其细粒度权限控制设计思路，未来可扩展为基于资源/操作的权限控制

**方案2：JWT (JSON Web Tokens)**

- **方案描述**：JWT是一种无状态的令牌机制，Token中包含过期时间和用户信息，服务器端无需存储Token状态
- **优势**：
  - 无状态：服务器无需存储Token，水平扩展成本低
  - 标准化：RFC 7519标准，社区支持广泛
  - 自包含：Token中携带用户信息，减少数据库查询
- **劣势**：
  - 无法主动撤销：Token一旦签发，在有效期内无法主动撤销
  - 调用次数不可控：无法累计和限制API调用次数
- **我们的借鉴**：
  - 避免无状态设计，采用Redis存储确保可控性
  - 支持主动撤销机制，满足Key泄露的紧急情况处理

**业界方案对比**：

| 对比维度 | AWS IAM STS | JWT | 我们的方案 | 差异化优势 |
|---------|-------------|------|-----------|-----------|
| 有效期支持 | 支持，15分钟-12小时 | 支持，任意时间 | 支持，0-365天 | 更灵活的长期场景支持 |
| 调用次数限制 | 不支持 | 不支持 | 支持，1-100万次 | 独特的按次计费能力 |
| 主动撤销 | 支持 | 不支持 | 支持（手动删除） | 满足紧急撤销需求 |
| 存储需求 | 服务端存储 | 无状态 | Redis存储 | 平衡可控性与扩展性 |
| 计数并发安全 | AWS保证 | N/A | Redis原子操作保证 | 确保高并发场景准确性 |

**设计启示**：
1. 借鉴AWS STS的权限控制理念，未来扩展Key的细粒度资源访问权限
2. 避免JWT无法撤销的问题，采用Redis存储方案确保可控性
3. 提供调用次数限制特性，满足按次计费和防滥用场景

---

### 4.2. 方案选型

> 此章节，需要使用方案选型表对核心需求项的多个可行方案进行选型，确定最终采用的实现方案。
>
> 此处简述本设计的可供选型方案，并说明最终所选的方案，以及选择该方案的原因。**此章节需最先完成，并且方案选型表讨论通过，才能展开下一步的设计工作**。参考：1.5.2 方案设计
>
> 说明：
> 1、合理的方式，应该是如下用打分的方式进行判断
> 2、如果打分有困难，至少应该填写黄底色框，并叙述最终所选择方案的优点、风险和缺点，目的是只有考虑周全的方案才是合理的，凭借个人经验、对评估准则个人有个人看法的，所选择的方案有可能存在重大风险，埋下地雷。

#### 4.2.1. 数据存储方案选型

##### 4.2.1.1 方案1描述：Redis内存存储

**方案概述**：使用Redis作为Key信息的唯一存储，利用Redis的TTL机制实现自动过期，Hash类型存储Key元数据，String类型存储计数器。

**技术实现**：
- 核心技术：Redis 6.0+，支持Pipeline和Lua脚本
- 实现方式：
  - Key元数据：`ephemeral:key:{key_id}` (Hash) 存储key_id, max_requests, status, created_at, expire_at
  - 计数器：`ephemeral:count:{key_id}` (String) 存储remaining
  - 幂等索引：`ephemeral:idempotent:{params_hash}` (Set) 存储已创建的参数组合
  - 利用Redis原生TTL实现过期Key自动删除

**优势**：
1. 优势1：高性能访问，内存读写延迟<1ms，满足P99<100ms要求
2. 优势2：原生TTL支持，过期的Key自动被Redis清理，无需后台清理任务
3. 优势3：原子操作支持，DECR命令确保计数器并发准确性
4. 优势4：数据结构丰富，Hash、String、Set满足多样化存储需求

**劣势**：
1. 劣势1：内存成本高，数据持久化依赖RDB/AOF，重启可能丢失部分数据
2. 劣势2：内存容量有限，需规划Key的最大数量（如100万个Key约需1GB内存）
3. 劣势3：无复杂查询能力，无法直接查询"所有已过期Key"，需SCAN遍历

##### 4.2.1.2 方案2描述：PostgreSQL关系型数据库

**方案描述**：使用PostgreSQL作为Key信息的持久化存储，定时任务扫描并删除过期Key，采用乐观锁实现计数器原子性递减。

**技术实现**：
- 核心技术：PostgreSQL 14+，支持TTL索引和并发控制
- 实现方式：
  - 数据表：`ephemeral_keys` 表，字段(key_id, key_value, max_requests, remaining, status, created_at, expire_at)
  - TTL索引：在expire_at字段上创建B-Tree索引，支持过期Key高效查询
  - 定时清理：Cron任务每5分钟扫描`expire_at < now`的记录并删除
  - 计数器更新：使用`UPDATE ephemeral_keys SET remaining = remaining - 1 WHERE key_id = $1 AND remaining > 0`实现原子递减

**优势**：
1. 优势1：数据持久可靠，ACID保证，重启不丢失数据
2. 优势2：复杂查询能力强，可按任意维度查询（如按创建者、按状态、按过期时间）
3. 优势3：内存占用可控，数据存储在磁盘，内存仅需缓存热点数据
4. 优势4：运维成熟度高，备份恢复、主从同步、性能监控工具完善

**劣势**：
1. 劣势1：I/O性能瓶颈，单次查询延迟10-50ms，难以满足P99<100ms要求
2. 劣势2：并发竞争，高并发递减remaining可能导致锁等待和死锁
3. 劣势3：后台清理开销，定时扫描大量记录，可能影响数据库性能
4. 劣势4：原子递减复杂，需要考虑事务隔离级别和乐观锁重试机制

##### 4.2.1.3 方案3描述：Redis + PostgreSQL混合存储

**方案概述**：Redis作为热数据存储，PostgreSQL作为冷数据持久化，Key创建时同时写入两者，查询时优先Redis，失败时降级PostgreSQL。

**技术实现**：
- 核心技术：Redis 6.0 + PostgreSQL 14，双写策略，降级查询
- 实现方式：
  - 创建流程：事务确保同时写入Redis和PostgreSQL，任一失败则回滚
  - 查询流程：优先查询Redis，失败时查询PostgreSQL，成功后回写Redis
  - 同步机制：定时任务定期比对两份数据，补全缺失记录
  - 清理机制：Redis依赖TTL，PostgreSQL定时任务扫描过期记录

**优势**：
1. 优势1：高性能+持久化，Redis提供高性能访问，PostgreSQL提供持久化保障
2. 优势2：容错能力，Redis故障时降级PostgreSQL，PostgreSQL故障时Redis仍可短期服务
3. 优势3：复杂查询支持，PostgreSQL提供全面查询能力
4. 优势4：数据可靠性，双写确保数据不丢失，比对机制保证一致性

**劣势**：
1. 劣势1：复杂度高，双写、降级、比对逻辑增加实现复杂度
2. 劣势2：数据一致性风险，Redis和PostgreSQL数据可能不一致
3. 劣势3：资源开销大，同时维护两个存储系统，成本翻倍
4. 劣势4：性能不稳定，降级查询时响应时间会波动（1ms → 50ms）

##### 4.2.1.4 方案选型结果

**评估表格**：

| 方案名称 | 性能 | 成本 | 可靠性 | 可扩展性 | 易实现 |
| -------- | ------------------- | ------- | ------------------ | ------------ | ------------ |
| 方案1: Redis内存存储 | 高,单次查询<1ms,支持1000+ QPS | 中,需Redis集群，内存成本较高 | 中,依赖RDB持久化，重启可能丢失少量数据 | 中,主从扩展支持，内存容量有限 | 高,1-2周完成 |
| 方案2: PostgreSQL关系型数据库 | 中,单次查询10-50ms,支持100-200 QPS | 低,利用现有数据库资源，无额外成本 | 高,ACID保证，数据持久可靠 | 高,分库分表支持，无容量瓶颈 | 中,2-3周完成 |
| 方案3: Redis + PostgreSQL混合存储 | 中,Redis查询<1ms,降级时50ms | 高,需维护两套系统，成本翻倍 | 高,双写保障，容错能力强 | 中,需同时扩展两套系统 | 低,3-4周完成 |

**最终选择**：方案一：Redis内存存储

**选择理由**：
1. 性能满足高并发鉴权需求，单次查询<1ms，P99响应时间<100ms
2. 成本可控，Redis集群中等成本，内存容量100万Key约1GB
3. 实现简单，无需复杂的双写、降级、比对逻辑，1-2周可完成
4. 原子操作支持，DECR命令确保计数器并发准确性，无需乐观锁
5. 原生TTL支持，过期的Key自动清理，无需后台任务

**方案不足及缓解措施**：
- **不足1**：可靠性中等，依赖RDB持久化，重启可能丢失少量数据
  - **缓解**：配置Redis AOF持久化，降低数据丢失风险；监控Redis内存使用，预留20%余量
- **不足2**：内存容量有限，存储大量Key时内存成本较高
  - **缓解**：设置Key的最大TTL限制（365天），配置Redis最大内存淘汰策略LRU；监控Key数量，超过阈值告警
- **不足3**：无复杂查询能力，无法直接查询"所有已过期Key"
  - **缓解**：使用SCAN命令遍历Keys，批量删除过期Key（保留定时清理任务Plan B）

---

#### 4.2.2. 计数器实现方案选型

##### 4.2.2.1 方案1描述：Redis DECR原子命令

**方案概述**：使用Redis的DECR命令实现计数器原子递减，在高并发场景下保证准确性。

**技术实现**：
- 核心技术：Redis DECR命令，Lua脚本
- 实现方式：
  - 初始化：`SET ephemeral:count:{key_id} {max_requests}`
  - 递减：`DECR ephemeral:count:{key_id}`，返回递减后的值
  - 防止负数：`DECR`返回-1时，使用INCR回滚，并标记Key为exhausted
  - 批量操作：使用Lua脚本实现"检查+递减"原子操作 `if current > 0 then decr else return -1 end`

**优势**：
1. 优势1：原子性强，Redis单线程执行，DECR命令原子保证无竞态
2. 优势2：性能高，单次操作延迟<1ms，满足高并发场景
3. 优势3：实现简单，无锁、无事务，代码量少

**劣势**：
1. 劣势1：无重试机制，操作失败后需要自行处理
2. 劣势2：日志记录困难，需要手动包装DECR操作并记录日志

##### 4.2.2.2 方案2描述：Redis + Redis分布式锁

**方案概述**：使用Redis分布式锁（Redlock算法）保护计数器递减操作，在获取锁后读取+判断+写入。

**技术实现**：
- 核心技术：Redlock算法，Redis SET NX EX命令
- 实现方式：
  - 获取锁：`SET ephemeral:lock:{key_id} {lock_id} NX EX 10`，10秒超时
  - 读取当前值：`GET ephemeral:count:{key_id}`
  - 判断并递减：如果>0则SET新值，否则不操作
  - 释放锁：`DEL ephemeral:lock:{key_id}`，校验lock_id避免误删
  - 重试机制：获取锁失败时，指数退避重试（最大3次）

**优势**：
1. 优势1：逻辑灵活，可以在锁内执行复杂逻辑（如更新状态、记录日志）
2. 优势2：可观测性强，获取锁、释放锁有明确的日志记录

**劣势**：
1. 劣势1：性能开销大，获取锁+释放锁增加2个Redis操作，延迟增加
2. 劣势2：锁竞争严重，高并发场景下大量请求争抢锁，等待时间长
3. 劣势3：死锁风险，锁超时设置不当可能导致客户端长时间等待

##### 4.2.2.3 方案3描述：PostgreSQL乐观锁

**方案概述**：使用PostgreSQL的UPDATE WHERE条件实现乐观锁，并发更新时检查版本号或remaining字段。

**技术实现**：
- 核心技术：PostgreSQL行锁、UPDATE WHERE条件的原子性
- 实现方式：
  - 读取当前值：`SELECT remaining FROM ephemeral_keys WHERE key_id = $1`
  - 原子更新：`UPDATE ephemeral_keys SET remaining = remaining - 1 WHERE key_id = $1 AND remaining > 0`
  - 检查影响行数：影响1行表示成功，影响0行表示remaining=0已用尽
  - 重试机制：影响0行时，返回用尽错误

**优势**：
1. 优势1：数据持久可靠，ACID保证，数据不丢失
2. 优势2：查询灵活，可同时查询其他字段并在一次事务中更新

**劣势**：
1. 劣势1：I/O性能差，数据库查询延迟10-50ms
2. 劣势2：锁竞争严重，高并发下UPDATE操作排队

##### 4.2.2.4 方案选型结果

**评估表格**：

| 方案名称 | 性能 | 可靠性 | 可扩展性 | 易实现 |
| -------- | -------------------- | ------------------------ | ---------- | ------------ |
| 方案1: Redis DECR原子命令 | 高,单次操作<1ms | 高,原子操作保证一致性 | 高,无并发瓶颈 | 高,1周完成 |
| 方案2: Redis + 分布式锁 | 中,获取锁+操作<10ms | 高,锁保护一致性 | 中,锁竞争限制并发 | 中,2周完成 |
| 方案3: PostgreSQL乐观锁 | 低,数据库查询10-50ms | 高,ACID保证 | 低,数据库连接限制 | 中,1周完成 |

**最终选择**：方案一：Redis DECR原子命令

**选择理由**：
1. 性能满足P99<100ms要求，单次操作<1ms
2. 可靠性高，原子操作确保无竞态
3. 实现简单，无需复杂的锁管理
4. 与数据存储方案一致，技术栈统一

**方案不足及缓解措施**：
- **不足**：操作失败时无重试机制
  - **缓解**：DECR操作失败时，立即返回错误，由上层调用方决定是否重试；核心鉴权逻辑不做重试，避免重复递减

---

### 4.3. 静态结构

> 本章节描述模块中各软件单元（子模块或类）之间的结构关系，使用静态视图方式描述（比如类图、结构图等）。即整个模块可以分解为哪些软件单元，这些软件单元相互之间是什么关系，以及他们是怎么协作完成整体工作任务的。
>
> 本章节还需描述那些作为流程间协作纽带的公共数据结构，比如连接跟踪模块的连接表。本章对数据结构进行概要描述，主要描述数据结构设计意图以及与其它数据结构之间的关系，帮助理解围绕该数据结构设计的概要流程。详细定义可以放在后续章节给出。

本模块采用**分层中间件架构**设计，整体架构如下：

**架构图（使用Mermaid graph TB）**：

```mermaid
graph TB
    Client[客户端]

    subgraph "API层"
        CreateKeyAPI[创建临时Key API<br/>POST /api/v1/ephemeral-keys]
        QueryKeyAPI[查询临时Key API<br/>GET /api/v1/ephemeral-keys/{key_id}]
    end

    subgraph "中间件层"
        AuthMiddleware[鉴权中间件<br/>EphemeralKeyAuthMiddleware]
        RateLimitMiddleware[限流中间件<br/>RateLimitMiddleware]
    end

    subgraph "服务层"
        KeyService[临时Key服务<br/>EphemeralKeyService]
        KeyGenerator[Key生成器<br/>KeyGenerator]
        IdempotentManager[幂等性管理器<br/>IdempotentManager]
    end

    subgraph "存储层"
        RedisCluster[Redis集群<br/>ephemeral:key:{key_id}<br/>ephemeral:count:{key_id}]
        LocalCache[本地缓存<br/>LRU Cache]
    end

    subgraph "后台层"
        CleanupTask[过期Key清理任务<br/>CleanupScheduledTask]
    end

    Client --> CreateKeyAPI
    Client --> QueryKeyAPI
    Client --> AuthMiddleware
    Client --> RateLimitMiddleware

    AuthMiddleware --> KeyService
    RateLimitMiddleware --> KeyService
    CreateKeyAPI --> KeyService
    QueryKeyAPI --> KeyService

    KeyService --> KeyGenerator
    KeyService --> IdempotentManager
    KeyService --> RedisCluster
    KeyService --> LocalCache

    CleanupTask --> RedisCluster

    KeyService -.依赖.-> RedisCluster
    KeyService -.缓存优化.-> LocalCache
```

**模块关系说明**：

| 模块/组件 | 职责说明 | 依赖关系 |
|----------|----------|---------|
| **客户端** | 发起API请求，在HTTP头携带临时Key | 依赖鉴权中间件进行身份验证 |
| **创建Key API** | 接收创建请求，参数校验，调用服务层 | 依赖KeyService |
| **查询Key API** | 接收查询请求，返回Key状态信息 | 依赖KeyService |
| **鉴权中间件** | 拦截业务请求，验证Key有效性（存在性、过期、次数），注入上下文 | 依赖KeyService鉴权核心逻辑 |
| **限流中间件** | 基于IP和Key维度限流，防止恶意刷接口 | 依赖Redis存储计数器 |
| **临时Key服务** | 核心业务逻辑，Key创建、查询、鉴权、计数递减 | 依赖Key生成器、幂等性管理器、Redis、本地缓存 |
| **Key生成器** | 生成UUID，构建eph_前缀Key | 无外部依赖 |
| **幂等性管理器** | 计算参数哈希，维护幂等性索引 | 依赖Redis存储幂等索引 |
| **Redis集群** | 存储Key元数据、计数器、幂等索引 | 被服务层、中间件依赖 |
| **本地缓存** | 缓存热点Key信息，提升查询性能 | 被服务层依赖 |
| **过期Key清理任务** | 定时扫描删除过期的Key，释放存储空间（Plan B） | 依赖Redis |

**关键数据结构概述**：

1. **Key元数据** (`ephemeral:key:{key_id}`, Hash类型)
   - **字段**：key_id, max_requests, status, created_at, expire_at
   - **关系**：与计数器通过key_id关联
   - **用途**：存储Key的基本信息和状态

2. **计数器** (`ephemeral:count:{key_id}`, String类型)
   - **字段**：remaining (整数，当前剩余次数)
   - **关系**：与Key元数据通过key_id关联
   - **用途**：原子性管理调用次数，DECR命令递减

3. **幂等索引** (`ephemeral:idempotent:{params_hash}`, Set类型)
   - **字段**：key_id (已创建的Key ID)
   - **关系**：与Key元数据通过key_id关联
   - **用途**：支持相同参数不重复创建

---

### 4.4. 对软件总体架构的影响

> 本章节描述本次新增及调整模块对软件总体架构的影响点。

本次设计对现有系统架构的影响如下：

**1. 新增模块/服务**
- **模块名称**：EphemeralKey临时访问管理服务
- **影响范围**：作为独立认证授权服务，为所有业务接口提供临时Key能力
- **集成方式**：
  - 业务服务集成鉴权中间件（EphemeralKeyAuthMiddleware）
  - 中间件透明拦截HTTP请求，验证Key有效性
  - 通过HTTP头`X-Ephemeral-Key`传递临时Key
- **接口变更**：无现有接口变更，仅新增2个管理接口（创建Key、查询Key）

**2. 调整现有模块**
- **调整模块**：所有需要支持临时Key访问的业务服务
- **调整内容**：
  - 在业务服务中引入`EphemeralKeyAuthMiddleware`中间件
  - 配置中间件拦截规则（如指定需要鉴权的API路径）
  - 鉴权失败时，业务接口不会被调用，直接返回403错误
- **影响评估**：
  - 对现有业务逻辑无影响，中间件透明拦截
  - 需要业务服务配置变更，但代码无需修改
- **兼容性**：
  - 向下兼容：现有永久Key可继续使用，本模块为增量功能
  - 配置兼容：中间件可配置启用/禁用，不影响已有认证方案

**3. 基础设施变更**
- **新增组件**：Redis集群
- **资源需求**：
  - 内存：100万Key约需1GB，考虑增长预留2GB
  - CPU：QPS 1000，约消耗2-4核
  - 网络：内网带宽100Mbps
- **部署变更**：
  - 部署Redis主从架构或Cluster模式
  - 配置Redis AOF持久化（appendfsync everysec）
  - 配置Redis最大内存和淘汰策略（maxmemory 2GB, allkeys-lru）
  - 配置运维监控（Prometheus + Grafana）

**4. 数据模型变更**
- **新增数据表**：无（使用Redis存储，无需数据库表）
- **修改现有表**：无
- **数据迁移**：不涉及

**5. 性能影响**
- **系统性能影响**：
  - 新增中间件层，每个请求增加1-2次Redis查询（鉴权+计数递减）
  - Redis查询延迟<1ms，对整体性能影响轻微
  - 缓存命中率≥80%时，热点Key查询从本地缓存读取，延迟<0.1ms
- **资源消耗**：
  - CPU：中间件逻辑轻量，CPU消耗<5%
  - 内存：本地缓存LRU策略，缓存10000个Key约需50MB
  - 网络：每次鉴权和计数递减产生Redis网络交互
- **性能优化措施**：
  - Redis Pipeline批量操作
  - 本地缓存热点Key（60秒TTL）
  - 连接池复用Redis连接
  - 避免N+1查询问题

---

### 4.5. 概要流程

> 说明本模块的基本设计概念和处理流程动态视图，尽量使用图表的形式，并描述其具体步骤。本节描述的流程一般是那些涉及到多个子模块(或类)的流程。

#### 4.5.1. 创建临时Key流程

**流程概述**：系统集成工程师调用创建接口，生成具有TTL和调用次数限制的临时Key

**流程图（使用Mermaid sequenceDiagram）**：

```mermaid
sequenceDiagram
    participant Admin as 系统集成工程师
    participant API as 创建Key API
    participant Service as 临时Key服务
    participant Generator as Key生成器
    participant Idempotent as 幂等性管理器
    participant Redis as Redis存储
    participant Cache as 本地缓存

    Admin->>API: POST /api/v1/ephemeral-keys<br/>{ttl_seconds: 600, max_requests: 100}
    API->>API: 参数校验(类型/range)

    alt 参数校验失败
        API-->>Admin: 400 INVALID_TTL/INVALID_MAX_REQUESTS
    else 参数校验成功
        API->>Service: createKey(ttl, max_requests)
        Service->>Idempotent: 计算参数哈希
        Idempotent->>Redis: GET ephemeral:idempotent:{hash}

        alt 幂等索引命中
            Redis-->>Idempotent: 返回已存在的key_id
            Idempotent-->>Service: 返回幂等Key
        else 幂等索引未命中
            Service->>Generator: generateUUID()
            Generator-->>Service: 返回UUID
            Service->>Service: 构建key_id = "eph_" + UUID
            Service->>Service: 计算expire_at = now + ttl

            Note over Service,Redis: 使用Pipeline原子写入<br/>1. 写入Key元数据<br/>2. 初始化计数器<br/>3. 设置Redis TTL

            Service->>Redis: Pipeline:<br/>HSET ephemeral:key:{key_id}<br/>SET ephemeral:count:{key_id}<br/>SETEX ephemeral:key:{key_id} {ttl}
            Redis-->>Service: 写入成功

            Service->>Cache: 缓存Key信息(60秒)
            Service->>Idempotent: 记录幂等索引
            Idempotent->>Redis: SADD ephemeral:idempotent:{hash} {key_id}
        end

        API-->>Admin: 200 success<br/>{key, expire_at, remaining: max_requests}
    end
```

**流程步骤说明表格**：

| 步骤 | 执行者 | 操作 | 成功条件 | 失败处理 |
|------|--------|------|---------|---------|
| 1 | 系统集成工程师 | 发起创建请求 | 请求头携带认证Token | 返回401 UNAUTHORIZED |
| 2 | 创建Key API | 参数校验 | ttl_seconds在[0,31536000]，max_requests在[1,1000000] | 返回400 INVALID_TTL/INVALID_MAX_REQUESTS |
| 3 | 临时Key服务 | 计算参数哈希 | 哈希算法一致性 | 计算失败，返回500 |
| 4 | 幂等性管理器 | 查询幂等索引 | Redis查询成功 | 查询失败，返回503 |
| 5 | 临时Key服务 | 判断幂等性 | 索引未命中或命中 | 命中则返回已存在Key |
| 6 | Key生成器 | 生成UUID | UUID唯一性和格式正确 | 生成失败，返回500 |
| 7 | 临时Key服务 | 计算expire_at | 时间计算正确 | 时间计算错误，返回500 |
| 8 | Redis存储 | Pipeline原子写入 | 所有命令执行成功 | 写入失败，返回503 SERVICE_UNAVAILABLE |
| 9 | 本地缓存 | 缓存Key信息 | 缓存写入成功 | 缓存失败，不影响主流程 |
| 10 | 幂等性管理器 | 记录幂等索引 | Redis SADD成功 | 记录失败，不影响主流程 |
| 11 | 创建Key API | 返回响应 | 响应格式正确 | 返回500 |
| 12 | 系统集成工程师 | 接收Key信息 | 接收完整响应 | 网络错误，重新发起请求 |

**异常处理**：
1. **Redis访问失败**：记录错误日志，返回503 SERVICE_UNAVAILABLE，建议稍后重试
2. **UUID生成失败**：记录错误日志，返回500 INTERNAL_ERROR
3. **时间计算溢出**：验证ttl_seconds范围，防止时间溢出
4. **幂等索引并发冲突**：使用Redis SET NX命令，避免重复创建

---

#### 4.5.2. 临时Key鉴权流程

**流程概述**：业务请求携带临时Key，中间件拦截并验证Key有效性（存在性、过期时间、剩余次数），然后递减计数器

**流程图（使用Mermaid sequenceDiagram）**：

```mermaid
sequenceDiagram
    participant Client as 客户端
    participant Mw as 鉴权中间件
    participant Cache as 本地缓存
    participant Redis as Redis存储
    participant Bz as 业务逻辑

    Client->>Mw: HTTP请求<br/>Header: X-Ephemeral-Key: eph_XXX
    Mw->>Mw: 提取临时Key

    alt Key未携带
        Mw-->>Client: 401 UNAUTHORIZED<br/>提示需要临时Key
    else Key已携带
        Mw->>Cache: 查询本地缓存

        alt 缓存命中
            Cache-->>Mw: 返回Key信息
        else 缓存未命中
            Mw->>Redis: HGET ephemeral:key:{key_id}

            alt Key不存在
                Redis-->>Mw: 返回nil
                Mw-->>Client: 403 EPHEMERAL_KEY_INVALID<br/>Key不存在
            else Key存在
                Redis-->>Mw: 返回Key元数据

                Note over Mw: 第一重校验：存在性检查<br/>PASS

                Mw->>Mw: 比较expire_at与now

                alt Key已过期(expire_at < now)
                    Mw->>Cache: 更新缓存status=expired
                    Mw-->>Client: 403 EPHEMERAL_KEY_INVALID<br/>Key已过期
                else Key未过期
                    Note over Mw: 第二重校验：过期检测<br/>PASS

                    Mw->>Redis: GET ephemeral:count:{key_id}

                    alt Key已用尽(remaining=0)
                        Redis-->>Mw: 返回0
                        Mw->>Cache: 更新缓存exhausted=true
                        Mw-->>Client: 403 EPHEMERAL_KEY_INVALID<br/>Key已用尽
                    else Key有效(remaining>0)
                        Note over Mw: 第三重校验：调用次数检测<br/>PASS

                        Mw->>Redis: DECR ephemeral:count:{key_id}
                        Redis-->>Mw: 返回新的remaining

                        Mw->>Cache: 更新缓存remaining

                        Mw->>Bz: 注入上下文并转发请求
                        Bz-->>Client: 业务响应
                    end
                end
            end
        end
    end
```

**流程步骤说明表格**：

| 步骤 | 执行者 | 操作 | 成功条件 | 失败处理 |
|------|--------|------|---------|---------|
| 1 | 客户端 | 发起业务请求 | HTTP头携带临时Key | 无Header，后续处理 |
| 2 | 鉴权中间件 | 提取临时Key | Key格式正确 | Key为空，返回401 |
| 3 | 本地缓存 | 查询Key信息 | 缓存命中 | 缓存未命中，查询Redis |
| 4 | Redis存储 | 查询Key元数据 | Key存在 | Key不存在，返回403 |
| 5 | 鉴权中间件 | 比较expire_at | expire_at >= now | Key过期，返回403 |
| 6 | Redis存储 | 查询计数器 | remaining > 0 | remaining=0，返回403 |
| 7 | Redis存储 | 递减计数器(DECR) | 操作成功，返回新值 | 操作失败，返回500 |
| 8 | 鉴权中间件 | 更新本地缓存 | 缓存写入成功 | 缓存失败，不影响主流程 |
| 9 | 鉴权中间件 | 注入上下文 | 上下文注入成功 | 注入失败，返回500 |
| 10 | 业务逻辑 | 处理业务请求 | 业务正常处理 | 业务异常，返回业务错误码 |
| 11 | 客户端 | 接收业务响应 | 响应解析成功 | 响应解析失败 |

**异常处理**：
1. **数据库访问失败**：返回503 SERVICE_UNAVAILABLE，记录错误日志，建议稍后重试
2. **缓存更新失败**：记录警告日志，不影响主流程
3. **DECR失败**：返回500 INTERNAL_ERROR，记录错误日志
4. **时间同步偏差**：监控NTP时间同步，偏差>5秒触发告警

---

## 3. 对外接口

> 描述本模块需要提供哪些对非本模块的功能接口以及对应的支持自动化测试接口，对外接口需要遵守公司定义的API规范

### 3.1. API接口

> 如果未对外提供API接口，本章节可以忽略。Api接口：以api或rpc等形式提供给外部模块的接口。

#### API接口总览

| API路径  | 方法 | 功能类型 | 描述 | 所属业务仓库 | 代码位置       |
| -------- | ----- | -------- | ---- | ------------ | -------------- |
| /api/v1/ephemeral-keys | POST | 全新 | 创建临时Key | API Key临时访问管理 | 待确定 |
| /api/v1/ephemeral-keys/{key_id} | GET | 全新 | 查询临时Key信息 | API Key临时访问管理 | 待确定 |

#### 接口1: 创建临时Key (POST /api/v1/ephemeral-keys)

**接口信息**:

- **方法**: POST
- **路径**: /api/v1/ephemeral-keys
- **功能**: 创建具有TTL和调用次数限制的临时API Key
- **认证**: 需要系统管理员权限（Bearer Token）
- **代码位置**: 待确定
- **幂等性**: 支持幂等性创建，相同参数返回已存在的Key

**请求体**:

| 参数名 | 类型 | 方向 | 必填 | 说明 | 约束 |
|-------|------|------|------|------|------|
| ttl_seconds | Integer | in | 是 | Key的有效生存时间（秒） | [0, 31536000]，整数类型 |
| max_requests | Integer | in | 是 | Key的最大调用次数 | [1, 1000000]，整数类型 |

**请求体示例**:
```json
{
    "ttl_seconds": 600,
    "max_requests": 100
}
```

**响应体**:

| 参数名 | 类型 | 方向 | 说明 |
|-------|------|------|------|
| code | Integer | out | 状态码，200表示成功 |
| message | String | out | 响应消息 |
| data | Object | out | 返回数据 |

**data字段说明**:

| 参数名 | 类型 | 说明 |
|-------|------|------|
| key | String | 生成的临时Key，格式为"eph_" + UUID |
| expire_at | Long | Key过期时间戳（Unix时间戳，秒） |
| remaining | Integer | 剩余调用次数 |

**成功响应示例**:
```json
{
    "code": 200,
    "message": "success",
    "data": {
        "key": "eph_a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6",
        "expire_at": 1709251800,
        "remaining": 100
    }
}
```

**错误响应**:

| 错误码 | message | 说明 |
|-------|---------|------|
| 400 | INVALID_TTL | ttl_seconds格式错误或超出范围[0,31536000] |
| 400 | INVALID_MAX_REQUESTS | max_requests格式错误或超出范围[1,1000000] |
| 401 | UNAUTHORIZED | 未认证或权限不足 |
| 403 | PERMISSION_DENIED | 无创建临时Key的权限 |
| 503 | SERVICE_UNAVAILABLE | 存储服务不可用 |

**错误响应示例**:
```json
{
    "code": 400,
    "message": "INVALID_TTL",
    "data": null
}
```

---

#### 接口2: 查询临时Key信息 (GET /api/v1/ephemeral-keys/{key_id})

**接口信息**:

- **方法**: GET
- **路径**: /api/v1/ephemeral-keys/{key_id}
- **功能**: 查询临时Key的状态、剩余次数、过期时间等信息
- **认证**: 需要系统管理员权限（Bearer Token）
- **代码位置**: 待确定

**路径参数**:

| 参数名 | 类型 | 方向 | 必填 | 说明 | 约束 |
|-------|------|------|------|------|------|
| key_id | String | path | 是 | Key ID或完整Key字符串 | 格式: "eph_" + 32位UUID，长度1-100字符 |

**请求示例**:
```
GET /api/v1/ephemeral-keys/eph_a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6
```

**响应体**:

| 参数名 | 类型 | 方向 | 说明 |
|-------|------|------|------|
| code | Integer | out | 状态码，200表示成功 |
| message | String | out | 响应消息 |
| data | Object | out | 返回数据 |

**data字段说明**:

| 参数名 | 类型 | 说明 |
|-------|------|------|
| key_id | String | Key ID |
| expire_at | Long | Key过期时间戳（Unix时间戳，秒） |
| max_requests | Integer | 最大调用次数 |
| remaining | Integer | 剩余调用次数 |
| status | String | Key状态：active(有效)、expired(已过期)、exhausted(已用尽) |

**成功响应示例**:
```json
{
    "code": 200,
    "message": "success",
    "data": {
        "key_id": "eph_a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6",
        "expire_at": 1709251800,
        "max_requests": 100,
        "remaining": 90,
        "status": "active"
    }
}
```

**错误响应**:

| 错误码 | message | 说明 |
|-------|---------|------|
| 400 | INVALID_KEY_FORMAT | Key格式错误，缺少前缀或UUID格式不正确 |
| 404 | KEY_NOT_FOUND | Key不存在 |
| 401 | UNAUTHORIZED | 未认证或权限不足 |
| 403 | PERMISSION_DENIED | 无查询其他人Key的权限 |

**错误响应示例**:
```json
{
    "code": 404,
    "message": "KEY_NOT_FOUND",
    "data": null
}
```

---

### 3.2. 消息接口

> 如果未对外提供消息接口，本章节可以忽略。消息接口：以进程/实体间传递的消息为接口

**不涉及**：本需求不涉及消息队列（MQ）接口，所有功能基于HTTP接口和Redis存储实现。

---

## 5. 数据结构设计

### 5.1. 配置文件定义

> 定义相应的配置文件格式，存储方式，存储路径，各字段代表什么意义。如果是存储在数据库中，需说明数据库名，表名。

#### 5.1.1. 配置文件格式

**配置存储方式**：

- 配置文件格式: Pydantic BaseSettings
- 配置文件路径: `api-key-service/config/app_config.yaml`
- 环境变量支持: 支持通过环境变量覆盖配置项
- 配置加载时机: 应用启动时加载

**配置分组**：

- **Redis配置**: RedisConfig
- **临时Key配置**: EphemeralKeyConfig
- **缓存配置**: CacheConfig
- **限流配置**: RateLimitConfig
- **清理任务配置**: CleanupConfig
- **日志配置**: LogConfig

#### 5.1.2. 配置项定义

**配置分组1: Redis配置 (RedisConfig)**

| 配置项 | 类型 | 默认值 | 必填 | 说明 | 验证规则 | 增量/全新 |
|-------|------|--------|------|------|----------|---------|
| redis_host | str | localhost | 是 | Redis主机地址 | 主机名或IP格式正确 | 已有 |
| redis_port | int | 6379 | 是 | Redis端口 | 范围[1,65535] | 已有 |
| redis_password | str | "" | 否 | Redis密码 | 有效字符串 | 已有 |
| redis_db | int | 0 | 是 | Redis数据库编号 | 范围[0,15] | 已有 |
| redis_pool_size | int | 50 | 否 | 连接池大小 | 范围[10,1000] | 已有 |
| redis_max_connections | int | 1000 | 否 | 最大连接数 | 范围[10,10000] | 已有 |

**完整配置定义**:
```python
class RedisConfig(BaseSettings):
    """Redis配置"""
    redis_host: str = Field(default="localhost", description="Redis主机地址")
    redis_port: int = Field(default=6379, description="Redis端口", ge=1, le=65535)
    redis_password: str = Field(default="", description="Redis密码")
    redis_db: int = Field(default=0, description="Redis数据库编号", ge=0, le=15)
    redis_pool_size: int = Field(default=50, description="连接池大小", ge=10, le=1000)
    redis_max_connections: int = Field(default=1000, description="最大连接数", ge=10, le=10000)
```

**配置分组2: 临时Key配置 (EphemeralKeyConfig)**

| 配置项 | 类型 | 默认值 | 必填 | 说明 | 验证规则 | 增量/全新 |
|-------|------|--------|------|------|----------|---------|
| key_prefix | str | "eph_" | 是 | Key前缀 | 非空，长度[1,10] | 新增 |
| key_ttl_max | int | 31536000 | 是 | 最大TTL（秒） | 范围[60,31536000] | 新增 |
| key_max_requests_max | int | 1000000 | 是 | 最大调用次数 | 范围[1,1000000] | 新增 |
| enable_idempotent | bool | true | 否 | 是否启用幂等性 | 无 | 新增 |

**完整配置定义**:
```python
class EphemeralKeyConfig(BaseSettings):
    """临时Key配置"""
    key_prefix: str = Field(default="eph_", description="Key前缀", min_length=1, max_length=10)
    key_ttl_max: int = Field(default=31536000, description="最大TTL（秒）", ge=60, le=31536000)
    key_max_requests_max: int = Field(default=1000000, description="最大调用次数", ge=1, le=1000000)
    enable_idempotent: bool = Field(default=True, description="是否启用幂等性")
```

**配置分组3: 缓存配置 (CacheConfig)**

| 配置项 | 类型 | 默认值 | 必填 | 说明 | 验证规则 | 增量/全新 |
|-------|------|--------|------|------|----------|---------|
| cache_enabled | bool | true | 否 | 是否启用缓存 | 无 | 新增 |
| cache_ttl | int | 60 | 否 | 缓存TTL（秒） | 范围[10,300] | 新增 |
| cache_max_size | int | 10000 | 否 | 缓存最大Key数 | 范围[1000,100000] | 新增 |

**完整配置定义**:
```python
class CacheConfig(BaseSettings):
    """缓存配置"""
    cache_enabled: bool = Field(default=True, description="是否启用缓存")
    cache_ttl: int = Field(default=60, description="缓存TTL（秒）", ge=10, le=300)
    cache_max_size: int = Field(default=10000, description="缓存最大Key数", ge=1000, le=100000)
```

**配置分组4: 限流配置 (RateLimitConfig)**

| 配置项 | 类型 | 默认值 | 必填 | 说明 | 验证规则 | 增量/全新 |
|-------|------|--------|------|------|----------|---------|
| rate_limit_enabled | bool | true | 否 | 是否启用限流 | 无 | 新增 |
| rate_limit_algorithm | str | "token_bucket" | 是 | 限流算法 | token_bucket/sliding_window/leaky_bucket | 新增 |
| rate_limit_per_ip | int | 1000 | 是 | IP级别限流QPS | 范围[10,10000] | 新增 |
| rate_limit_per_key | int | 5000 | 是 | Key级别限流QPS | 范围[10,100000] | 新增 |
| rate_limit_window | int | 60 | 是 | 限流时间窗口（秒） | 范围[1,3600] | 新增 |

**完整配置定义**:
```python
class RateLimitConfig(BaseSettings):
    """限流配置"""
    rate_limit_enabled: bool = Field(default=True, description="是否启用限流")
    rate_limit_algorithm: str = Field(default="token_bucket", description="限流算法")
    rate_limit_per_ip: int = Field(default=1000, description="IP级别限流QPS", ge=10, le=10000)
    rate_limit_per_key: int = Field(default=5000, description="Key级别限流QPS", ge=10, le=100000)
    rate_limit_window: int = Field(default=60, description="限流时间窗口（秒）", ge=1, le=3600)
```

**配置分组5: 清理任务配置 (CleanupConfig)**

| 配置项 | 类型 | 默认值 | 必填 | 说明 | 验证规则 | 增量/全新 |
|-------|------|--------|------|------|----------|---------|
| cleanup_enabled | bool | true | 否 | 是否启用清理任务 | 无 | 新增 |
| cleanup_interval | int | 300 | 是 | 清理间隔（秒） | 范围[60,3600] | 新增 |
| cleanup_batch_size | int | 100 | 是 | 每批处理的Key数 | 范围[10,1000] | 新增 |

**完整配置定义**:
```python
class CleanupConfig(BaseSettings):
    """清理任务配置"""
    cleanup_enabled: bool = Field(default=True, description="是否启用清理任务")
    cleanup_interval: int = Field(default=300, description="清理间隔（秒）", ge=60, le=3600)
    cleanup_batch_size: int = Field(default=100, description="每批处理的Key数", ge=10, le=1000)
```

#### 5.1.3. 配置升级流程

**配置版本**: v1.0

**配置升级内容**: 全新模块，首次部署

**升级兼容性**: N/A

**升级步骤**:
1. 在`api-key-service/config/`目录下创建或更新`app_config.yaml`
2. 配置各项默认值已由Pydantic模型提供
3. 根据环境调整各配置项（如Redis连接信息）

---

### 5.2. 全局数据结构定义

> 描述全局数据结构设计，须描述每一个字段的名称和作用。全局数据结构包括：
> 1） 在多个软件单元之间传递（比如通过函数参数）的数据结构；
> 2） 全局变量；
> 3） 通讯用的消息；

**不涉及**：本模块不涉及数据库表结构，使用Redis作为主存储。全局数据结构主要通过Redis Key存储实现，详细定义见第4.3章"关键数据结构概述"和第6章"流程设计"中的具体数据结构定义。

---

## 6. 流程设计

> 描述模块内部各软件单元的组织结构，接口，以及逻辑，算法实现等。这里指的软件单元可以是一个子模块，也可以是C++的一个类。

### 6.1. 临时Key服务 (EphemeralKeyService)

> 核心服务层，负责临时Key的创建、查询、鉴权等核心业务逻辑

#### 6.1.1. 静态结构

**职责定义**：
- 负责临时Key的创建、查询、删除等业务逻辑
- 负责鉴权的核心逻辑（存在性检查、过期检测、用尽检测）
- 负责幂等性管理
- 负责与Redis存储、本地缓存的交互

**组成软件单元**：
- KeyGenerator (Key生成器)
- IdempotentManager (幂等性管理器)
- CacheManager (缓存管理器)

#### 6.1.2. 处理流程

**创建Key流程**（已在4.5.1描述）

**查询Key流程**：
1. 从Redis查询Key元数据
2. 从Redis查询计数器
3. 判断Key状态（active/expired/exhausted）
4. 返回查询结果

**鉴权流程**（已在4.5.2描述）

#### 6.1.3. 关键算法描述

**算法1：参数哈希计算**
- **用途**：用于幂等性判断，相同参数生成相同哈希值
- **常见场景**：用户重复提交相同请求时，返回已存在的Key
- **最差场景**：计算复杂参数的哈希，耗时约1-5ms
- **性能指标**：SHA256哈希算法，支持高并发

```
算法：
1. 将请求参数转换为标准字符串
2. 去除空格和转义字符
3. 计算SHA256哈希值
4. 返回哈希字符串
```

#### 6.1.4. 数据结构定义

**CreateKeyRequest**（创建Key请求）:
```python
class CreateKeyRequest(BaseModel):
    """创建临时Key请求"""
    ttl_seconds: int = Field(..., ge=0, le=31536000, description="TTL（秒）")
    max_requests: int = Field(..., ge=1, le=1000000, description="最大调用次数")
```

**KeyInfo**（Key信息）:
```python
class KeyInfo(BaseModel):
    """临时Key信息"""
    key: str
    key_id: str
    max_requests: int
    remaining: int
    expire_at: int
    status: str  # active/expired/exhausted
    created_at: int
```

#### 6.1.5. 函数列表

| 函数名 | 功能 | 参数 | 返回值 | 前置/后置约束 |
|-------|------|------|-------|--------------|
| create_key | 创建临时Key | request: CreateKeyRequest | KeyInfo | 前置：Redis连接正常；后置：记录审计日志 |
| query_key | 查询Key信息 | key_id: str | KeyInfo | 前置：Redis连接正常 |
| validate_key | 鉴权Key | key_id: str | ValidationResult | 前置：Redis连接正常；后置：递减计数器 |
| decrement_count | 递减计数器 | key_id: str | DecrementResult | 前置：Key有效 |

#### 6.1.6. 设计要点检视

| 可维护/可调试措施 | 分析开发过程可能遇到的调试难题 |
|-----------------|--------------------------------------------|
| 结构化日志 | 记录每个关键操作的输入输出，包括创建、查询、鉴权、计数递减 |
| 调试接口 | 提供/debug/key/{key_id}接口，返回Key的完整状态信息 |
| 健康检查接口 | /health接口返回Redis连接状态、缓存状态 |

| 可测试性 | 分析测试过程可能遇到的测试难题 |
|----------|--------------------------------------------|
| Mock Redis | 支持Mock Redis客户端进行单元测试 |
| 测试工具 | 提供Key生成工具，便于测试不同场景的Key |

| 自动化测试支持 | 分析该子模块如何进行自动化测试 |
|-----------------|--------------------------------------------|
| TestClient | 封装测试客户端，简化测试用例编写 |

| 可扩展性 | 分析将来版本最有可能发生扩展的特性 |
|----------|--------------------------------------------|
| Key格式扩展 | 当前格式"eph_" + UUID，未来可支持自定义前缀 |

| 稳定性保证措施 | 分析软件运行过程中，该子模块容易发生哪些类型异常 |
|-----------------|--------------------------------------------|
| Redis连接池 | 连接池自动重连，连接断开时自动恢复 |
| 异常处理 | 所有Redis操作包裹在try-except中，失败时重试3次 |

| 工作量估算 | 对实现本节设计内容需要的工作量进行估算，按人天算。 |
|------------|------------------------------------------------|
| - | 服务层实现：5人天 |
| - | 单元测试编写：3人天 |
| - | 集成测试：2人天 |
| **总计** | **10人天** |

---

### 6.2. 过期Key清理任务 (CleanupScheduledTask)

> 后台定时任务，负责扫描并删除过期Key，释放存储空间（Plan B）

#### 6.2.1. 静态结构

**职责定义**：
- 定时扫描Redis中的过期Key
- 批量删除过期Key
- 记录清理日志

#### 6.2.2. 处理流程

1. 扫描所有Key（使用SCAN命令）
2. 检查Key的expire_at字段
3. collect expire_at < now的Key
4. 分批删除（每批100个）
5. 记录清理日志

#### 6.2.3. 关键算法描述

**算法1：SCAN扫描算法**
- **用途**：高效扫描大量Key，避免阻塞Redis
- **常见场景**：系统中存在10万+Key时使用
- **最差场景**：Key数量100万，全量扫描需要10-30分钟
- **性能指标**：游标方式扫描，支持断点续扫

```
算法：
1. 初始化cursor=0
2. 循环：
   a. SCAN cursor MATCH ephemeral:key:* COUNT 100
   b. 返回cursor和keys列表
   c. 检查每个Key的expire_at
   d. collect过期Key
   e. cursor为0时退出循环
3. 分批删除collect的过期Key
```

#### 6.2.4. 数据结构定义

**CleanupStats**（清理统计）:
```python
class CleanupStats(BaseModel):
    """清理统计"""
    scanned_count: int  # 扫描的Key数量
    expired_count: int   # 过期的Key数量
    deleted_count: int   # 删除的Key数量
    duration_ms: int     # 耗时（毫秒）
```

#### 6.2.5. 函数列表

| 函数名 | 功能 | 参数 | 返回值 | 前置/后置约束 |
|-------|------|------|-------|--------------|
| scan_expired_keys | 扫描过期Key | cursor: int = 0 | ScanResult | 前置：Redis连接正常 |
| delete_keys_batch | 批量删除Key | key_ids: List[str] | DeleteResult | 前置：Redis连接正常；后置：记录删除日志 |

#### 6.2.6. 设计要点检视

| 可维护/可调试措施 | 分析开发过程可能遇到的调试难题 |
|-----------------|--------------------------------------------|
| 清理日志 | 详细记录每次清理任务的扫描数量、删除数量、耗时 |

| 可测试性 | 分析测试过程可能遇到的测试难题 |
|----------|--------------------------------------------|
| 测试数据准备 | 提供脚本快速生成测试用的过期Key |

| 自动化测试支持 | 分析该子模块如何进行自动化测试 |
|-----------------|--------------------------------------------|
| 定时任务测试 | 支持手动触发清理任务进行测试 |

| 稳定性保证措施 | 分析软件运行过程中，该子模块容易发生哪些类型异常 |
|-----------------|--------------------------------------------|
| 批量操作分批 | 防止单次删除大量Key导致Redis阻塞 |

| 工作量估算 | 对实现本节设计内容需要的工作量进行估算，按人天算。 |
|------------|------------------------------------------------|
| - | 清理任务实现：2人天 |
| - | 测试用例编写：1人天 |
| **总计** | **3人天** |

---

### 6.3. 限流中间件 (RateLimitMiddleware)

> 基于IP和Key维度进行限流，防止恶意刷接口

#### 6.3.1. 静态结构

**职责定义**：
- 基于IP维度限流
- 基于Key维度限流
- 超限返回429错误
- 支持令牌桶、滑动窗口、漏桶等算法

#### 6.3.2. 处理流程

1. 拦截请求，提取IP和Key
2. 查询IP和Key的请求计数
3. 判断是否超过限流阈值
4. 超限时返回429错误，包含X-RateLimit-*头信息
5. 未超限时继续处理请求

#### 6.3.3. 关键算法描述

**算法1：令牌桶算法**
- **用途**：实现固定速率的限流，允许短期突发
- **常见场景**：限制平均QPS，但允许短时间内峰值
- **最差场景**：高并发场景下token计算和更新
- **性能指标**：Redis原子INCRBY，支持高并发

```
算法：
1. 初始化：capacity个token，每秒生成rate个token
2. 每次请求：
   a. 检查当前token数 >= 1
   b. 是：token -= 1，允许请求
   c. 否：拒绝请求，返回429
3. 定期补充token（每秒rate个）
```

#### 6.3.4. 数据结构定义

**RateLimitConfig**（限流配置）:
```python
class RateLimitConfig(BaseModel):
    """限流配置"""
    algorithm: str  # token_bucket/sliding_window/leaky_bucket
    per_ip_limit: int
    per_key_limit: int
    window_seconds: int
```

#### 6.3.5. 函数列表

| 函数名 | 功能 | 参数 | 返回值 | 前置/后置约束 |
|-------|------|------|-------|--------------|
| check_rate_limit | 检查限流 | ip: str, key_id: str | AllowResult | 前置：Redis连接正常；后置：更新计数器 |
| update_counter | 更新计数器 | identifier: str | UpdateResult | 前置：Redis连接正常 |

#### 6.3.6. 设计要点检视

| 稳定性保证措施 | 分析软件运行过程中，该子模块容易发生哪些类型异常 |
|-----------------|--------------------------------------------|
| 原子计数 | 使用Redis INCRBY保证并发准确性 |

| 工作量估算 | 对实现本节设计内容需要的工作量进行估算，按人天算。 |
|------------|------------------------------------------------|
| - | 限流中间件实现：3人天 |
| - | 测试用例编写：2人天 |
| **总计** | **5人天** |

---

## 7. 总结

### 7.1. 关联分析

> 对老模板/老版本/相关联产品的影响，请做分析。可以和对应的模块责任人架构师做交流

**对老版本的影响**：
- 本次为全新模块设计，无老版本影响
- 本模块为增量功能，可与现有永久Key方案并存

**对相关产品的影响**：
- 所有需要支持临时Key访问的业务服务需要集成鉴权中间件
- 需要运维团队支持Redis集群部署

**与关联模块的交互**：
- Redis集群：所有功能依赖Redis存储
- 监控系统：需要配置Prometheus采集指标

### 7.2. 遗留问题解决

> 说明在总体设计过程中尚未解决的各个问题的解决方案。
> 说明在上一个版本未解决的应该在本模块中解决的各个遗留问题的解决方案。

**无遗留问题**：本模块为全新设计，无历史遗留问题。

---

## 8. 业务逻辑相关的测试用例

> 此部分内容在详细设计模板中也有。如果一个模块概设、详设都做，此章节在其中一个文档中完成即可。设计完成后，鉴于测试人员可能对模块设计的内部逻辑、流程、数据流向不清楚，用例质量会得不到保证。
>
> 为了提高测试用例的质量，尽早尽全地覆盖到关键实现，要求开发人员撰写内部逻辑、流程、数据流向相关的测试用例。如果对测试用例的设计不太清楚，至少要描述出测试步骤和验证点。此部分可以放到编码结束后补充填写。
>
> 如果给测试人员讲的很清楚，测试版本经理认为不用写，可以不写。

**不涉及**：测试用例由测试团队负责编写。

---

## 9. 变更控制

### 9.1. 变更列表

> 在编码过程中，可能会有一些设计不合理的地方，需要对原设计做一些调整，需要在这里说明变更的章节、内容、原因，并对变更进行评审确认（至少需要经过版本经理/开发经理的确认）。此章节在编码完对设计文档更新后进行评审确认。
>
> 需求变更引起的设计变更，也在下面加以说明，并对设计变更的结果进行部门内部评审。

| 变更章节 | 变更内容 | 变更原因 | 变更对对老功能、原有设计的影响 |
|---------|---------|---------|---------------------------|
|  |  |  |  |

---

## 10.修订记录

| 修订版本号 | 作者 | 日期 | 简要说明 |
|-----------|------|------|---------|
| V1.0 | AI设计助手 | 2026-02-25 | 初始版本，完成完整模块概要设计说明书 |

---

