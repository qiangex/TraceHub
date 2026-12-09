# TraceHub 开发与运维

- [本地开发](#本地开发) · [验证门禁](#验证门禁) · [浏览器检查](#浏览器检查)
- [生产部署与运维](#生产部署与运维) · [更新与备份](#更新与备份) · [故障处置](#故障处置)

编码约定见 [开发规范](standards.md)。下文的 Make 和 Compose 命令在仓库根目录执行。

## 本地开发

### 首次准备

准备 Python 3.12+、[uv](https://docs.astral.sh/uv/)、Node.js 20.19+ 和 `npx`，以及 PostgreSQL 16 上的专用开发库和账号。
开发库需要 `vector`（pgvector）和 `pg_trgm` 扩展，账号无权创建时由数据库管理员启用。

首次配置时复制 [`.env.example`](../.env.example) 为 `.env`，设置 `ENVIRONMENT=development`、`SECRET_KEY` 和 `CORS_ORIGINS`。
将 `DATABASE_URL` 指向开发库，格式为 `postgresql+psycopg://用户:口令@主机:端口/库名`。连接串中的口令特殊字符须做 URL 编码。`.env` 含有凭据，请妥善保管。

运行 `make setup` 安装依赖并初始化开发库，默认开发账号为 `admin`，密码为 `tracehub!123`。
只重装依赖用 `make install`，查看命令用 `make help`。

直接运行前端命令时，在 `frontend` 中先用 `pnpm --version` 确认版本与 `package.json` 一致（当前为 `12.10.1`）。
如果当前终端没有对应版本，把下文命令中的 `pnpm` 换成 `npx -y pnpm@12.10.1`。

### 日常启动

在两个终端分别运行 `make api` 和 `make web`。

| 服务 | 地址 |
| --- | --- |
| 前端 | <http://localhost:9527> |
| API | <http://127.0.0.1:18080> |
| Swagger | <http://127.0.0.1:18080/docs> |
| 健康检查 | <http://127.0.0.1:18080/health> |

前端开发请求从 `/proxy-default` 经 Vite 转发到后端 `/api/v1`。
前端环境配置见 `frontend/` 下的 `.env`、`.env.test` 和 `.env.prod`，资料库处理策略见 `backend/app/core/library_policy.py`。

### 数据库迁移

`make migrate` 迁移 `DATABASE_URL` 指定的开发库。查看当前版本用 `cd backend && uv run alembic current`。
修改已经执行过的 `0001_initial_schema.py` 后，指向全新的空开发库运行 `make migrate`，验证表结构、扩展和默认数据。

### 后台任务与工具

本地资料任务默认由 API 内联处理。启用独立 Worker 时，确保容器能访问同一个外部开发库。日志命令见 [生产日常运维](#生产日常运维)。

下列命令在 `backend` 目录执行。

| 操作 | 命令 |
| --- | --- |
| 生成最近 7 天周报 | `uv run python -m app.weekly_report --days 7` |
| 导出 30 天周报 | `uv run python -m app.weekly_report --days 30 --out /tmp/report.md` |
| 导出指定项目的 JSON 周报 | `uv run python -m app.weekly_report --days 7 --project 1 --json` |
| 生成 JSON 和 Markdown 周期报表 | `uv run python -m app.workers.digest --days 7`，输出到 `data/reports/` |
| 内嵌 Markdown 本地图片 | `uv run python -m app.embed_images 原稿.md`，生成 `原稿.内嵌.md` |

报表可交给 cron 或 CI 调度。资料导入支持 `data:` 内嵌图片，文件大小须在 `MAX_UPLOAD_MB` 以内。
图片内嵌命令支持 `-o 输出.md` 指定文件，或 `--dry-run` 只统计。相对图片路径以原稿目录为准。

在专用开发库验证清理任务。回收站先加 `--dry-run` 查看命中数量，再执行清理。

```bash
uv run python -m app.workers.ops_cleanup --dry-run
uv run python -m app.workers.ops_cleanup
uv run python -m app.workers.ai_log_cleanup
```

生产执行方式见 [定时清理](#定时清理)。

### 验证门禁

交付前完整执行以下自动化检查，报告实际命令和结果。前端改动还要执行浏览器检查。

#### 自动化检查

显式设置 `TEST_DATABASE_URL`，使用开发或测试实例上的专用账号。库名以 `_test` 结尾，且与 `DATABASE_URL` 的库名不同。
pytest 会追加随机后缀创建临时库，结束时删除。账号需要连接 `postgres` 维护库、创建数据库并启用 `vector` 和 `pg_trgm` 的权限。
pytest 使用 SQLAlchemy 元数据建表，改表结构后还要在空开发库验证 Alembic 初始化迁移。

```bash
make test
make lint
```

以下命令在 `frontend` 目录执行。首次跑 E2E 前安装 Chromium。

```bash
pnpm exec playwright install chromium
```

```bash
pnpm icons:check
pnpm typecheck
pnpm build:test
pnpm lint
pnpm test:e2e
```

`make lint` 检查结构并运行后端 Ruff。前端 `pnpm lint` 会自动修复，单独格式化用 `pnpm fmt`。

E2E 默认使用 mock API。验证真实链路时，先在专用开发库运行 `make migrate`，用 `make api` 启动后端，再从前端目录运行 `pnpm test:e2e:real`。

#### 浏览器检查

- 登录 → 今日行动 → 检索/问答 → 台账（筛选、批量、导出）→ 看板拖拽 → 项目。
- 资料库 → 导入任务 → 运维档案（筛选、详情、附件预览、锁定、审批、回收站）→ 工时统计 → 周报 → 系统管理（部门、用户、角色、菜单、标签、AI）。
- 打开记录详情、资料详情、运维单位详情和 404 页面，检查退出登录。
- 控制台 0 error、0 warning，同一操作只发一次请求。检查写入确认、空态、加载态、筛选和重置。
- 桌面视口下宽表格在表格内滚动，页面保持无横向滚动。切换主题色和深色模式，检查语义色。

验收范围为桌面 Web。

### 本地排障

| 现象 | 先检查 |
| --- | --- |
| 数据库连不上或迁移异常 | 检查 `DATABASE_URL`、账号权限和网络，初始化迁移在空开发库重测 |
| 前端依赖或类型异常 | 确认 pnpm 版本符合 `package.json`，再运行 `pnpm install` |
| 接口返回 `401` / `403` | `401` 查登录状态、账号和令牌。`403` 查角色权限和数据范围 |
| 资料持续处理中 | 检查 `LIBRARY_INLINE_PROCESSING`，独立 Worker 查看 [容器日志](#生产日常运维) |
| 端口被占用 | 后端 `18080` 见 `Makefile`。前端 `9527` 用 `VITE_PORT` 覆盖，E2E `9528` 用 `E2E_PORT` 覆盖 |

## 生产部署与运维

应用使用 Docker Engine 和 Compose v2，连接外部 PostgreSQL。API 与 `doc-worker` 共享宿主机的上传目录。

### 首次部署

1. 在 PostgreSQL 16 上准备专用库和账号，启用 `vector` 和 `pg_trgm`，授予应用账号在目标库的 `public` schema 建表的权限。
   没有现成实例时见 [独立启动 PostgreSQL](#独立启动-postgresql)。
2. 从 [`.env.example`](../.env.example) 创建 `.env`，已有文件直接编辑。执行 `chmod 600 .env`，保留 `ENVIRONMENT=production`，配置 `DATABASE_URL`、`SECRET_KEY` 和站点的 `CORS_ORIGINS`。
   数据库地址须能从容器访问，口令至少 12 个字符，连接串中的特殊字符须做 URL 编码。用 `openssl rand -hex 32` 生成 `SECRET_KEY`。
3. 创建上传目录，赋予容器用户 `UID 10001` 写权限。自定义 `TRACEHUB_UPLOAD_DIR` 时替换下面的路径。

   ```bash
   mkdir -p data/uploads
   sudo chown -R 10001:10001 data/uploads
   ```

#### 初始化数据库和管理员

```bash
docker compose build api &&
  docker compose run --rm --no-deps api alembic upgrade head &&
  docker compose run --rm --no-deps api python -m app.bootstrap_admin
```

按提示输入两次管理员密码。密码长度为 16 至 72 字节，首尾使用非空白字符。

#### 启动服务

```bash
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:18080/health
```

前端默认监听宿主机 `18081`。API `healthy` 后登录检查台账和附件预览。对外访问使用 HTTPS。已有宿主机 Nginx 时见 [前端托管](#前端托管)。

### 生产日常运维

| 操作 | 命令 |
| --- | --- |
| 查看状态 | `docker compose ps` |
| 跟踪日志 | `docker compose logs --tail=100 -f` |
| 查看资料 Worker 日志 | `docker compose logs --tail=100 doc-worker` |
| 停止服务 | `docker compose stop` |
| 启动已有容器或应用 `.env` 变更 | `docker compose up -d` |
| 单独更新前端镜像 | `docker compose up -d --build --no-deps web` |

#### 定时清理

由宿主机定时任务在仓库根目录运行，保留天数见 [`.env.example`](../.env.example)。

```bash
docker compose exec -T api python -m app.workers.ops_cleanup
docker compose exec -T api python -m app.workers.ai_log_cleanup
```

AI 清理任务只删除到期调用正文，保留审计记录和统计数据。

### 更新与备份

暂停写入定时任务并停止服务，在同一个停写窗口备份 PostgreSQL、上传目录和 `.env`。拉取目标版本后依次构建、迁移和启动服务。

```bash
docker compose build &&
  docker compose run --rm --no-deps api alembic upgrade head &&
  docker compose up -d
```

宿主机 Nginx 托管前端时，在 `build` 和 `up -d` 命令后指定 `api doc-worker`，并重新发布 `frontend/dist`。健康检查通过后恢复定时任务。

恢复时采用同一窗口的数据库和附件备份，保留原 `.env` 中的密钥。启动后抽查记录和附件能否访问。

### 故障处置

| 现象 | 先检查 |
| --- | --- |
| API 启动失败或 `/health` 异常 | `docker compose logs --tail=100 api`、`.env` 和容器到数据库的连通性 |
| 上传返回 `413` | 代理请求体上限和应用的 `MAX_UPLOAD_MB` 单文件上限 |
| 资料持续处理中 | [Worker 日志](#生产日常运维)、共享上传目录写权限和磁盘空间 |
| 页面刷新 `404` 或 Office 预览失败 | [前端托管](#前端托管)的 SPA 路由和静态资源发布 |

### 独立启动 PostgreSQL

#### 1. 启动数据库容器

在数据库主机执行。将 `10.0.0.10` 改为应用容器可访问的私网 IP，将 `ADMIN_PASSWORD` 换成管理员强密码。
用防火墙或安全组限制 `5432` 的来源。仅供宿主机直接运行的开发后端使用时可绑定 `127.0.0.1`。

```bash
docker run -d \
  --name tracehub-postgres \
  --restart unless-stopped \
  -e 'POSTGRES_PASSWORD=ADMIN_PASSWORD' \
  -p 10.0.0.10:5432:5432 \
  -v tracehub-postgres-data:/var/lib/postgresql/data \
  pgvector/pgvector:pg16

docker exec tracehub-postgres pg_isready -h 127.0.0.1 -U postgres -d postgres
```

保存管理员密码。重建容器时继续挂载 `tracehub-postgres-data` 数据卷。

#### 2. 创建数据库和应用账号

等 `pg_isready` 返回 `accepting connections` 后，用 SQL 客户端以 `postgres` 管理员连接 `postgres` 库。
将 `APP_PASSWORD` 换成应用账号的独立强密码。开启自动提交，逐条执行 SQL。

```sql
CREATE DATABASE tracehub;
CREATE USER tracehub WITH PASSWORD 'APP_PASSWORD';
GRANT CONNECT ON DATABASE tracehub TO tracehub;
```

仍用管理员账号，将连接切换到 `tracehub` 库，启用扩展并授权应用账号在 `public` schema 建表。

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
GRANT USAGE, CREATE ON SCHEMA public TO tracehub;
```

#### 3. 配置应用连接串

在仓库根目录的 `.env` 中填写以下配置，替换应用账号密码和数据库地址。密码中的特殊字符须做 URL 编码。

```dotenv
DATABASE_URL=postgresql+psycopg://tracehub:APP_PASSWORD@10.0.0.10:5432/tracehub
```

#### 为已有 PostgreSQL 14 容器安装 pgvector

以下步骤适用于已有的 `postgres:14`（Debian Trixie）容器。示例将 `postgres14` 换成同一 PostgreSQL 大版本和 Debian 发行版、内置 pgvector 的镜像。先备份现有数据库，切换时暂停写入。
PostgreSQL 14 已结束官方支持。新部署用本节开头的 PostgreSQL 16 镜像。

```bash
docker pull pgvector/pgvector:0.8.2-pg14-trixie
```

```bash
docker stop postgres14 &&
  docker rename postgres14 postgres14-before-pgvector &&
  docker run -d \
    --name postgres14 \
    --volumes-from postgres14-before-pgvector \
    -p 127.0.0.1:5432:5432 \
    pgvector/pgvector:0.8.2-pg14-trixie

docker exec postgres14 pg_isready -h 127.0.0.1 -d postgres
```

`--volumes-from` 复用原容器的数据挂载，数据库账号和密码沿用原值。两个容器共用数据目录，只运行其中一个。示例端口供宿主机本机访问，有跨主机访问需求时按原部署配置端口和网络。

数据库就绪后，用管理员连接 TraceHub 的目标库。用下面的 SQL 检查 `vector` 和 `pg_trgm` 是否可用。`installed_version` 有值表示已在当前库启用。

```sql
SELECT name, default_version, installed_version
FROM pg_available_extensions
WHERE name IN ('vector', 'pg_trgm');
```

目标库和应用账号尚未创建时，先执行[创建数据库和应用账号](#2-创建数据库和应用账号)中的建库和建用户 SQL。确认扩展可用后，在目标库执行扩展和授权语句。最后配置 `DATABASE_URL`，执行[初始化迁移](#数据库迁移)。

### 前端托管

Compose 自带前端容器，将 `/api/` 转发给 API。用宿主机 Nginx 托管时，执行 `docker compose up -d --build api doc-worker`，日常启动和应用 `.env` 变更用 `docker compose up -d api doc-worker`。

在 `frontend` 中用[项目指定的 pnpm](#首次准备)运行 `pnpm install` 和 `pnpm build`，将完整的 `dist/`（含 `file-viewer/`）发布到 Nginx 站点的 `root` 目录。
在站点的 `server` 中添加以下路由。

```nginx
location / {
    try_files $uri $uri/ /index.html;
}

location /api/ {
    client_max_body_size 64m;
    proxy_pass http://127.0.0.1:18080;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

代理端口与 `TRACEHUB_API_PORT` 一致。按单次请求的文件总量加 multipart 开销设置上传上限。启用 HTTPS，将 API 实际收到的代理直连地址填入 `TRUSTED_PROXY_IPS`。
