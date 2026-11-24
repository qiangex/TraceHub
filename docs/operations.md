# 生产部署与运维

单机 Docker Compose 部署。本地开发见 [development.md](development.md)，编码约定见
[standards.md](standards.md)。

## 部署结构

前端有两种托管方式，按现场条件二选一；后端完全相同，区别只在前端 `dist/` 由谁托管：

```text
# 方案 A（默认）：前端也在 Compose 里
浏览器 → web（容器内 Nginx：静态站点 + /api/ 反向代理）→ api → PostgreSQL / 宿主机附件目录

# 方案 B：复用宿主机上已有的 Nginx
浏览器 → 宿主机 Nginx（静态站点 + /api/ 反向代理）→ api → PostgreSQL / 宿主机附件目录
```

| 组件 | 说明 |
| --- | --- |
| web | 方案 A 使用。前端镜像（Node 构建 + Nginx 托管），默认发布到宿主机 `18081` |
| API | 容器内监听 `8000`，只在 `127.0.0.1:18080` 暴露，供排障直连 |
| PostgreSQL | 默认绑定 `127.0.0.1:55432`，数据在 `tracehub-postgres-data` |
| doc-worker | 不对外，与 API 共享同一宿主机附件目录 |

服务用 Compose profile 分组：

| 启动方式 | 包含服务 | 适用场景 |
| --- | --- | --- |
| `--profile backend` | postgres + api + doc-worker | 前端由宿主机 Nginx 托管（方案 B） |
| `--profile web` | 上面三个 + web | 前后端都在 Docker 里（方案 A） |

单机单实例，不包含 Kubernetes、Redis、Celery 或独立文件服务。数据库和附件目录必须
一起备份。

## 首次部署

### 准备主机和配置

- Linux，Docker Engine，Docker Compose v2。用方案 A 时，前端在容器内构建，
  宿主机不需要 Node、pnpm 或 Python。
- 方案 B 才需要在宿主机上准备 Nginx 和 TLS 证书；方案 A 可以在 web 容器前再放一层
  反向代理来终止 TLS（见[上线检查](#上线检查)）。
- 磁盘同时容纳数据库、上传文件和备份；只对外开放 `80/443`。

```bash
cp .env.example .env
chmod 600 .env
```

`.env.example` 默认是生产口径，其中的 `CHANGE_ME` 占位值必须全部替换，
否则 API 会因弱密钥或弱口令拒绝启动。本地开发会把它改成开发值，不能直接用于生产。

关键配置（完整模板见 [`.env.example`](../.env.example)）：

| 配置 | 要求 |
| --- | --- |
| `SECRET_KEY` | 至少 32 位高熵随机值，不能使用示例值 |
| `POSTGRES_PASSWORD` | 至少 12 位，非弱口令 |
| `POSTGRES_USER` / `POSTGRES_DB` | 建议使用独立账号和库名 |
| `CORS_ORIGINS` | 实际前端来源，例如 `https://tracehub.example.com` |
| `TRUSTED_PROXY_IPS` | 反向代理到 API 的直连地址 |
| `AI_CONFIG_ENCRYPTION_KEY` / `OPS_CONFIG_ENCRYPTION_KEY` | 建议显式设置并长期保存 |
| `TZ` / `TIMEZONE` | 与业务使用的时区一致 |
| `TRACEHUB_API_PORT` / `TRACEHUB_DB_PORT` | 默认 `18080` / 仅本机 `55432` |
| `TRACEHUB_WEB_PORT` | 方案 A 的前端站点端口，默认 `18081`；`8080` 常被别的服务占用 |
| `TRACEHUB_UPLOAD_DIR` | 宿主机附件目录，默认 `./data/uploads` |

```bash
openssl rand -hex 32   # SECRET_KEY
openssl rand -hex 24   # POSTGRES_PASSWORD
openssl rand -hex 32   # AI_CONFIG_ENCRYPTION_KEY
openssl rand -hex 32   # OPS_CONFIG_ENCRYPTION_KEY
```

两个加密密钥分别保护模型 API Key 和运维档案密码。变更后已保存的密文无法解密，
需要重新录入；留空时从 `SECRET_KEY` 派生，轮换 `SECRET_KEY` 也会使其失效。

Compose 默认 `ENVIRONMENT=production`（可用 `.env` 覆盖，仅供本地开发）。生产环境
启动时拒绝默认密钥、弱数据库口令和默认管理员密码，所以 `.env` 必须保留
`ENVIRONMENT=production` 并替换 `CHANGE_ME`。API 端口只允许反向代理访问；
同机部署可把端口绑定到 `127.0.0.1`。
方案 A 的 web 容器同样只对外暴露一个端口，TLS 建议在它前面再放一层反向代理终止。

附件目录需要能被容器用户 `UID 10001` 写入。首次部署或修改目录后执行：

```bash
mkdir -p data/uploads
sudo chown -R 10001:10001 data/uploads
```

如果设置了 `TRACEHUB_UPLOAD_DIR`，把上面的 `data/uploads` 换成实际目录。

### 从旧版具名卷迁移附件

旧版把附件放在 `tracehub-uploads` 具名卷。切换到宿主机目录前，先停 API 和 Worker，
把卷内容复制到新目录：

```bash
docker compose stop api doc-worker
UPLOAD_DIR="${TRACEHUB_UPLOAD_DIR:-./data/uploads}"
mkdir -p "$UPLOAD_DIR"
docker run --rm \
  -v tracehub-uploads:/from:ro \
  -v "$(realpath "$UPLOAD_DIR"):/to" \
  alpine:3.20 \
  sh -c 'cp -a /from/. /to/'
sudo chown -R 10001:10001 "$UPLOAD_DIR"
```

确认附件数量和预览正常后再删除旧卷；不要在新目录验证前直接删除 `tracehub-uploads`。

### 初始化数据库和管理员

```bash
docker compose up -d postgres
docker compose --profile backend run --rm --no-deps api alembic upgrade head
```

生成管理员密码哈希：

```bash
docker compose --profile backend run --rm --no-deps api \
  python -c "from getpass import getpass; from app.core.security import hash_password; print(hash_password(getpass('新密码: ')))"
```

写入数据库：

```bash
HASH='$2b$12$...'
docker compose exec -T postgres psql -U tracehub -d tracehub \
  -v hash="$HASH" -c "UPDATE sys_user SET hashed_password = :'hash' WHERE username = 'admin';"
```

改过 `POSTGRES_USER` / `POSTGRES_DB` 时同步替换 `psql` 参数。默认密码不再被启动检查拦截，
但内网部署仍应在首次登录后按安全要求改掉。

### 启动服务

```bash
# 方案 A：前后端都在 Docker 里
docker compose --profile web up -d --build
docker compose ps
curl -fsS http://127.0.0.1:18081/            # 前端站点
curl -fsS http://127.0.0.1:18080/health      # API 健康检查

# 方案 B：只起后端，前端交给宿主机 Nginx
docker compose --profile backend up -d --build
docker compose ps
curl -fsS http://127.0.0.1:18080/health
```

API 启动时会再次执行迁移并等待 PostgreSQL healthy；Worker 和 web 在 API 健康后启动。
改过 `TRACEHUB_API_PORT` / `TRACEHUB_WEB_PORT` 时替换上面的端口。

### 前端托管

#### 方案 A：容器内 Nginx（默认）

`web` 服务用 `frontend/Dockerfile` 两阶段构建：Node 构建 `dist/`，再拷进 Nginx 镜像。
容器内的 Nginx 负责托管静态站点并把 `/api/` 转发到 `api:8000`，反向代理目标由
compose 的 `API_UPSTREAM` 注入，不需要改镜像。前端改动后重建即可：

```bash
docker compose --profile web build web
docker compose --profile web up -d web
```

`dist/file-viewer/` 里的 Word / Excel / PowerPoint 预览资源已包含在镜像中，无需额外处理。

#### 方案 B：宿主机 Nginx

宿主机需要 Node.js 20.19+ 和 `pnpm@12.10.1`，或改成在 CI 构建后只上传 `dist/`：

```bash
cd frontend
npx -y pnpm@12.10.1 install
pnpm build
```

把 `frontend/dist/` 整体发布到静态目录，例如 `/var/www/tracehub/`。`dist/file-viewer/`
包含 Word / Excel / PowerPoint 在线预览所需的 Worker 和 WASM 资源，不能遗漏。
Nginx 示例：

```nginx
server {
    listen 80;
    server_name tracehub.example.com;

    root /var/www/tracehub;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:18080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

`location /` 必须回退到 `index.html`，否则刷新前端路由会 404。TLS 可以在同一台
Nginx 终止。按实际网络把反向代理直连地址写入 `TRUSTED_PROXY_IPS`，不要填写
客户端网段，也不要信任任意 `X-Forwarded-For`。

### 上线检查

- 生产密钥、数据库口令和两个加密密钥已替换。
- `admin` 仍为默认密码时已修改（或确认内网环境接受该默认值）。
- `CORS_ORIGINS` 只包含实际前端来源。方案 A 同源访问时通常不需要额外配置。
- 前端托管就绪：方案 A 用 `docker compose ps` 确认 `web` 为 healthy，方案 B 确认
  Nginx 的 `/` 回退和 `/api/` 转发可用。
- `/health` 返回 `200`，`postgres`/`api`/`web` healthy，`doc-worker` Up。
- 前端登录、刷新路由、资料预览和附件 Office 预览正常；备份、日志轮转和防火墙已配置。

## 发布与回滚

发布前先按[备份与恢复](#备份与恢复)备份数据库和附件目录。

```bash
git pull

# 方案 A：重建后端和前端镜像
docker compose --profile web build api doc-worker web
docker compose --profile web run --rm --no-deps api alembic upgrade head
docker compose --profile web up -d

# 方案 B：只重建后端，前端单独构建后发布 dist/
docker compose --profile backend build api doc-worker
docker compose --profile backend run --rm --no-deps api alembic upgrade head
docker compose --profile backend up -d
# cd frontend && npx -y pnpm@12.10.1 install && pnpm build   # 再把 dist/ 发布到静态目录

docker compose ps
curl -fsS http://127.0.0.1:18080/health
```

单实例发布会有短暂停机。发布后检查登录、首页、台账、资料库和 Worker 日志。

回滚：

1. 代码回滚到上一个版本，重新构建并启动。
2. 只有确认迁移可逆且数据风险已评估时，才执行 Alembic 降级。
3. 涉及表结构或数据变更时，优先恢复升级前的数据库和附件目录。

不要执行 `docker compose down -v` 来“重置”生产环境。

## 日常运维

### 巡检与日志

```bash
docker compose ps
curl -fsS http://127.0.0.1:18080/health
docker stats --no-stream
docker system df
docker compose logs --tail=200 api
docker compose logs --tail=200 doc-worker
docker compose logs --tail=200 web    # 方案 A 才有 web
```

- 每日：容器 Up、健康检查 200、Worker 无持续重试、磁盘和备份正常。
- 每周：检查 API/Worker 错误日志和模型调用。
- 每月：审查账号权限和备份保留周期，做一次恢复演练。
- 升级前：先备份数据库和附件目录。

Docker 日志由宿主机管理，需配置轮转避免占满磁盘。项目没有内置 Prometheus
或告警平台，使用外部监控检查 `/health`、容器状态和磁盘空间。

### 资料 Worker

生产固定 `LIBRARY_INLINE_PROCESSING=false`，任务由 `doc-worker` 消费：

```bash
docker compose ps doc-worker
docker compose logs -f doc-worker
docker compose restart doc-worker
```

Worker 使用 PostgreSQL 租约和心跳，正常重启后未完成任务会重试。不要手工删除
`library_jobs` 或上传临时文件；先看日志和任务状态。

失败时检查：Worker 是否运行、LibreOffice/OCR/磁盘错误、附件目录是否可写、目录是否
与 API 同路径、是否超过重试上限。资源上限由 `LIBRARY_WORKER_CPUS` 和
`LIBRARY_WORKER_MEMORY_LIMIT` 控制。

### 回收站清理

回收站保留天数由 `OPS_RECYCLE_RETENTION_DAYS` 控制，默认 30 天。建议每天低峰期
执行：

```cron
0 3 * * * cd /opt/tracehub && docker compose exec -T api python -m app.workers.ops_cleanup >> /var/log/tracehub-ops-cleanup.log 2>&1
```

任务会清理 `purge_after` 到期的单位并生成删除凭证。执行前确认 `api` 容器运行，
并接入日志轮转。

## 备份与恢复

### 备份

至少每天一次，并复制到另一台机器或对象存储。保留周期按组织要求设置。

```bash
mkdir -p backups
STAMP=$(date +%Y%m%d-%H%M%S)
UPLOAD_DIR="${TRACEHUB_UPLOAD_DIR:-./data/uploads}"

docker compose exec -T postgres sh -c \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
  > "backups/tracehub-db-$STAMP.dump"

tar czf "backups/tracehub-uploads-$STAMP.tar.gz" -C "$UPLOAD_DIR" .
```

检查可读性：

```bash
docker compose exec -T postgres pg_restore --list \
  < "backups/tracehub-db-$STAMP.dump" | head
tar tzf "backups/tracehub-uploads-$STAMP.tar.gz" | head
```

`.env` 含口令和密钥，不能放在公开目录；用密码管理器或加密 secrets 备份。数据库和
附件目录用同一个 `STAMP` 组成恢复点。自定义了 `TRACEHUB_UPLOAD_DIR` 时，执行上述
命令前先在当前 shell 中设置同名变量。

### 恢复

恢复前停止 API 和 Worker：

```bash
docker compose stop api doc-worker
UPLOAD_DIR="${TRACEHUB_UPLOAD_DIR:-./data/uploads}"
test -n "$UPLOAD_DIR" && [ "$UPLOAD_DIR" != "/" ] || { echo "附件目录无效"; exit 1; }

docker compose exec -T postgres sh -c \
  'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' \
  < "backups/tracehub-db-$STAMP.dump"

rm -rf "$UPLOAD_DIR"/*
tar xzf "backups/tracehub-uploads-$STAMP.tar.gz" -C "$UPLOAD_DIR"
sudo chown -R 10001:10001 "$UPLOAD_DIR"

# 按部署方案恢复：方案 A 用 --profile web，方案 B 用 --profile backend
docker compose --profile web up -d
```

恢复后检查：

```bash
curl -fsS http://127.0.0.1:18080/health
docker compose ps
docker compose logs --tail=100 api
```

登录后抽查记录、资料预览、附件下载和 Worker 任务。生产恢复前先在独立环境演练，
不要直接覆盖唯一可用实例。

## 密钥与安全

- 管理员密码通过「系统管理 → 用户管理」或 bcrypt 哈希更新。
- `SECRET_KEY` 轮换会使 JWT 失效，用户需要重新登录。
- 两个加密密钥留空时从 `SECRET_KEY` 派生；轮换 `SECRET_KEY` 后已保存的模型 Key、
  服务器/数据库密码无法解密，需要重新录入。
- 修改数据库口令后同步更新 `.env`，重启 API 和 Worker。
- 只开放必要端口，数据库端口禁止暴露公网。
- 定期审查账号、角色和部门数据范围；备份加密保存；不可信文件在入口做病毒扫描。
- AI 外部模型地址不能指向回环或私网；本地模型地址必须在
  `LOCAL_AI_ALLOWED_HOSTS` 白名单。

## 故障处置

| 现象 | 优先检查 | 处理 |
| --- | --- | --- |
| `/health` 返回 `503` | `docker compose ps`、PostgreSQL 日志 | 恢复数据库或网络，再重启 API |
| API 启动后立即退出 | API 日志、`.env` | 修正生产密钥或数据库口令后重启 |
| 前端刷新路由 404 | Nginx `try_files`（web 容器或宿主机） | 增加 SPA 回退到 `index.html` |
| 前端打不开或样式全丢 | `web` 容器状态、`docker compose logs web` | 方案 A 重建 `web` 镜像；方案 B 检查 `dist/` 是否整体发布 |
| 浏览器报跨域 | `CORS_ORIGINS` | 改成实际前端来源并重启 API |
| 资料一直处理中 | Worker 状态、日志、磁盘 | 重启 Worker，确认任务租约和附件目录 |
| 上传或预览失败 | `MAX_UPLOAD_MB`、临时磁盘、文件格式、`dist/file-viewer/` | 扩容或换用受支持格式；Office 预览异常时确认静态资源完整发布 |
| AI 调用全部失败 | 模型配置、调用记录、网络和地址白名单 | 检查 Provider、Key 和出站网络 |
| 突然大量 401 | `SECRET_KEY` 或令牌版本变化 | 确认是否执行过密钥轮换，必要时重新登录 |
| 磁盘空间不足 | `docker system df`、附件目录、容器日志 | 清理已确认无用的镜像/日志，扩大磁盘 |

```bash
docker image prune
docker builder prune
```

不要执行 `docker compose down -v`，不要直接删除 `tracehub-postgres-data` 或宿主机
附件目录，除非已备份并明确要清空环境。

本地开发问题见 [development.md](development.md#本地排障)。
