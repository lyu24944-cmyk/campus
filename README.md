# 🎓 校园互助平台（二手交易 + 互助跑腿）

> Campus Mutual Aid Platform — 校园闲置二手交易 & 互助跑腿服务

## 📦 项目结构

```
campus/
├── campus-aid-backend/     # FastAPI 后端 (Python)
│   ├── app/
│   │   ├── api/            # RESTful API 路由
│   │   ├── core/           # 配置、数据库、Redis、安全等
│   │   ├── models/         # SQLAlchemy ORM 模型
│   │   ├── worker/         # 延时队列 Worker
│   │   └── ws/             # WebSocket Pub/Sub 实时推送
│   ├── requirements.txt
│   └── Dockerfile
│
└── campus-aid-frontend/    # Vue3 + Vite 前端
    ├── src/
    │   ├── views/          # 页面组件
    │   ├── components/     # 通用组件
    │   ├── composables/    # 组合式 API (WebSocket 等)
    │   ├── store/          # Pinia 状态管理
    │   └── utils/          # 工具函数
    └── package.json
```

## 🛠️ 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3 + Vite + TailwindCSS |
| 后端 | FastAPI + SQLAlchemy (async) |
| 数据库 | PostgreSQL / SQLite |
| 缓存 | Redis (延时队列 + WebSocket Pub/Sub) |
| 对象存储 | MinIO (S3 兼容) |
| 实时通信 | WebSocket + Redis Pub/Sub |

## 🚀 本地启动

### 后端
```bash
cd campus-aid-backend
pip install -r requirements.txt
# 配置 .env 文件
python -m uvicorn app.main:app --reload --port 8000
```

### 前端
```bash
cd campus-aid-frontend
npm install
npm run dev
```

## ✨ 核心功能

- 🛒 闲置商品发布 & 瀑布流浏览
- 💰 担保交易（乐观锁抢购 → 支付 → 发货 → 确认收货）
- 📦 订单状态实时推送（WebSocket）
- 🔄 退款 & 拒收流程
- ⏰ 超时自动取消（Redis 延时队列）
- 📸 图片直传 MinIO（预签名 URL）
- 🔐 JWT 认证 + 学号注册

## 📄 License

MIT
