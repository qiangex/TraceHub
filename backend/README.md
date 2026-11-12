# TraceHub 后端

TraceHub 的 API 服务：FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic，
数据库统一使用 PostgreSQL 16 + pgvector。

产品与数据设计见 [../docs/design.md](../docs/design.md)，目录结构和编码约定见
[../docs/code-standards.md](../docs/code-standards.md)，资料库行为见
[../docs/library.md](../docs/library.md)。

## 1. 启动

需要 Python 3.12+、uv 和 Docker。仓库根目录已经提供 Makefile：

```bash
make setup   # 首次：起库、装依赖、执行迁移
make api     # 日常启动
```

不用 make 时：

```bash
cp .env.example .env
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 18080
```

| 入口 | 地址 |
| --- | --- |
| Swagger | <http://127.0.0.1:18080/docs> |
| ReDoc | <http://127.0.0.1:18080/redoc> |
| OpenAPI JSON | <http://127.0.0.1:18080/api/v1/openapi.json> |
| 健康检查 | <http://127.0.0.1:18080/health> |

基线迁移会写入 `admin` / `admin123` 和 `aqiang` 两个开发账号，密码只保存 bcrypt 哈希。
生产环境会拒绝默认管理员密码启动，首次部署需先执行迁移并预置新的 bcrypt 哈希，
具体步骤见 [仓库 README 的生产部署](../README.md#生产部署)。

## 2. 接口

所有业务接口都在 `/api/v1` 下，完整参数和响应以 Swagger 为准。

- 标准 REST：HTTP 状态码即结果，响应体直接是数据，不包 `{code, data}`。
- 错误使用 FastAPI `{"detail": "中文文案"}`。
- 公开接口不需要令牌；普通接口需要 Bearer Token。
- 页面级接口按菜单授权，按钮级接口按菜单权限码校验。
- 记录、工时、统计和提醒等业务查询还会应用角色数据范围。

| 模块 | 作用 |
| --- | --- |
| `/system/auth` | 登录、当前用户、退出 |
| `/ledger/items`、`/ledger/attachments` | 记录、看板、批量、XLSX、跟进、附件和回收站 |
| `/ledger/projects`、`/ledger/tags` | 项目和标签 |
| `/ledger/reminders`、`/ledger/worklogs` | 提醒、人天报工、汇总和导出 |
| `/system/depts`、`/system/users`、`/system/roles`、`/system/menus` | 部门、成员、角色和菜单 |
| `/library/documents`、`/library/versions`、`/library/uploads` | 资料文档、版本、预览和上传暂存 |
| `/library/import-tasks` | 资料导入任务 |
| `/ai` | 模型配置、调用记录、解析、问答和周报 |

## 3. 配置

完整模板见仓库根目录 [../.env.example](../.env.example)，应用配置读取在
`app/core/config.py`。

- `SECRET_KEY` 生产环境必须替换为至少 32 位的随机值，可用 `openssl rand -hex 32`。
- 生产环境同时拒绝弱数据库口令；Compose 部署需显式设置至少 12 位的 `POSTGRES_PASSWORD`。
- Compose 固定用 `POSTGRES_*` 自动编码连接串；本地后端直连外部库时才设置 `DATABASE_URL` 并先做 URL 编码。
- `TRUSTED_PROXY_IPS` 只填写反向代理的直连地址，用于安全解析 `X-Forwarded-For`。
- 登录失败按账号和来源 IP 分别限流，计数在 API 进程内维护，多副本部署需要网关或共享存储配合。
- AI 模型连接、超时和调用日志策略在「系统管理 → AI 能力 → 模型配置」中维护。
- 资料库格式白名单、相似度阈值、OCR 语言和向量模型固定维护在
  `app/core/library_policy.py`，不通过环境变量调整。

## 4. 数据库与迁移

表结构只通过 Alembic 变更，禁止在业务代码中使用 `create_all`。

```bash
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "add xxx field"
uv run alembic downgrade -1
```

- `0001_initial_schema.py` 是唯一的初始化迁移，包含当前完整表结构和默认数据；后续变更从 `0002` 开始追加。
- 如果本地执行过旧版 `0001` 后又直接修改了它，需要到仓库根目录执行 `make db-reset` 重建 schema。
- 迁移只按 PostgreSQL 方言生成和验证，不维护跨方言兼容分支。

## 5. 时间口径

数据库时间统一存 UTC 且不带时区；页面上的“今天 / 本周”按 `TIMEZONE` 对应的本地日历日计算。
所有换算走 `app/core/time.py`，业务代码不要直接使用 `date.today()`。

## 6. 测试

```bash
uv run pytest
uv run ruff check .
```

测试跑在真实 PostgreSQL 的独立库 `tracehub_test` 上，不存在会自动创建。每个用例开始前会清空测试表，
不会影响开发库 `tracehub`。换库时用 `TEST_DATABASE_URL` 覆盖。

改行为就要补或改 `tests/test_*.py`，提交前两条命令都必须通过。

## 7. 定时任务

周报不需要常驻调度进程，命令行直接生成 Markdown 或落盘，交给 cron 或其他调度器执行：

```bash
uv run python -m app.weekly_report --days 7
uv run python -m app.weekly_report --days 30 --out /tmp/report.md
uv run python -m app.weekly_report --days 7 --project 1 --json
uv run python -m app.workers.digest --days 7
```

## 8. 代码入口

- API 路由：`app/api/v1/`
- 业务逻辑：`app/services/`
- Pydantic 模型：`app/schemas/`
- SQLAlchemy 模型和枚举：`app/models/`
- 配置、权限、时间和存储：`app/core/`
- 后台任务：`app/workers/`

具体分层与写法以 [../docs/code-standards.md](../docs/code-standards.md) 为准。
