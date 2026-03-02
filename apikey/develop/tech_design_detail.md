# 临时Key管理系统 - 详细设计文档

> **文档版本**: v1.0
> **生成时间**: 2026-02-25
> **基于文档**: `doc/design/tech_design.md`

---

## 1. 概述

### 1.1. 为什么要做这个功能

**背景说明**：

本功能旨在解决传统永久API Key存在的严重安全隐患问题。当前系统使用永久API Key，一旦Key泄露将导致长期未授权访问风险，且Key撤销依赖人工操作，响应延迟高。

**核心问题**：
1. **安全风险**：永久Key泄露后可长期使用，无法及时收回
2. **响应滞后**：Key撤销需要人工介入，影响业务连续性
3. **权限僵化**：无法根据不同业务场景设置灵活的访问范围

**解决方案**：

本模块提供临时Key管理能力，通过引入TTL（生存时间）和调用次数限制机制，实现：
- Key自动失效：过期时间到达后自动失去访问权限
- 调用次数控制：次数用尽后自动拒绝访问
- 灵活权限配置：根据不同场景设置不同的有效期和调用次数

**业务价值**：
- **降低安全风险**：临时Key自带过期机制，即使泄露损失也有限
- **支持外部协作**：合作伙伴可申请有限期的临时访问权限
- **提升管理效率**：无人工干预，Key自动失效

---

### 1.2 更新内容

| 变更项 | 变更内容 | 变更原因 | 变更对对老功能、原有设计的影响 |
|-------|---------|---------|---------------------------|
| N/A | 初始版本 | 基于需求文档创建详细设计 | N/A |

---

## 2. 目标与非目标

### 2.1. 目标

| 目标编号 | 目标描述 | 成功标准 | 优先级 |
|---------|---------|---------|--------|
| OBJ-1 | 创建临时Key | 支持创建具有TTL和调用次数限制的临时Key | 创建成功率≥99.9% | P0 |
| OBJ-2 | 查询Key信息 | 支持查询Key状态、剩余次数、过期时间 | 查询响应时间<100ms (P95) | P1 |
| OBJ-3 | Key鉴权 | 中间件拦截请求，通过三重校验 | 鉴权响应时间<50ms (P99) | P0 |
| OBJ-4 | 计数递减 | 原子性递减剩余调用次数 | 并发场景准确率100% | P0 |
| OBJ-5 | 过期检测 | 自动检测过期Key并拒绝访问 | 过期拒绝准确率100% | P0 |
| OBJ-6 | 调用次数限制 | 剩余次数为0时拒绝访问 | 用尽拒绝准确率100% | P0 |
| OBJ-7 | 性能优化 | 支持高并发场景，满足性能目标 | P99响应时间<100ms | P0 |
| OBJ-8 | 缓存优化 | 热点Key缓存命中率≥80% | 缓存命中率≥80% | P1 |

### 2.2. 非目标

| 非目标编号 | 非目标描述 | 不做的原因 |
|-----------|-----------|---------|
| NON-OBJ-1 | 数据持久化 | 本模块使用Redis存储，无需数据库持久化 | 简化架构，降低复杂度 |
| NON-OBJ-2 | 分布式事务 | Key鉴权为原子操作，无需分布式事务协调 | 单Redis即可满足原子性 |
| NON-OBJ-3 | 消息队列 | 本模块不涉及异步消息处理 | 同步处理即可满足需求 |

---

## 3. 技术决策

> 本章记录所有关键技术决策，包括方案选型和最终选择的原因

### 3.1. 存储方案选型

#### 决策内容

选择Redis作为Key信息的唯一存储方案，而非PostgreSQL或数据库表存储。

#### 备选方案

| 方案 | 优点 | 缺点 |
|------|------|------|
| 方案A: Redis内存存储 | 高性能（<1ms查询）、原生TTL自动过期、DECR原子操作 | 内存成本、重启可能丢失少量数据 |
| 方案B: PostgreSQL关系型数据库 | 数据持久可靠、支持复杂查询 | I/O性能差（10-50ms）、需要额外锁机制 |
| 方案C: Redis + PostgreSQL混合存储 | 高性能+可靠、容错能力强 | 复杂度高、成本翻倍 |

#### 决策结果

**最终选择**：方案A - Redis内存存储

**选择理由**：
1. **性能满足要求**：P99响应时间<100ms的要求，Redis查询延迟<1ms
2. **原子性保证**：Redis DECR命令确保计数器并发准确性
3. **TTL自动过期**：原生TTL机制，无需后台清理任务
4. **实现简单**：无需复杂的事务管理和锁机制

**缓解措施**：
- 配置Redis AOF持久化，降低数据丢失风险
- 配置Redis最大内存和LRU淘汰策略
- 监控Redis内存使用，设置阈值告警

---

### 3.2. 计数器实现方案选型

#### 决策内容

选择Redis的DECR原子命令实现计数器递减，而非分布式锁方案。

#### 备选方案

| 方案 | 优点 | 缺点 |
|------|------|------|
| 方案A: Redis DECR原子命令 | 真正原子操作、性能高、实现简单 | 无重试机制 |
| 方案B: Redis分布式锁 | 支持复杂逻辑、可观测性强 | 锁竞争导致延迟、实现复杂 |

#### 决策结果

**最终选择**：方案A - Redis DECR原子命令

**选择理由**：
1. **原子性强**：Redis单线程执行，DECR命令真原子
2. **性能最优**：单次操作延迟<1ms
3. **实现简单**：无锁管理、无重试逻辑
4. **满足需求**：计数器场景不需要复杂条件判断

**缓解措施**：
- DECR操作失败立即返回错误，由上层决定是否重试
- 记录详细的调试日志便于问题定位

---

### 3.3. 架构模式选型

#### 决策内容

选择中间件模式实现鉴权逻辑，与业务逻辑解耦。

#### 备选方案

| 方案 | 优点 | 缺点 |
|------|------|------|
| 方案A: 中间件模式 | 业务代码无需修改、透明鉴权、易于复用 | 需要业务服务集成中间件 |
| 方案B: 业务逻辑中直接调用 | 集成简单、无需中间件 | 耦合性高、难以复用 |

#### 决策结果

**最终选择**：方案A - 中间件模式

**选择理由**：
1. 解耦性好：鉴权逻辑与业务逻辑完全分离
2. 易于集成：业务服务只需引入中间件依赖
3. 可复用性强：鉴权中间件可用于其他业务服务
4. 维护成本低：鉴权逻辑集中管理

**缓解措施**：
- 提供清晰的中间件集成文档
- 提供中间件配置项，支持按需启用/禁用

---

## 4. 模块设计

### 4.1. 目录结构

```
api-key-service/
├── config/              # 配置文件
│   └── app_config.yaml
├── src/
│   ├── models/          # 数据模型定义
│   │   ├── key_model.py
│   │   └── request_model.py
│   ├── services/         # 核心业务逻辑
│   │   ├── key_service.py
│   │   ├── auth_service.py
│   │   ├── cache_manager.py
│   │   ├── idempotent_manager.py
│   │   └── cleanup_service.py
│   ├── middleware/       # 中间件
│   │   └── auth_middleware.py
│   ├── utils/            # 工具函数
│   │   ├── key_generator.py
│   │   ├── redis_client.py
│   │   └── logger.py
│   └── routers/          # 路由定义
│       └── key_routes.py
└── tests/             # 测试代码
    ├── test_key_service.py
    ├── test_auth_middleware.py
    └── test_cleanup_service.py
```

### 4.2. 数据模型定义

#### 4.2.1. KeyInfo - Key信息模型

```python
class KeyInfo(BaseModel):
    """临时Key信息"""
    key: str              # 完整Key (eph_ + UUID)
    key_id: str           # Key ID (eph_ + UUID)
    max_requests: int      # 最大调用次数
    remaining: int        # 剩余调用次数
    expire_at: int        # 过期时间戳（秒）
    status: str           # 状态: active/expired/exhausted
    created_at: int       # 创建时间戳（秒）
```

#### 4.2.2. CreateKeyRequest - 创建Key请求模型

```python
class CreateKeyRequest(BaseModel):
    """创建临时Key请求"""
    ttl_seconds: int = Field(..., ge=0, le=31536000, description="TTL（秒）")
    max_requests: int = Field(..., ge=1, le=1000000, description="最大调用次数")
```

#### 4.2.3. ApiResponse - 统一响应模型

```python
class ApiResponse(BaseModel, Generic[T]):
    """统一API响应"""
    code: int
    message: str
    data: Optional[T] = None
```

---

## 5. 接口定义

### 5.1. 创建临时Key接口

#### 5.1.1. 接口规范

| 项目 | 值 |
|------|-----|
| 接口路径 | `/api/v1/ephemeral-keys` |
| HTTP方法 | POST |
| Content-Type | application/json |
| 认证方式 | Bearer Token（系统管理员） |
| 幂等性 | 支持（相同参数返回已存在的Key） |

#### 5.1.2. 请求参数

| 参数名 | 类型 | 必填 | 说明 | 示例 |
|-------|------|------|------|------|
| ttl_seconds | Integer | 是 | 有效生存时间（秒）[0, 31536000] | 600 |
| max_requests | Integer | 是 | 最大调用次数[1, 1000000] | 100 |

#### 5.1.3. 请求示例

```json
{
  "ttl_seconds": 600,
  "max_requests": 100
}
```

#### 5.1.4. 响应数据结构

```python
class CreateKeyResponse(BaseModel):
    """创建Key响应"""
    key: str
    expire_at: int
    remaining: int
```

#### 5.1.5. 响应示例

**成功响应**:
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
```json
{
  "code": 400,
  "message": "INVALID_TTL",
  "data": null
}
```

---

### 5.2. 查询临时Key信息接口

#### 5.2.1. 接口规范

| 项目 | 值 |
|------|-----|
| 接口路径 | `/api/v1/ephemeral-keys/{key_id}` |
| HTTP方法 | GET |
| 认证方式 | Bearer Token（系统管理员） |

#### 5.2.2. 路径参数

| 参数名 | 类型 | 必填 | 说明 | 示例 |
|-------|------|------|------|------|
| key_id | String | 是 | Key ID (eph_ + UUID) | eph_a1b2c3d4... |

#### 5.2.3. 响应数据结构

```python
class QueryKeyResponse(BaseModel):
    """查询Key响应"""
    key_id: str
    expire_at: int
    max_requests: int
    remaining: int
    status: str  # active/expired/exhausted
```

#### 5.2.4. 响应示例

**成功响应**:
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

---

## 6. 核心流程

### 6.1. 创建临时Key流程

#### 6.1.1. 流程图

```mermaid
sequenceDiagram
    participant Admin as 管理员
    participant API as KeyService
    participant Redis as Redis
    participant Cache as 缓存
    participant Idempotent as 幂等性

    Admin->>API: POST /ephemeral-keys<br/>{ttl_seconds: 600}
    API->>Idempotent: 计算参数哈希
    Idempotent->>Redis: GET ephemeral:idempotent:{hash}

    alt 幂等性命中
        Redis-->>Idempotent: 返回已存在的key_id
        Idempotent-->>API: 返回已存在的Key
        API-->>Admin: 200 OK (已存在Key)
    else 幂等性未命中
        API->>API: 生成UUID
        API->>API: 计算expire_at
        API->>Redis: [Pipeline:<br/>HSET ephemeral:key:{key_id}<br/>SET ephemeral:count:{key_id}<br/>SETEX ephemeral:key:{key_id}]
        Redis-->>API: 写入成功
        API->>Cache: 缓存Key信息
        API->>Idempotent: SADD ephemeral:idempotent:{hash} {key_id}
        API-->>Admin: 200 OK (新Key)
    end
```

#### 6.1.2. 流程步骤说明

| 步骤 | 执行者 | 操作 | 成功条件 | 失败处理 |
|------|--------|------|--------|
| 1 | 管理员 | 发起创建请求 | 请求格式正确 | 返回400错误 |
| 2 | KeyService | 参数校验 | ttl_seconds和max_requests在范围内 | 返回400错误 |
| 3 | Idempotent | 查询幂等性索引 | 获取key_id | 返回已存在Key |
| 4 | KeyGenerator | 生成UUID | 返回UUID | 返回500错误 |
| 5 | KeyService | 计算expire_at | 计算正确 | 返回500错误 |
| 6 | Redis | Pipeline写入 | 所有命令执行成功 | 返回503错误，重试 |
| 7 | Cache | 缓存Key信息 | 缓存写入成功 | 不影响主流程 |
| 8 | Idempotent | 记录幂等性索引 | Redis写入成功 | 不影响主流程 |

### 6.1.3. 边界条件处理

| 边界条件 | 处理方式 |
|---------|---------|
| ttl_seconds=0 | 立即创建Key，expire_at=当前时间 | 正常处理 |
| max_requests=1 | 创建仅允许调用1次的Key | 正常处理 |
| 并发创建相同参数 | 返回已存在的Key，不重复创建 | 返回已存在Key |

### 6.1.4. 错误处理

| 错误码 | 错误信息 | 处理方式 |
|-------|---------|---------|
| 400 | INVALID_TTL | ttl_seconds格式错误或超出范围 | 记录日志，返回400 |
| 400 | INVALID_MAX_REQUESTS | max_requests格式错误或超出范围 | 记录日志，返回400 |
| 503 | SERVICE_UNAVAILABLE | Redis写入失败 | 记录错误日志，返回503 |

---

### 6.2. Key鉴权流程

#### 6.2.1. 流程图

```mermaid
sequenceDiagram
    participant Client as 客户端
    participant Mw as 鉴权中间件
    participant Cache as 本地缓存
    participant Redis as Redis存储

    Client->>Mw: HTTP请求<br/>Header: X-Ephemeral-Key: eph_XYZ
    Mw->>Cache: 查询本地缓存

    alt 缓存命中
        Cache-->>Mw: 返回Key信息
        Note over Mw: 三重校验在缓存中完成
        Mw->>Mw: [存在性/过期/用尽检查]
        alt 校验通过
            Mw->>Mw: [DECR计数器]
            Mw->>Redis: DECR ephemeral:count:{key_id}
            Redis-->>Mw: 返回新remaining
            Mw->>Client: 鉴权通过，转发请求
        else Key已用尽
            Mw-->>Client: 403 EPHEMERAL_KEY_INVALID
    else Key已过期
        Mw-->>Client: 403 EPHEMERAL_KEY_INVALID
    else 缓存未命中
        Mw->>Redis: HGET ephemeral:key:{key_id}
        alt Key不存在
            Redis-->>Mw: 返回null
            Mw-->>Client: 403 EPHEMERAL_KEY_INVALID
        else Key存在
            Redis-->>Mw: 返回Key信息
            Mw->>Cache: 缓存Key信息
            Note over Mw: 三重校验
            Mw->>Mw: [存在性检查]
            Mw->>Mw: [过期检查: expire_at >= now]
            alt Key未过期
                Mw->>Mw: [用尽检查: remaining > 0]
                alt Key有可用次数
                    Note over Mw: 原子递减
                    Mw->>Redis: DECR ephemeral:count:{key_id}
                    Redis-->>Mw: 返回新remaining
                    Mw->>Cache: 更新缓存（新remaining）
                    Mw->>Client: 鉴权通过
                else Key已用尽
                    Mw-->>Client: 403 EPHEMERAL_KEY_INVALID
            else Key已过期
                Mw-->>Client: 403 EPHEMERAL_KEY_INVALID
    end
```

#### 6.2.2. 流程步骤说明

| 步骤 | 执行者 | 操作 | 成功条件 | 失败处理 |
|------|--------|------|--------|---------|
| 1 | 客户端 | 发起业务请求 | HTTP头携带临时Key | 返回401错误 |
| 2 | 鉴权中间件 | 提取Key | Key格式正确 | 返回403错误 |
| 3 | 本地缓存 | 查询缓存 | 缓存命中，返回缓存数据 | 继续流程4 |
| 4 | 本地缓存 | 缓存未命中 | 继续流程5 | 不影响主流程 |
| 5 | Redis | 查询Key元数据 | Key存在，返回数据 | 继续流程6 | 返回503错误 |
| 6 | 鉴权中间件 | 比较expire_at | expire_at >= now | 未过期，继续流程7 | 过期，返回403 |
| 7 | Redis | 查询计数器 | remaining > 0 | 有次数，继续流程8 | 用尽，返回403 |
| 8 | Redis | DECR递减 | 操作成功，返回新remaining | 更新缓存 | 返回500错误 |

#### 6.2.3. 三重校验逻辑

```python
# 第一重校验：存在性检查
if key_info is None:
    return 403, "EPHEMERAL_KEY_INVALID"

# 第二重校验：过期检查
current_time = int(time.time())
if key_info.expire_at < current_time:
    return 403, "EPHEMERAL_KEY_INVALID"

# 第三重校验：调用次数检查
if key_info.remaining <= 0:
    return 403, "EPHEMERAL_KEY_INVALID"

# 三重校验通过，递减计数器
new_remaining = redis.decr(f"ephemeral:count:{key_id}")
return 200, "OK"
```

### 6.2.4. 并发控制

**并发场景处理**：
- 使用Redis DECR命令的原子性确保并发场景下计数准确
- 所有读写操作都通过事务或Pipeline保证一致性
- 本地缓存使用LRU淘汰策略，设置60秒TTL
- 缓存更新采用set-if-absent确保一致性

---

### 6.3. 缓存管理流程

#### 6.3.1. 缓存策略

| 策略项 | 策略 |
|-------|------|
| 缓存类型 | 内存LRU缓存 |
| 淘汰策略 | LRU (最近最少使用) |
| 容量上限 | 10000个Key |
| TTL | 60秒 |
| 更新策略 | Key状态变更时立即更新缓存 |

#### 6.3.2. 缓存数据结构

```python
class CacheEntry:
    """缓存条目"""
    key_id: str
    key_info: KeyInfo
    expire_time: int  # 缓存过期时间戳
```

#### 6.3.3. 缓存写入流程

1. 读取缓存
2. 未命中或已过期 → 从Redis查询
3. 写入缓存
4. 更新缓存TTL为60秒

---

## 7. 数据结构设计

### 7.1. Redis数据结构

#### 7.1.1. Key元数据

```python
# Redis Key: ephemeral:key:{key_id}
# Redis Type: Hash
# TTL: 自动根据expire_at字段设置

字段:
- key: 完整Key字符串 (eph_ + UUID)
- key_id: Key ID (eph_ + UUID)
- max_requests: 最大调用次数
- status: 状态 (active/expired/exhausted)
- created_at: 创建时间戳（秒）
- expire_at: 过期时间戳（秒）
```

#### 7.1.2. 计数器

```python
# Redis Key: ephemeral:count:{key_id}
# Redis Type: String
# TTL: 不设置（不自动过期）

字段:
- remaining: 剩余调用次数（整数）
```

#### 7.1.3. 幂等性索引

```python
# Redis Key: ephemeral:idempotent:{params_hash}
# Redis Type: Set
# TTL: 根据Key的expire_at设置

字段:
- key_ids: Set<key_id>  # 已创建的Key ID集合
```

#### 7.1.4. 本地缓存条目

```python
# 内存缓存: key_id -> CacheEntry
data: Dict[str, CacheEntry]

class CacheEntry:
    key_id: str
    key_info: KeyInfo
    updated_at: int  # 最后更新时间戳
```

### 7.2. 数据操作接口

#### 7.2.1. 创建Key数据操作

```python
async def create_ephemeral_key(
    ttl_seconds: int,
    max_requests: int
) -> KeyInfo:
    """
    创建临时Key
    """
    # 1. 生成UUID
    key_id = f"eph_{uuid4()}"

    # 2. 计算expire_at
    expire_at = int(time.time()) + ttl_seconds

    # 3. 构建KeyInfo
    key_info = KeyInfo(
        key=key_id,
        key_id=key_id,
        max_requests=max_requests,
        remaining=max_requests,
        expire_at=expire_at,
        status="active",
        created_at=int(time.time())
    )

    # 4. 写入Redis (Pipeline)
    pipeline = redis.pipeline()
    pipeline.hset(f"ephemeral:key:{key_id}", mapping={
        "key": key_info.key,
        "key_id": key_info.key_id,
        "max_requests": key_info.max_requests,
        "remaining": key_info.remaining,
        "status": key_info.status,
        "created_at": key_info.created_at,
        "expire_at": key_info.expire_at
    })
    pipeline.set(f"ephemeral:count:{key_id}", key_info.remaining)
    pipeline.execute(f"SETEX ephemeral:key:{key_id}", expire_at)
    pipeline.execute()

    return key_info
```

#### 7.2.2. 鉴权数据操作

```python
async def validate_key(key_id: str) -> KeyInfo:
    """
    鉴权Key
    """
    # 1. 三重校验
    key_info = await get_key_info(key_id)

    # 检查存在性
    if key_info is None:
        raise KeyNotFoundError(key_id)

    # 检查过期
    if key_info.expire_at < int(time.time()):
        raise KeyExpiredError(key_id)

    # 检查使用次数
    if key_info.remaining <= 0:
        raise KeyExhaustedError(key_id)

    return key_info

async def decrement_remaining(key_id: str) -> int:
    """
    递减剩余次数
    """
    # 原子操作递减
    return await redis.decr(f"ephemeral:count:{key_id}")
```

### 7.3. 数据一致性保证

### 7.3.1. Redis事务

```python
# 使用Redis事务/Pipeline保证原子操作
async def create_key_with_idempotency(ttl_seconds, params_hash):
    """使用Pipeline原子创建Key和幂等性索引"""
    pipeline = redis.pipeline()

    # 1. 检查幂等性
    pipeline.get(f"ephemeral:idempotent:{params_hash}")

    # 2. 执行逻辑...

    await pipeline.execute()
```

### 7.3.2. 缓存一致性

```python
# 缓存更新采用set-if-absent模式
def update_cache(key_id: str, key_info: KeyInfo):
    """更新缓存，确保一致性"""
    # 更新前先删除旧缓存，避免脏数据
    cache[key_id] = key_info
    # 或者使用set操作并设置过期时间
```

---

## 8. 错误处理

### 8.1. 错误码定义

| 错误码 | HTTP状态码 | 错误信息 | 说明 |
|-------|-----------|---------|------|
| E001 | 400 | INVALID_TTL | ttl_seconds格式错误或超出范围[0,31536000] |
| E002 | 400 | INVALID_MAX_REQUESTS | max_requests格式错误或超出范围[1,1000000] |
| E003 | 401 | UNAUTHORIZED | 未认证或权限不足 |
| E004 | 403 | PERMISSION_DENIED | 无创建临时Key或无查询权限 |
| E005 | 404 | KEY_NOT_FOUND | Key不存在 |
| E006 | 403 | EPHEMERAL_KEY_INVALID | Key无效(不存在/过期/用尽) |
| E007 | 503 | SERVICE_UNAVAILABLE | Redis服务不可用 |
| E008 | 500 | INTERNAL_ERROR | 内部服务器错误 |

### 8.2. 异常处理策略

| 异常类型 | 处理策略 | 日志级别 |
|---------|---------|---------|
| Redis连接失败 | 重试3次，每次间隔1秒 | ERROR |
| Redis超时 | 记录超时错误，返回503 | ERROR |
| 参数校验失败 | 记录错误信息，返回400 | WARN |
| UUID生成失败 | 记录错误，返回500 | ERROR |
| DECR失败 | 记录错误，返回500 | ERROR |
| 缓存失败 | 记录警告，继续主流程 | WARN |

---

## 9. 配置项

### 9.1. 应用配置

| 配置项 | 类型 | 默认值 | 说明 |
|-------|------|--------|------|
| REDIS_HOST | String | localhost | Redis主机地址 |
| REDIS_PORT | Integer | 6379 | Redis端口 |
| REDIS_DB | Integer | 0 | Redis数据库编号 |
| REDIS_PASSWORD | String | "" | Redis密码 |
| REDIS_POOL_SIZE | Integer | 50 | 连接池大小 |
| KEY_PREFIX | String | "eph_" | Key前缀 |
| KEY_TTL_MAX | Integer | 31536000 | 最大TTL（秒） |
| KEY_MAX_REQUESTS_MAX | Integer | 1000000 | 最大调用次数 |
| CACHE_ENABLED | Boolean | True | 是否启用缓存 |
| CACHE_TTL | Integer | 60 | 缓存TTL（秒） |
| CACHE_MAX_SIZE | Integer | 10000 | 缓存最大Key数 |
| RATE_LIMIT_ENABLED | Boolean | True | 是否启用限流 |
| RATE_LIMIT_ALGORITHM | String | "token_bucket" | 限流算法 |
| RATE_LIMIT_PER_IP | Integer | 1000 | IP级别限流QPS |
| RATE_LIMIT_PER_KEY | Integer | 5000 | Key级别限流QPS |
| RATE_LIMIT_WINDOW | Integer | 60 | 限流时间窗口（秒） |
| CLEANUP_ENABLED | Boolean | True | 是否启用清理任务 |
| CLEANUP_INTERVAL | Integer | 300 | 清理间隔（秒） |
| CLEANUP_BATCH_SIZE | Integer | 100 | 每批处理的Key数 |

---

## 10. 测试建议

### 10.1. 单元测试建议

#### 10.1.1. 测试覆盖范围

| 测试模块 | 测试目标 | 测试方法 | 优先级 |
|---------|---------|---------|--------|
| KeyService | Key创建、查询 | 单元测试 | P0 |
| AuthMiddleware | 三重校验逻辑 | 单元测试 | P0 |
| CacheManager | 缓存读写、淘汰 | 单元测试 | P1 |
| RedisClient | Redis连接、异常处理 | 单元测试 | P0 |
| CleanupService | 过期Key清理 | 单元测试 | P2 |

#### 10.1.2. 边界测试用例

| 测试项 | 测试场景 | 预期结果 |
|-------|---------|---------|
| TTL边界 | ttl_seconds=0, ttl_seconds=31536000 | 正常创建 |
| 数量边界 | max_requests=1, max_requests=1000000 | 正常创建 |
| 无效参数 | ttl_seconds=-1, max_requests=0 | 返回400错误 |
| 幂等性 | 相同参数重复创建 | 返回已存在的Key |
| 鉴权-Key不存在 | 使用不存在的Key | 返回403 |
| 鉴权-Key过期 | 使用已过期的Key | 返回403 |
| 鉴权-Key用尽 | 使用已用尽的Key | 返回403 |
| 并发创建 | 并发相同参数创建 | 幂等性或其中之一失败 |

### 10.2. 性能测试建议

| 测试项 | 目标值 | 测试方法 |
|-------|--------|---------|
| 创建Key响应时间 | <100ms (P99) | 压测测试 |
| 查询Key响应时间 | <100ms (P95) | 压测测试 |
| 鉴权响应时间 | <50ms (P99) | 压测测试 |
| 并发创建 | 100 QPS | 压测创建 |
| 并发鉴权 | 1000 QPS | 压测鉴权 |
| 缓存命中率 | ≥80% | 监控统计 |

---

## 11. 变更记录

| 版本号 | 修订日期 | 修订内容 |
|-------|---------|---------|
| v1.0 | 2026-02-25 | 初始版本，基于需求文档生成详细设计 |

---
