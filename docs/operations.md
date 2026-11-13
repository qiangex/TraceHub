# 部署与运维

本文是生产部署与运维的唯一来源，负责生产部署、版本升级、日常巡检、备份恢复、
安全维护和故障处置。
本地开发见 [development.md](development.md)，编码约定见 [standards.md](standards.md)。

## 1. 部署结构

生产环境由前端静态站点和一套 Docker Compose 后端组成，后者包含 PostgreSQL、API 和
`library-worker`。

| 组件 | 对外暴露 | 数据 |
| --- | --- | --- |
| 前端静态站点 | `80/443` | 构建产物 |
| API | 由反向代理转发 `/api/` | 无持久数据，依赖数据库和上传卷 |
| PostgreSQL | 默认只绑定 `127.0.0.1:55432` | 具名卷 `tracehub-postgres-data` |
| library-worker | 不对外 | 与 API 共享具名卷 `tracehub-uploads` |

当前是单机单实例部署，不包含 Kubernetes、Redis、Celery 或独立文件服务。
数据库和上传文件必须一起备份；只备份其中一项无法完整恢复资料证据链。

## 2. 生产前准备

- 一台安装 Docker Engine 和 Docker Compose v2 的 Linux 主机。
- 构建前端所需的 Node.js 20.19+ 和 `pnpm@12.10.1`，或在 CI 中完成构建后只上传
  `frontend/dist/`；生产主机本身不需要 Python 或 uv。
- 已解析到服务器的域名和 TLS 证书。
- 一个静态 Web 服务器，本文用 Nginx 举例。
- 足够同时容纳数据库、上传文件和备份的磁盘空间。
- 只对外开放 `80/443`；数据库端口不要暴露到公网，API 端口只供反向代理访问。

## 3. 生产配置

在部署目录执行：

```bash
cp .env.example .env
chmod 600 .env
```

至少检查以下配置，完整模板见 [`.env.example`](../.env.example)：

| 配置 | 生产要求 |
| --- | --- |
| `SECRET_KEY` | 至少 32 位的高熵随机值，不能使用示例值 |
| `POSTGRES_PASSWORD` | 至少 12 位，不能使用常见弱口令或默认值 |
| `POSTGRES_USER` / `POSTGRES_DB` | 生产建议使用独立名称和账号 |
| `CORS_ORIGINS` | 填写实际前端来源，例如 `https://tracehub.example.com` |
| `AI_CONFIG_ENCRYPTION_KEY` | 建议显式设置并长期保存；留空时从 `SECRET_KEY` 派生 |
| `OPS_CONFIG_ENCRYPTION_KEY` | 建议显式设置并长期保存；留空时从 `SECRET_KEY` 派生 |
| `TRUSTED_PROXY_IPS` | 填写反向代理到 API 的直连地址，只信任这些地址 |
| `TZ` / `TIMEZONE` | 与业务使用的本地日历时区保持一致 |
| `TRACEHUB_API_PORT` | API 在宿主机上的监听端口，默认 `18080` |
| `TRACEHUB_DB_PORT` | 数据库在宿主机上的端口，默认仅本机可访问 |
| `OPS_RECYCLE_RETENTION_DAYS` | 运维档案回收站保留天数，默认 `30` |
| `LIBRARY_WORKER_CPUS` / `LIBRARY_WORKER_MEMORY_LIMIT` | 按服务器规格设置 Worker 上限 |

生成密钥：

```bash
openssl rand -hex 32   # SECRET_KEY
openssl rand -hex 24   # POSTGRES_PASSWORD
openssl rand -hex 32   # AI_CONFIG_ENCRYPTION_KEY（建议显式设置）
openssl rand -hex 32   # OPS_CONFIG_ENCRYPTION_KEY（建议显式设置）
```

`AI_CONFIG_ENCRYPTION_KEY` 用于加密模型服务 API Key。它变更后，已保存的模型 Key
将无法解密，需要在「系统管理 → AI 能力 → 模型配置」中重新录入。
如果留空，它会从 `SECRET_KEY` 派生，因此轮换 `SECRET_KEY` 也会影响模型 Key。

`OPS_CONFIG_ENCRYPTION_KEY` 用于加密运维档案中的服务器和数据库密码。它变更后，
已保存的运维密码将无法解密，需要重新录入；留空时会从 `SECRET_KEY` 派生。

Compose 会将 API 和 Worker 的 `ENVIRONMENT` 固定为 `production`。API/Worker 启动时
会拒绝默认密钥和弱数据库口令，API 还会拒绝内置管理员的默认密码。

Compose 会把 API 发布到宿主机 `${TRACEHUB_API_PORT}`。请用云安全组或主机防火墙限制
该端口只允许反向代理访问；如果反向代理和 API 在同一台机器，也可以用 Compose override
把端口改为绑定 `127.0.0.1`。

## 4. 首次部署

### 4.1 初始化数据库和管理员

```bash
# 只启动数据库
docker compose up -d postgres

# 此时 API 尚未启动，先执行迁移
docker compose --profile app run --rm --no-deps api alembic upgrade head
```

生成管理员密码的 bcrypt 哈希：

```bash
docker compose --profile app run --rm --no-deps api \
  python -c "from getpass import getpass; from app.core.security import hash_password; print(hash_password(getpass('新密码: ')))"
```

将输出写入 `HASH` 后更新管理员密码：

```bash
HASH='$2b$12$...'
docker compose exec -T postgres psql -U tracehub -d tracehub \
  -v hash="$HASH" -c "UPDATE sys_user SET hashed_password = :'hash' WHERE username = 'admin';"
```

如果修改过 `POSTGRES_USER` 或 `POSTGRES_DB`，同步替换 `psql` 命令中的值。
必须在启动 API 前完成这一步，否则生产启动检查会拒绝默认管理员密码。

### 4.2 启动后端

```bash
docker compose --profile app up -d --build
docker compose ps
curl -fsS http://127.0.0.1:18080/health
```

API 启动时会再次执行 `alembic upgrade head`，并等待 PostgreSQL healthy。
`library-worker` 只有在 API 健康后才会启动。
如果修改过 `TRACEHUB_API_PORT`，把检查命令中的 `18080` 换成实际端口。

### 4.3 构建和托管前端

```bash
cd frontend
npx -y pnpm@12.10.1 install
pnpm build
```

将 `frontend/dist/` 发布到静态站点目录，例如 `/var/www/tracehub/`。
前端生产环境请求 `/api/v1`，必须由反向代理转发到 API。

### 4.4 Nginx 示例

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

`location /` 必须回退到 `index.html`，否则刷新前端路由会 404。
TLS 终止可以放在同一台 Nginx 上，使用现有证书或 Certbot 配置。

如果 API 部署在反向代理后面，按实际网络确认 API 看到的代理直连地址，再写入
`TRUSTED_PROXY_IPS`。不要直接填写客户端网段，也不要把任意 `X-Forwarded-For`
当作可信来源。

## 5. 版本升级与回滚

上线前先按本文“备份与恢复”同时备份数据库和上传卷。

```bash
# 1. 更新代码和前端静态文件
git pull
cd frontend
npx -y pnpm@12.10.1 install
pnpm build

# 2. 构建后端镜像并执行迁移
cd ..
docker compose --profile app build api library-worker
docker compose --profile app run --rm --no-deps api alembic upgrade head

# 3. 重启（单实例会有短暂停机）
docker compose --profile app up -d

# 4. 验证
docker compose ps
curl -fsS http://127.0.0.1:18080/health
```

发布后至少检查登录、首页、台账、资料库和 Worker 日志。

回滚应在维护窗口内执行：

1. 代码回滚到上一个发布版本，重新构建并启动。
2. 只有确认迁移可逆且数据风险已评估时，才执行 Alembic 降级。
3. 涉及表结构或数据变更时，优先恢复升级前的数据库和上传卷备份。

不要执行 `docker compose down -v` 来“重置”生产环境，它会删除数据库和上传文件卷。

## 6. 上线检查清单

- `SECRET_KEY`、数据库口令、`AI_CONFIG_ENCRYPTION_KEY` 和
  `OPS_CONFIG_ENCRYPTION_KEY` 已替换为生产值。
- `admin` 默认密码已修改，并确认生产启动检查通过。
- `CORS_ORIGINS` 只包含实际前端来源。
- Nginx 的 `/` 回退和 `/api/` 反向代理都可用。
- `/health` 返回 `200`；`postgres`、`api` 为 healthy，`library-worker` 为 Up。
- 前端登录、刷新任意路由、打开资料预览均正常。
- 备份目录、磁盘空间和日志轮转策略已经配置。
- 防火墙没有暴露 PostgreSQL 端口；反向代理已启用 HTTPS。

## 7. 日常巡检与日志

在部署目录执行：

```bash
docker compose ps
curl -fsS http://127.0.0.1:18080/health
docker compose logs --tail=200 api
docker compose logs --tail=200 library-worker
docker stats --no-stream
docker system df
```

维护节奏：

- **每日**：三个容器持续为 `Up`，健康检查返回 `200`；Worker 没有连续重试或转换
  失败；磁盘空间和备份结果正常。
- **每周**：检查 API/Worker 错误日志，确认模型调用和资料任务没有持续失败。
- **每月**：审查账号权限和备份保留周期，并做一次恢复演练。
- **升级前**：先备份数据库和上传卷，再执行“版本升级与回滚”。

运维档案回收站需要单独配置定时清理。建议每天低峰期执行一次：

```cron
0 3 * * * cd /opt/tracehub && docker compose exec -T api python -m app.workers.ops_cleanup >> /var/log/tracehub-ops-cleanup.log 2>&1
```

任务会处理 `purge_after` 已到期的单位，生成删除凭证并清理业务数据、变更记录和附件。
执行前确认 `api` 容器处于运行状态，并把日志接入现有日志轮转策略。

持续观察日志：

```bash
docker compose logs -f api
docker compose logs -f library-worker

# 最近一段时间或只看错误关键字
docker compose logs --since 30m api
docker compose logs --tail=500 api | grep -Ei "error|traceback|exception"
```

Docker 日志默认由宿主机管理。生产环境应在 Docker daemon 或日志采集器中配置轮转，
避免容器日志占满磁盘。项目没有内置 Prometheus 或告警平台；除运维档案回收站清理脚本外，
其他周期维护应使用外部监控或定时脚本检查 `/health`、容器状态和磁盘空间。

## 8. 备份与恢复

### 备份

建议至少每天执行一次，并把备份复制到另一台机器或对象存储。保留周期按组织要求设置，
例如每日保留 7 天、每周保留 4 周。

```bash
mkdir -p backups
STAMP=$(date +%Y%m%d-%H%M%S)

# 数据库
docker compose exec -T postgres sh -c \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
  > "backups/tracehub-db-$STAMP.dump"

# 上传文件卷
docker run --rm \
  -v tracehub-uploads:/data:ro \
  -v "$PWD/backups:/backup" \
  alpine:3.20 \
  tar czf "/backup/tracehub-uploads-$STAMP.tar.gz" -C /data .
```

检查备份是否可读：

```bash
docker compose exec -T postgres pg_restore --list \
  < "backups/tracehub-db-$STAMP.dump" | head
tar tzf "backups/tracehub-uploads-$STAMP.tar.gz" | head
```

`.env` 中包含数据库口令和应用密钥，不能和普通静态备份放在公开目录；应使用密码管理器
或加密的 secrets 备份。`.env` 应限制为部署账号可读。上传卷和数据库应使用同一个
`STAMP` 组成一套恢复点。

### 恢复

恢复前先停止 API 和 Worker，避免恢复过程中继续写入：

```bash
docker compose stop api library-worker

# 恢复数据库；先在一个测试实例验证恢复流程
docker compose exec -T postgres sh -c \
  'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' \
  < "backups/tracehub-db-$STAMP.dump"

# 恢复上传卷
docker run --rm \
  -v tracehub-uploads:/data \
  -v "$PWD/backups:/backup" \
  alpine:3.20 \
  sh -c "rm -rf /data/* && tar xzf /backup/tracehub-uploads-$STAMP.tar.gz -C /data"

docker compose --profile app up -d
```

恢复后检查：

```bash
curl -fsS http://127.0.0.1:18080/health
docker compose ps
docker compose logs --tail=100 api
```

然后登录，抽查记录、资料预览、附件下载和 Worker 任务。生产恢复前应在独立环境演练，
不要直接覆盖唯一可用实例。

## 9. Worker 与任务

生产环境 Compose 固定 `LIBRARY_INLINE_PROCESSING=false`，资料任务由
`library-worker` 消费：

```bash
docker compose ps library-worker
docker compose logs -f library-worker
docker compose restart library-worker
```

Worker 使用 PostgreSQL 租约和心跳领取任务，正常重启后未完成任务会按租约重试。
不要手工删除 `library_jobs` 记录或上传中的临时文件；应先查看 Worker 日志和任务状态。

资料处理失败时优先检查：

- Worker 是否运行，日志是否提示 LibreOffice、OCR 或磁盘错误。
- 上传卷是否可写，磁盘是否已满。
- `tracehub-uploads` 卷是否与 API 挂载到同一个容器路径。
- 任务是否超过重试上限；需要重试时优先使用导入任务页面的重试入口。

Worker 资源上限由 `LIBRARY_WORKER_CPUS` 和 `LIBRARY_WORKER_MEMORY_LIMIT` 控制。
大文件 OCR 或 Office 转换失败时，先确认内存和临时空间，再调整上限。

## 10. 安全维护

### 密钥和账号

- 管理员密码通过「系统管理 → 用户管理」或部署时生成的 bcrypt 哈希更新。
- `SECRET_KEY` 轮换会使现有 JWT 失效，用户需要重新登录。
- `AI_CONFIG_ENCRYPTION_KEY` 若未固定，会从 `SECRET_KEY` 派生；轮换 `SECRET_KEY`
  后，原模型 API Key 将无法解密，需要重新录入。
- `OPS_CONFIG_ENCRYPTION_KEY` 若未固定，也会从 `SECRET_KEY` 派生；轮换 `SECRET_KEY`
  后，原服务器和数据库密码将无法解密，需要重新录入。
- 修改数据库口令后，必须同步更新 `.env` 并重建/重启 API 和 Worker。
- 生产环境只保留必要的公开端口，数据库端口禁止暴露到公网。

### 数据和访问

- 定期审查管理员、角色和部门数据范围，及时停用离职账号。
- 备份文件包含敏感业务数据，应加密存储并限制读取权限。
- Markdown 预览和模型输出不能替代文件入口扫描；不可信文件应在入口增加病毒扫描。
- AI 外部模型地址不能指向回环或私网；本地模型地址必须配置在
  `LOCAL_AI_ALLOWED_HOSTS` 白名单。

## 11. 故障处置

| 现象 | 优先检查 | 处理 |
| --- | --- | --- |
| `/health` 返回 `503` | `docker compose ps`、PostgreSQL 日志 | 恢复数据库或网络，再重启 API |
| API 启动后立即退出 | API 日志、`.env`、管理员密码 | 修正生产密钥或默认管理员密码后重启 |
| 前端刷新路由 404 | Nginx `try_files` | 增加 SPA 回退到 `index.html` |
| 浏览器报跨域 | `CORS_ORIGINS` | 改成实际前端来源并重启 API |
| 资料一直处理中 | Worker 状态、日志、磁盘 | 重启 Worker，确认任务租约和上传卷 |
| 上传或预览失败 | `MAX_UPLOAD_MB`、临时磁盘、文件格式 | 扩容或换用受支持格式后重试 |
| AI 调用全部失败 | 模型配置、调用记录、网络和地址白名单 | 检查 Provider、Key 和出站网络 |
| 突然大量 401 | `SECRET_KEY` 或令牌版本变化 | 确认是否执行过密钥轮换，必要时重新登录 |
| 磁盘空间不足 | `docker system df`、上传卷、容器日志 | 清理已确认无用的镜像/日志，扩大卷或磁盘 |

清理 Docker 资源时不要删除具名卷：

```bash
# 只清理未使用的镜像和构建缓存
docker image prune
docker builder prune
```

不要执行 `docker compose down -v`、不要直接删除 `tracehub-postgres-data` 或
`tracehub-uploads`，除非已经完成备份并明确要清空环境。

