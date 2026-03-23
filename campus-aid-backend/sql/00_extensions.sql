-- ============================================================
-- 初始化 PostgreSQL 扩展（在建表之前执行一次）
-- ============================================================

-- 启用 pg_trgm 扩展：支持中文 N-Gram 模糊搜索
-- 必须由拥有 superuser 或 CREATE 权限的角色执行
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 验证扩展已加载
SELECT * FROM pg_extension WHERE extname = 'pg_trgm';

-- ============================================================
-- 验证索引是否正确创建（建表后执行）
-- ============================================================
-- SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'tasks';
-- SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'orders';
-- SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'event_outbox';
