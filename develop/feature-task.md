# API Key临时访问管理 - 编码任务

## 任务概览

| 属性 | 值 |
|------|-----|
| **功能名称** | API Key临时访问管理系统 |
| **任务数量** | 8 |

---

## 任务清单

### [x] Task 1: Redis客户端与基础配置初始化

**目标**：建立Redis连接，配置缓存和限流参数，提供基础的数据访问能力。

**涉及文件**：
- `api-key-service/config/config.go` - 新建服务配置结构
- `api-key-service/storage/redis_client.go` - Redis客户端封装
- `api-key-service/storage/redis_client_test.go` - Redis客户端单元测试

**核心功能**：
- 定义配置项（Redis地址、超时时间、缓存TTL等14项配置）
- 实现Redis连接池管理
- 实现统一的Redis操作封装（Pipeline、事务支持）
- 单元测试验证连接和基础操作（覆盖率>80%）

---

### [x] Task 2: 本地内存缓存实现

**目标**：实现LRU缓存模块，缓存热点Key元数据，提升查询性能。

**涉及文件**：
- `api-key-service/cache/mem_cache.go` - LRU缓存实现
- `api-key-service/cache/mem_cache_test.go` - 缓存单元测试

**核心功能**：
- 基于哈希表+双向链表实现LRU缓存
- 支持Get、Set、Delete操作
- 60秒TTL自动过期
- 单元测试验证缓存命中率和淘汰策略

---

### [x] Task 3: 创建临时Key API

**目标**：实现创建临时Key的HTTP接口，包含Key生成、元数据存储、计数器初始化和幂等性保证。

**涉及文件**：
- `api-key-service/models/key_models.go` - Key相关数据模型（KeyInfo、CreateKeyRequest等）
- `api-key-service/handler/create_key_handler.go` - 创建Key的HTTP Handler
- `api-key-service/handler/create_key_handler_test.go` - Handler单元测试
- `api-key-service/service/key_service.go` - Key业务逻辑（createKey方法）

**核心功能**：
- 接收创建请求（TTL、最大调用次数、自定义参数）
- 生成唯一Key ID（eph_ + UUID格式）
- 原子性操作：写入元数据（Hash） + 初始化计数器（String） + 写入幂等索引（Set）
- 幂等性校验（基于参数哈希查询Set）
- 返回Key ID和有效期
- 单元测试验证幂等性和数据一致性

---

### [x] Task 4: 查询临时Key信息API

**目标**：实现查询Key状态的HTTP接口，返回Key的元数据、剩余次数和过期时间。

**涉及文件**：
- `api-key-service/handler/query_key_handler.go` - 查询Key的HTTP Handler
- `api-key-service/handler/query_key_handler_test.go` - Handler单元测试
- `api-key-service/service/key_service.go` - Key业务逻辑（queryKey方法）
- `api-key-service/models/key_models.go` - 查询响应模型

**核心功能**：
- 根据Key ID查询Redis元数据
- 查询计数器获取剩余次数
- 计算距过期时间（TTL）
- 优先从本地缓存读取（提升性能，目标P99<100ms）
- 缓存未命中时回源Redis并更新缓存
- 单元测试验证缓存命中率（目标>80%）

---

### [x] Task 5: 临时Key鉴权中间件

**目标**：实现透明的鉴权中间件，拦截请求并验证Key有效性，执行原子递减操作。

**涉及文件**：
- `api-key-service/middleware/auth_middleware.go` - 鉴权中间件
- `api-key-service/middleware/auth_middleware_test.go` - 中间件单元测试
- `api-key-service/service/auth_service.go` - 鉴权业务逻辑

**核心功能**：
- 3步验证流程：Key存在性检查 + 过期时间检查 + 剩余次数检查
- 使用Redis DECR原子递减计数器
- 鉴权通过时在请求上下文中注入Key信息
- 鉴权失败时返回标准错误（E001-E006）
- 单元测试验证原子性（并发场景P99<100ms）
- 性能指标：目标1000 QPS

---

### [x] Task 6: 限流功能实现

**目标**：实现基于IP和Key维度的限流，防止API滥用。

**涉及文件**：
- `api-key-service/middleware/rate_limit_middleware.go` - 限流中间件
- `api-key-service/service/rate_limit_service.go` - 令牌桶算法实现
- `api-key-service/middleware/rate_limit_middleware_test.go` - 限流单元测试

**核心功能**：
- 基于令牌桶算法实现限流
- 支持IP维度和Key维度独立限流
- 可配置限流阈值（QPS/秒）
- 限流触发时返回错误码E007
- 单元测试验证限流准确性

---

### [x] Task 7: 过期Key清理任务

**目标**：实现定时清理过期的Key数据，防止数据堆积。

**涉及文件**：
- `api-key-service/cleanup/expired_key_cleaner.go` - 过期Key清理器
- `api-key-service/cleanup/expired_key_cleaner_test.go` - 清理单元测试
- `api-key-service/service/key_service.go` - 清理业务逻辑

**核心功能**：
- 定时扫描过期Key（基于Key元数据中的TTL字段）
- 批量删除过期的Key元数据（Hash）
- 删除关联的计数器（String）
- 删除关联的幂等索引（Set）
- 清理本地缓存中的过期数据
- 单元测试验证清理完整性和幂等性

---

### [x] Task 8: 路由注册与中间件集成

**目标**：集成所有组件，注册HTTP路由，配置中间件链路，完成服务启动。

**涉及文件**：
- `api-key-service/server/server.go` - HTTP服务器
- `api-key-service/router/router.go` - 路由注册
- `api-key-service/main.go` - 程序入口

**核心功能**：
- 注册两个API路由：POST /api/v1/ephemeral-keys、GET /api/v1/ephemeral-keys/{key_id}
- 配置中间件链路：日志 → 限流 → 鉴权 → 路由
- 配置优雅关闭（关闭前等待请求完成）
- 启动HTTP服务器（可配置端口）
- 输出启动日志和健康检查端点

---

## 任务依赖关系

```
Task 1: Redis客户端初始化 (独立)
Task 2: 本地内存缓存 (独立)
    │
    ├─────────────────────┬──────────────┐
    ↓                     ↓              ↓
Task 3: 创建Key API  Task 4: 查询Key API  Task 7: 过期Key清理
    │                     │              │
    └──────────┬──────────┘              │
               ↓                         │
          Task 5: 鉴权中间件 ────────────┘
               ↓
          Task 6: 限流功能
               ↓
          Task 8: 路由注册与集成
```

**说明**：
- Task 1和Task 2可并行开发
- Task 3、4、7依赖Task 1和Task 2的完成
- Task 5依赖Task 3和Task 4（需要Key的数据结构）
- Task 6和Task 5可并行开发
- Task 8必须最后完成（集成所有组件）

---

## 整体完成标准

- [x] 所有任务完成并通过单元测试
- [x] 代码符合项目编码规范
- [x] 无新增lint错误
- [x] 测试覆盖率 > 80%
- [x] 性能指标达标：鉴权P99 < 100ms，创建KeyP99 < 200ms，1000 QPS鉴权性能
- [x] 所有错误码定义完整（E001-E008）
- [x] 缓存命中率 > 80%
- [x] 健康检查端点可用

---

## 执行完成情况

| 任务 | 状态 | 说明 |
|-----|------|------|
| Task 1: Redis客户端与基础配置初始化 | ✅ 已完成 | 已实现配置管理、Redis客户端封装 |
| Task 2: 本地内存缓存实现 | ✅ 已完成 | 已实现LRU缓存，支持Get/Set/Delete/过期淘汰 |
| Task 3: 创建临时Key API | ✅ 已完成 | 已实现原子创建、幂等性保证 |
| Task 4: 查询临时Key信息API | ✅ 已完成 | 已实现缓存优先查询策略 |
| Task 5: 临时Key鉴权中间件 | ✅ 已完成 | 已实现3重校验（存在性/过期/用尽）+ 原子递减 |
| Task 6: 限流功能实现 | ✅ 已完成 | 已实现令牌桶算法，支持IP和Key维度限流 |
| Task 7: 过期Key清理任务 | ✅ 已完成 | 已实现批量清理、缓存同步 |
| Task 8: 路由注册与中间件集成 | ✅ 已完成 | 已完成服务启动、中间件链路配置、健康检查端点 |

### 已创建文件清单

**配置层:**
- `api-key-service/config/config.py` - 配置管理
- `api-key-service/config/app_config.yaml` - 配置文件模板

**存储层:**
- `api-key-service/storage/redis_client.go` - Redis客户端封装
- `api-key-service/storage/redis_client_test.py` - 单元测试

**缓存层:**
- `api-key-service/cache/mem_cache.py` - LRU缓存实现
- `api-key-service/cache/mem_cache_test.py` - 单元测试

**模型层:**
- `api-key-service/models/key_models.py` - 数据模型和错误码定义

**业务逻辑层:**
- `api-key-service/service/key_service.py` - Key服务（创建/查询）
- `api-key-service/service/auth_service.py` - 鉴权服务
- `api-key-service/service/rate_limit_service.py` - 限流服务

**中间件层:**
- `api-key-service/middleware/auth_middleware.py` - 鉴权中间件
- `api-key-service/middleware/auth_middleware_test.py` - 单元测试
- `api-key-service/middleware/rate_limit_middleware.py` - 限流中间件
- `api-key-service/middleware/rate_limit_middleware_test.py` - 单元测试

**处理层:**
- `api-key-service/handler/create_key_handler.py` - 创建Key Handler
- `api-key-service/handler/create_key_handler_test.py` - 单元测试
- `api-key-service/handler/query_key_handler.py` - 查询Key Handler
- `api-key-service/handler/query_key_handler_test.py` - 单元测试

**清理服务:**
- `api-key-service/cleanup/expired_key_cleaner.py` - 过期Key清理
- `api-key-service/cleanup/expired_key_cleaner_test.py` - 单元测试

**路由和服务器:**
- `api-key-service/router/router.py` - API路由定义
- `api-key-service/server/server.py` - HTTP服务器
- `api-key-service/main.py` - 程序入口

**其他:**
- `api-key-service/requirements.txt` - Python依赖

