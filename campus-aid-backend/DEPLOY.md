# 校园互助平台 — 生产部署指南

## 一、首次部署（申请 SSL 证书）

### 1. 构建前端
```bash
cd campus-aid-frontend
npm install && npm run build
# 产出 → dist/ 目录
```

### 2. 临时启动（HTTP 模式申请证书）

先将 `nginx.conf` 中 443 server 块**整段注释掉**，只保留 80 端口：
```bash
cd campus-aid-backend
docker compose up -d nginx
```

### 3. 申请 Let's Encrypt 证书
```bash
docker compose run --rm certbot certonly \
  --webroot -w /var/www/certbot \
  -d yourdomain.com \
  --email your@email.com \
  --agree-tos \
  --no-eff-email
```

### 4. 恢复完整配置
将 `nginx.conf` 中 443 server 块取消注释，替换 `yourdomain.com` 为你的真实域名。

### 5. 正式启动全部服务
```bash
docker compose up -d --build
```

## 二、证书自动续期

`docker-compose.yml` 中的 `certbot` 容器每 12 小时自动执行 `certbot renew`。

续期后需 reload Nginx（加入 crontab）：
```bash
# 每天凌晨 3 点 reload
0 3 * * * docker compose exec nginx nginx -s reload
```

## 三、环境变量（`.env` 文件）

```dotenv
PG_PASSWORD=your_strong_password
FRONTEND_URL=https://yourdomain.com
S3_ENDPOINT_URL=https://oss.yourdomain.com
S3_ACCESS_KEY=xxx
S3_SECRET_KEY=xxx
S3_BUCKET=campus-aid
S3_PUBLIC_URL=https://oss.yourdomain.com/campus-aid
```

## 四、常用运维命令

```bash
# 查看日志
docker compose logs -f api worker

# 重启单个服务
docker compose restart api

# 数据库备份
docker compose exec postgres pg_dump -U postgres campus_aid > backup.sql

# 完全停止（不删数据）
docker compose down

# 完全停止并删除数据（危险！）
docker compose down -v
```
