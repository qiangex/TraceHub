# 开发手册

本文是本地开发操作的唯一入口，负责环境准备、日常启动、数据库迁移、后台任务、
测试和开发排障。
编码约定见 [standards.md](standards.md)，生产发布、升级和运维见
[operations.md](operations.md)。

## 1. 环境准备

前置条件：

- Docker Engine 和 Docker Compose v2。
- Python 3.12+ 和 [uv](https://docs.astral.sh/uv/)。
- Node.js 20.19+ 和 `npx`。

首次准备在仓库根目录执行：

```bash
cp .env.example .env
make setup
```

`make setup` 会启动 PostgreSQL、安装前后端依赖并执行 Alembic 迁移。
默认账号是 `admin` / `admin123`。

## 2. 日常启动

分别打开三个终端：

```bash
make db    # PostgreSQL 16 + pgvector，宿主端口 55432
make api   # FastAPI，127.0.0.1:18080
make web   # Vite，localhost:9527
```

| 服务 | 地址 |
| --- | --- |
| 前端 | <http://localhost:9527> |
| 后端 API | <http://127.0.0.1:18080> |
| Swagger | <http://127.0.0.1:18080/docs> |
| 健康检查 | <http://127.0.0.1:18080/health> |

前端开发期的请求走 `/proxy-default`，由 Vite 转发到后端
`http://127.0.0.1:18080/api/v1`。不要把前端开发地址写成 `/api` 直连。

资料处理在本地默认由 API 内联执行。需要模拟生产的独立处理时，另开终端运行：

```bash
make library-worker
```

## 3. 配置文件

- 后端运行时配置放在仓库根目录 `.env`，模板见 [`.env.example`](../.env.example)。
- 前端配置放在 `frontend/.env`、`frontend/.env.test` 和 `frontend/.env.prod`。
- `.env` 已被 Git 忽略，不要提交真实密钥或生产口令。
- 生产环境的变量清单和生成方式见 [operations.md](operations.md)。
- 资料库的固定处理策略在 `backend/app/core/library_policy.py`，不是环境变量。

## 4. 常用命令

| 命令 | 作用 |
| --- | --- |
| `make help` | 列出 Makefile 目标 |
| `make setup` | 首次起库、安装依赖并迁移 |
| `make install` | 只安装前后端依赖 |
| `make db` | 启动数据库并等待 healthy |
| `make db-stop` | 停止数据库，保留具名卷中的数据 |
| `make api` | 启动后端热更新服务 |
| `make web` | 启动前端开发服务器 |
| `make test` | 启动数据库并运行后端 pytest |
| `make lint` | 结构检查 + 后端 ruff |
| `make structure-check` | 只检查前后端结构和命名 |
| `make migrate` | 执行到最新 Alembic 迁移 |
| `make db-reset` | 清空数据库 schema 后重新迁移，保留上传文件 |
| `make library-worker` | 启动资料处理 Worker |

## 5. 数据库迁移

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
- 测试库会用 SQLAlchemy 元数据重建 schema，不执行 Alembic；pytest 通过不代表迁移
  已验证，改表结构后仍需在真实 PostgreSQL 上执行迁移检查。

## 6. 后台任务

### 资料 Worker

本地默认 `LIBRARY_INLINE_PROCESSING=true`，请求内直接处理资料任务。
需要独立 Worker 时：

```bash
cd backend
uv run python -m app.workers.library.worker
uv run python -m app.workers.library.worker --once
```

本地直接运行 Worker 需要 LibreOffice、OCRmyPDF 和 Tesseract；Docker Worker 镜像已包含这些依赖。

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

### 运维档案回收站清理

回收站默认保留 30 天，可通过 `OPS_RECYCLE_RETENTION_DAYS` 调整。到期单位会生成
删除凭证，并连同服务器、程序、数据库、附件、变更记录和删除申请一起清理：

```bash
cd backend
uv run python -m app.workers.ops_cleanup --dry-run
uv run python -m app.workers.ops_cleanup
```

本地手动执行用于验证清理链路；生产环境应交给 cron 或部署平台定时执行。

## 7. 验证与排查

### 自动化检查

```bash
# 仓库根目录
make test && make lint

# 前端
cd frontend
pnpm icons:check
pnpm typecheck
pnpm build:test
pnpm lint
pnpm test:e2e
```

`pnpm lint` 会执行自动修复；需要单独格式化时运行 `pnpm fmt`。
E2E 首次运行需要安装 Chromium：

```bash
cd frontend
pnpm exec playwright install chromium
```

E2E 默认使用 mock API，不修改本地数据库。需要验证真实链路时，在终端 1 启动
`make db` 和 `make api`，再在终端 2 执行 `pnpm test:e2e:real`。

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

### 常见问题

| 现象 | 排查方向 |
| --- | --- |
| 连不上数据库 | 先执行 `make db`；默认宿主端口是 `55432` |
| 前端依赖或类型异常 | 使用 `npx -y pnpm@12.10.1 install`，不要用不匹配的全局 pnpm |
| 接口返回 401 | 令牌过期、账号停用，或退出登录后令牌版本已失效 |
| 接口返回 403 | 角色缺少菜单、按钮权限，或数据不在角色范围内 |
| 资料一直处理中 | 检查 `LIBRARY_INLINE_PROCESSING`、`make library-worker` 和 Worker 日志 |
| 迁移后开发库异常 | 使用 `make db-reset` 重建开发库；不要对生产库执行该命令 |

生产环境故障、备份恢复和密钥轮换见 [operations.md](operations.md)。
