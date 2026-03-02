按 Token 的 RPM 限流（可配置）
背景描述
当前只有全局/粗粒度 RPM 指标，无法阻止单个 token 的请求洪峰；需要按 token 做隔离与保护。
需求
●对模型调用入口按 token_id 实施 RPM 限流（N 次/分钟）。
●提供管理接口为指定 token 设置 rpm，并支持默认值（未配置时使用默认）。
●超限必须返回 HTTP 429，包含 Retry-After 响应头，并返回固定错误码 RATE_LIMITED。
验收标准
●将某 token 的 rpm 设为 5，在 1 分钟内第 6 次调用返回 429，且 Retry-After 存在。
●使用另一 token 同样请求，不应受到该 token 限流影响（互相隔离）。
