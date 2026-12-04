# 本地开发

本文覆盖从准备环境到提交前验证的本地闭环。生产部署、升级、备份和故障处置见
[operations.md](operations.md)，编码约定见 [standards.md](standards.md)。

## 首次准备

前置条件：

- Docker Engine 和 Docker Compose v2。
- Python 3.12+ 和 [uv](https://docs.astral.sh/uv/)。
- Node.js 20.19+ 和 `npx`。

在仓库根目录执行：

```bash
cp .env.example .env
make setup
```

`.env.example` 默认是生产口径。本地开发复制后先改成开发值，否则生产校验会拒绝启动：
`ENVIRONMENT=development`、`SECRET_KEY=dev-only-secret-key-change-me-in-production`、
`POSTGRES_PASSWORD=tracehub`、`CORS_ORIGINS` 指向 `localhost:9527`、
`LIBRARY_INLINE_PROCESSING=true`。

`make setup` 会启动 PostgreSQL、安装前后端依赖并执行 Alembic 迁移。初始化迁移
会写入基线数据和开发账号 `admin` / `tracehub!123`。生产管理员按
[运维文档](operations.md#初始化数据库和管理员) 单独初始化。

## 日常启动

分别打开三个终端：

```bash
make db-start  # PostgreSQL 16 + pgvector，宿主端口 55432
make api       # FastAPI，127.0.0.1:18080
make web       # Vite，localhost:9527
```

`make db-start` 只启动 PostgreSQL 容器，不会启动 API、前端或资料 Worker；
API 和前端分别由 `make api`、`make web` 启动。

| 服务 | 地址 |
| --- | --- |
| 前端 | <http://localhost:9527> |
| 后端 API | <http://127.0.0.1:18080> |
| Swagger | <http://127.0.0.1:18080/docs> |
| 健康检查 | <http://127.0.0.1:18080/health> |

前端开发期请求走 `/proxy-default`，由 Vite 转发到后端
`http://127.0.0.1:18080/api/v1`。不要在页面里改成 `/api` 直连。

资料处理默认由 API 内联执行。本机不再直接运行独立的资料 Worker；需要独立
Worker 或整套站点时使用 Docker Compose（`docker compose --profile web up -d --build`
会带上前端站点，`--profile backend` 只起后端，均按生产配置校验 `.env`），见
[operations.md](operations.md#资料-worker)。

停止数据库但保留数据：

```bash
make db-stop
```

## 配置

- 后端运行时配置放在仓库根目录 `.env`，模板是 [`.env.example`](../.env.example)。
  模板默认生产口径，本地开发复制后按“首次准备”里的说明改成开发值。
- 前端配置放在 `frontend/.env`、`frontend/.env.test` 和 `frontend/.env.prod`。
- `.env` 已被 Git 忽略，不要提交真实密钥或生产口令。
- 资料库的固定处理策略在 `backend/app/core/library_policy.py`，不是环境变量。

本地常用的后端变量：

| 变量 | 用途 |
| --- | --- |
| `POSTGRES_*` / `TRACEHUB_DB_PORT` | 数据库账号、库名和宿主机端口 |
| `STORAGE_DIR` | 本地直接运行后端时的上传目录，相对仓库根目录 |
| `TRACEHUB_UPLOAD_DIR` | Docker 部署时挂载到容器的宿主机附件目录，默认 `./data/uploads` |
| `TRACEHUB_WEB_PORT` | `--profile web` 的前端站点宿主机端口，默认 `18081` |
| `LIBRARY_INLINE_PROCESSING` | `true` 由 API 内联处理，`false` 交给 Worker |
| `MAX_UPLOAD_MB` | 单文件上传上限 |
| `OPS_RECYCLE_RETENTION_DAYS` | 运维档案回收站保留天数 |
| `CORS_ORIGINS` | 允许的前端来源；默认包含 `localhost:9527` |

生产环境的变量要求和密钥生成方式见
[operations.md](operations.md#准备主机和配置)。

### 上传目录结构

文件按业务域直接落在 `data/uploads/` 下，数据库只保存相对对象键：

| 对象键 | 内容 |
| --- | --- |
| `ledger/<记录ID>/<随机名>.<后缀>` | 台账记录附件 |
| `ops/<单位ID>/<随机名>.<后缀>` | 运维档案附件 |
| `docs/<资料ID>/v<N>/original.<后缀>` | 资料版本原件 |
| `docs/<资料ID>/v<N>/derived/` | 预览、OCR 等派生文件 |
| `stage/<批次摘要>/<上传令牌>/` | 资料上传暂存，处理完即清理 |
| `imports/<导入批次>/` | 文档导入的临时图片，24 小时后自动清理 |

磁盘文件名使用随机对象键，原始文件名只存在数据库；不要手工移动或重命名文件。

## 常用命令

先执行 `make help` 查看分组。常用场景：

| 什么时候用 | 命令 | 启动或改动什么 |
| --- | --- | --- |
| 第一次拉代码，准备本地环境 | `make setup` | 启动 PostgreSQL；安装前后端依赖；执行 Alembic 迁移 |
| 只重装前后端依赖 | `make install` | 只安装依赖，不启动数据库 |
| 每天开始开发前启动数据库 | `make db-start` | 只启动 PostgreSQL 容器并等待 healthy |
| 启动后端开发服务 | `make api` | 确保 PostgreSQL 已启动，再在本机启动 FastAPI |
| 启动前端开发服务 | `make web` | 只启动 Vite，不启动后端和数据库 |
| 收工停止数据库，保留数据 | `make db-stop` | 只停止 PostgreSQL 容器，不删除具名卷 |
| 拉取新迁移后升级本地库 | `make migrate` | 确保 PostgreSQL 已启动，执行 Alembic 到最新 |
| 本地库结构异常，清空重建 | `make db-reset` | 启动 PostgreSQL，清空本地 schema 后重新迁移；不动上传文件 |
| 提交前跑后端测试 | `make test` | 确保 PostgreSQL 已启动，为本次 pytest 创建独立临时测试库，结束时删除 |
| 提交前跑结构检查和后端 lint | `make lint` | 只跑结构检查和 ruff，不启动数据库 |
| 只检查目录、命名、路由和样式位置 | `make check-structure` | 只做结构检查，不启动数据库 |

`make db-start` 不执行迁移，也不修改数据。`make api` 和 `make test` 会先确保
PostgreSQL 已启动；`make web`、`make lint` 和 `make check-structure` 不依赖数据库。
`make api` 也不会自动执行 Alembic 迁移；拉取新迁移后先运行 `make migrate`。

需要把 API、资料 Worker 和前端站点都放进 Docker 时，使用：

```bash
docker compose --profile web up -d --build
```

它会启动 `postgres`、`api`、`doc-worker` 和 `web` 四个服务，前端站点在
<http://127.0.0.1:18081>；只想要后端、前端交给宿主机 Nginx 时用
`--profile backend`（不含 `web`）。`make db-start` 只启动其中的 `postgres`。
Compose 会按生产配置校验 `.env`，不能使用开发默认密钥。

## 数据库迁移

表结构只通过 Alembic 变更，业务代码不使用 `create_all`。

```bash
cd backend
uv run alembic upgrade head
uv run alembic current
uv run alembic revision --autogenerate -m "add xxx field"
uv run alembic downgrade -1
```

- `alembic/env.py` 从应用配置读取连接串，并导入模型元数据。
- 当前 `0001_initial_schema.py` 是初始化迁移，包含完整表结构和默认数据。
- 如果修改了已经执行过的 `0001`，在仓库根目录执行 `make db-reset` 重建开发库。
- 迁移只按 PostgreSQL 方言生成和验证。
- pytest 用 SQLAlchemy 元数据在临时库建表。改表结构后仍需在真实 PostgreSQL 上执行迁移检查。
- `TEST_DATABASE_URL` 可覆盖测试连接，URL 中的库名用作前缀，须以 `_test` 结尾。
  默认沿用应用连接并附加 `_test`。每次运行都在该前缀后追加随机后缀，连接账号须能创建数据库
  和安装 `vector`、`pg_trgm` 扩展。

## 后台任务

### 资料 Worker

本地默认 `LIBRARY_INLINE_PROCESSING=true`，请求内直接处理资料任务，不需要单独
启动 Worker。需要独立 Worker 时使用 Docker Compose；镜像已包含 LibreOffice、
OCRmyPDF 和 Tesseract 等依赖。启动、日志和排障见
[operations.md](operations.md#资料-worker)。

### 周报与周期报表

周报不需要常驻调度进程，可以交给 cron、CI 或其他调度器：

```bash
cd backend
uv run python -m app.weekly_report --days 7
uv run python -m app.weekly_report --days 30 --out /tmp/report.md
uv run python -m app.weekly_report --days 7 --project 1 --json

uv run python -m app.workers.digest --days 7
```

`digest` 会在当前工作目录的 `data/reports/` 下生成 JSON 和 Markdown 报表。

### Markdown 图片内嵌

资料导入只认内嵌（`data:`）图片：Markdown 里写本地绝对路径，浏览器上传时读不到，
图片就会丢，导入结果会提示“N 张是本地路径或外链”。上传前先把本地图片内嵌进文件，
图片就跟着文档一起走：

```bash
cd backend
uv run python -m app.embed_images 原稿.md              # 生成 原稿.内嵌.md
uv run python -m app.embed_images 原稿.md -o 内嵌.md   # 指定输出
uv run python -m app.embed_images 原稿.md --dry-run    # 只统计不写文件
```

只改图片引用，正文其余部分一字不动；相对路径按输入文件所在目录解析。注意内嵌会把
图片数据写进文件，图多时文件会明显变大，需控制在 `MAX_UPLOAD_MB` 以内。

### 运维档案回收站

回收站默认保留 30 天，可通过 `OPS_RECYCLE_RETENTION_DAYS` 调整。到期单位会生成
删除凭证，并连同服务器、程序、数据库、附件、变更记录和删除申请一起清理：

```bash
cd backend
uv run python -m app.workers.ops_cleanup --dry-run
uv run python -m app.workers.ops_cleanup
```

本地手动执行用于验证清理链路；生产环境应交给 cron 或部署平台定时执行。

### AI 调用正文清理

默认保留 7 天，可通过 `AI_LOG_BODY_RETENTION_DAYS` 调整。使用开发测试库验证清理时执行
`cd backend && uv run python -m app.workers.ai_log_cleanup`。清理仅移除到期的请求和响应正文，审计条目与统计数据保留。

## 验证门禁

交付前必须完整执行本节，并在交付说明中报告实际命令和结果；不要只跑受影响的部分。

### 自动化检查

```bash
# 仓库根目录
make test
make lint

# 前端
cd frontend
pnpm icons:check
pnpm typecheck
pnpm build:test
pnpm lint
pnpm test:e2e
```

`make lint` 包含结构检查和后端 ruff；`pnpm lint` 会执行自动修复。
需要单独格式化前端时运行 `pnpm fmt`。

前端构建会自动把 Office 预览的 Worker/WASM 复制到 `dist/file-viewer/`；本地开发
对应 `public/file-viewer/`，属于生成物，已在 `.gitignore` 中忽略。

E2E 首次运行需要安装 Chromium：

```bash
cd frontend
pnpm exec playwright install chromium
```

E2E 默认使用 mock API，不修改本地数据库。需要验证真实链路时，在终端 1 启动
`make db-start` 和 `make api`，再在终端 2 执行 `pnpm test:e2e:real`。

### 浏览器检查

1. 登录 → 今日行动 → 检索/问答 → 台账（筛选/批量/导出）→ 看板拖拽 → 项目。
2. 资料库 → 导入任务 → 运维档案（列表筛选、详情、附件预览、锁定、审批、回收站）
   → 工时统计 → 周报 → 系统管理（部门/用户/角色/菜单/标签/AI）。
3. 记录详情、资料详情、运维单位详情、404 页面和退出登录。
4. 控制台 0 error、0 warning；重复操作只发一次接口。
5. 常规桌面视口无整页横向滚动，宽表格只在表格内部滚动。
6. 切换主题色和深色模式，语义色正常。
7. 写操作有确认，空态、加载态、筛选和重置正常。

验收范围只有桌面 Web；不检查也不新增平板、手机或窄屏专属交互。

## 本地排障

| 现象 | 排查方向 |
| --- | --- |
| 连不上数据库 | 先执行 `make db-start`；默认宿主端口是 `55432` |
| 前端依赖或类型异常 | 使用 `npx -y pnpm@12.10.1 install`，不要用不匹配的全局 pnpm |
| 接口返回 401 | 令牌过期、账号停用，或退出登录后令牌版本已失效 |
| 接口返回 403 | 角色缺少菜单、按钮权限，或数据不在角色范围内 |
| 资料一直处理中 | 检查 `LIBRARY_INLINE_PROCESSING`；独立 Worker 用 `docker compose ps doc-worker` 和日志排查 |
| 迁移后开发库异常 | 使用 `make db-reset` 重建开发库；不要对生产库执行该命令 |
| 端口被占用 | 检查 `18080`、`9527` 和 `55432` 上的进程，或调整 `.env` 中的端口 |

生产环境故障、备份恢复和密钥轮换见
[operations.md](operations.md#故障处置)。
