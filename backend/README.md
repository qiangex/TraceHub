# TraceHub 后端

TraceHub 的 API 服务：**FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic**，
数据库统一用 **PostgreSQL 16 + pgvector**（容器编排在仓库根目录的 `docker-compose.yml`）。

这份文档只讲**怎么跑起来、有哪些接口、配置怎么给**。
产品与交互设计见 [../docs/design.md](../docs/design.md)，
代码怎么组织见 [../docs/code-standards.md](../docs/code-standards.md)（那份是编码约定的唯一来源）。

---

## 1. 快速开始

需要 Python **3.12+** 与 [uv](https://docs.astral.sh/uv/)。

仓库根目录有 make 入口：`make db` 起库、`make api` 起后端（`make help` 看全部）。
下面是不用 make 时的手动命令，**两段的执行目录不同**。

先起数据库（**在仓库根目录执行**，容器名 `tracehub-postgres`，宿主端口 55432）：

```bash
docker compose up -d postgres
docker compose ps                 # 看状态，healthy 即可
```

再起后端（**在 backend/ 执行**）。首次准备，只做一次：

```bash
cp .env.example .env              # 默认连 127.0.0.1:55432 上的 tracehub 库，一般不用改
uv sync                           # 安装依赖（含 dev 组的 pytest / ruff）
uv run alembic upgrade head       # 建表并写入部门、角色、用户、菜单等初始化数据
uv run python -m app.bootstrap    # 幂等兜底：初始化账号不存在时才创建
uv run python -m app.seed         # 可选：写入 4 条演示记录
```

日常启动，每次就这一条：

```bash
uv run uvicorn app.main:app --reload --port 18080
```

| 入口 | 地址 |
| --- | --- |
| Swagger 文档 | <http://127.0.0.1:18080/docs> |
| ReDoc | <http://127.0.0.1:18080/redoc> |
| OpenAPI JSON | <http://127.0.0.1:18080/api/v1/openapi.json> |
| 健康检查 | <http://127.0.0.1:18080/health>（在 `/api/v1` 前缀之外） |

基线迁移会写入当前初始化账号（`admin` / `admin123`、`aqiang`）、部门和角色，
密码只保存 bcrypt 哈希。`BOOTSTRAP_ADMIN_*` 仅是初始化账号缺失时 `app.bootstrap` 的兜底配置。
默认密码仅供开发，**上线前务必在用户管理中修改**。

前端开发服务器在 9527，Vite 已把 `/api` 代理到 `127.0.0.1:18080`，本地联调不需要处理跨域。

---

## 2. 目录结构

```
backend/
├─ app/
│  ├─ main.py           FastAPI 入口：CORS、lifespan、路由挂载、/health
│  ├─ api/v1/           路由层，HTTP 概念（路径、Query、状态码、依赖）只出现在这里
│  ├─ schemas/          Pydantic 入参出参，与 api/ 同名分文件
│  ├─ services/         业务逻辑；AI 相关收在 services/ai/ 子包
│  ├─ models/           SQLAlchemy 2.0 模型与领域枚举
│  ├─ core/             config（配置）/ deps（依赖与权限）/ security（JWT、口令）/ time（时间口径）
│  ├─ db/               base（Base、TimestampMixin、utcnow）/ session（引擎与会话）
│  ├─ workers/          后台任务，目前是周期报表落盘
│  ├─ bootstrap.py      初始化账号缺失时的幂等兜底
│  ├─ seed.py           演示数据初始化，可重复执行
│  └─ weekly_report.py  周报命令行入口
├─ alembic/             迁移脚本；versions/ 由 autogenerate 产出，不参与 ruff 检查
├─ tests/               pytest；直连 PostgreSQL 的独立测试库 tracehub_test
├─ data/                运行时产物：uploads/（附件）、reports/（周期报表）
├─ Dockerfile           生产镜像：python:3.12-slim + subversion + uv 官方静态二进制
└─ pyproject.toml / uv.lock / alembic.ini / .env.example
```

依赖方向只有一条：`api → service → model`，`schemas` 两边都用。
路由层**不写业务逻辑**，业务判断放 service；需要拒绝时 service 侧抛
`HTTPException(status_code=..., detail="中文可读文案")`，`detail` 会直接展示给用户。

---

## 3. 接口一览

所有业务接口都在 `/api/v1` 下，按模块注册在 `app/api/v1/__init__.py`。
风格是**标准 REST**：HTTP 状态码即结果，响应体直接是数据，不包 `{code, data}` 信封；
出错时是 FastAPI 原生的 `{"detail": "中文文案"}`。

鉴权列的含义：

| 标记 | 含义 | 依赖 |
| --- | --- | --- |
| 公开 | 不需要令牌 | — |
| 登录 | 需要 `Authorization: Bearer <access_token>` | `CurrentUser` |
| 菜单访问 | 当前用户任一启用角色关联了对应菜单 | `CurrentUser` + `require_menu_access` |
| 按钮权限 | 当前用户任一启用角色关联了对应按钮权限 | `CurrentUser` + `require_permission` |
| 共享令牌 | 外部系统写入，请求头 `X-TraceHub-Token` | `verify_ingest_token` |
| 订阅令牌 | 日历客户端，URL 查询参数 `token` | `verify_calendar_token` |

### 认证 `/auth`

| 方法 | 路径 | 作用 | 鉴权 |
| --- | --- | --- | --- |
| POST | `/auth/login` | 登录，返回 `access_token` | 公开 |
| GET | `/auth/me` | 当前登录用户 | 登录 |
| POST | `/auth/logout` | 退出登录 | 登录 |

### 记录 `/items`（主战场）

| 方法 | 路径 | 作用 | 鉴权 |
| --- | --- | --- | --- |
| GET | `/items` | 列表，筛选 + 分页 + 排序 | 登录 |
| POST | `/items` | 新建记录 | 可写 |
| GET | `/items/board` | 看板数据，可按 `status/assignee/priority/project` 分组 | 登录 |
| GET | `/items/export` | 导出 CSV，带当前筛选条件，单次最多 5000 条 | 登录 |
| POST | `/items/batch` | 批量改状态 / 改项目 / 改负责人 / 加减标签 | 可写 |
| GET | `/items/{item_id}` | 详情 | 登录 |
| PATCH | `/items/{item_id}` | 更新记录 | 可写 |
| DELETE | `/items/{item_id}` | 软删除（进回收站） | 可写 |
| POST | `/items/{item_id}/restore` | 从回收站恢复 | 可写 |
| POST | `/items/{item_id}/status` | 变更状态，写时间线 | 可写 |
| GET | `/items/{item_id}/logs` | 跟进时间线 | 登录 |
| POST | `/items/{item_id}/logs` | 追加跟进记录 | 可写 |

### 附件

| 方法 | 路径 | 作用 | 鉴权 |
| --- | --- | --- | --- |
| GET | `/items/{item_id}/attachments` | 附件列表 | 登录 |
| POST | `/items/{item_id}/attachments` | 上传附件（multipart） | 可写 |
| GET | `/attachments/{attachment_id}/download` | 下载附件 | 登录 |
| DELETE | `/attachments/{attachment_id}` | 删除附件 | 可写 |

### 基础数据

| 方法 | 路径 | 作用 | 鉴权 |
| --- | --- | --- | --- |
| GET | `/projects` | 项目列表 | 登录 |
| GET | `/projects/summary` | 项目维度汇总（未闭环 / 超期） | 登录 |
| POST | `/projects` | 新建项目 | 可写 |
| PATCH | `/projects/{project_id}` | 更新项目 | 可写 |
| DELETE | `/projects/{project_id}` | 删除项目 | 可写 |
| GET | `/tags` | 标签列表 | 登录 |
| POST | `/tags` | 新建标签 | 可写 |
| PATCH | `/tags/{tag_id}` | 更新标签 | 可写 |
| DELETE | `/tags/{tag_id}` | 删除标签 | 可写 |
| GET | `/users` | 成员列表 | 登录 |
| GET | `/users/options` | 成员下拉选项（轻量） | 登录 |
| POST | `/users` | 新增成员 | 管理员 |
| PATCH | `/users/{user_id}` | 更新成员 | 可写 |

### 检索、统计与提醒

| 方法 | 路径 | 作用 | 鉴权 |
| --- | --- | --- | --- |
| GET | `/search` | 全局检索，标题与描述都搜 | 登录 |
| GET | `/stats/overview` | 总览（未闭环 / 超期 / 今日到期等） | 登录 |
| GET | `/stats/dashboard` | 仪表盘（总览 + 项目汇总，一次请求拿全） | 登录 |
| GET | `/stats/trend` | 新增与完成趋势，7–180 天 | 登录 |
| GET | `/stats/workload` | 成员在办量 | 登录 |
| GET | `/reminders` | 提醒聚合：超期 / 今日到期 / 即将到期 / 停滞，支持 `scope=mine` | 登录 |

### AI `/ai`

模型配置有两个入口：系统管理 → AI 能力 → 模型配置（推荐，支持外部 / 本地 / Magpie 三类
OpenAI 兼容服务），以及 `AI_PROVIDER` / `AI_API_KEY` 环境变量兜底。调用顺序是数据库默认模型 →
数据库备用模型 → 环境变量 → 业务规则；页面只展示密钥掩码，完整 Key 加密落库。

没有可用模型时，下面的业务接口走服务端内置规则，一样能用；接入模型后自动升级为模型输出，
**但不允许引入库外信息**。每次尝试都会写入调用记录（调用次数、成功率、Token、耗时、失败与备用切换），
不保存完整 Prompt 和响应。

| 方法 | 路径 | 作用 | 鉴权 |
| --- | --- | --- | --- |
| GET / POST | `/ai/providers` | 模型配置列表 / 新增 | 菜单 / `ai:provider:add` |
| PATCH / DELETE | `/ai/providers/{id}` | 修改 / 删除模型配置 | `ai:provider:edit` / `ai:provider:remove` |
| GET | `/ai/providers/{id}/models` | 拉取并缓存 `/models` 模型列表 | `ai:provider:test` |
| POST | `/ai/providers/{id}/default` / `fallback` | 设置全局唯一的默认 / 备用模型 | `ai:provider:edit` |
| GET | `/ai/call-logs` | 调用记录，默认只查业务调用 | 调用记录菜单 |
| GET | `/ai/call-logs/summary` | 调用次数、成功率、Token、耗时与备用切换统计 | 调用记录菜单 |
| GET | `/ai/call-logs/options` | 调用记录筛选项 | 调用记录菜单 |
| POST | `/ai/parse` | 自然语言 → 结构化草稿 | 可写 |
| POST | `/ai/quick-add` | 一句话录入，解析并直接创建 | 可写 |
| GET | `/ai/similar` | 标题相似查重 | 登录 |
| POST | `/ai/items/{item_id}/summarize` | 把跟进记录压成结论与待办 | 登录 |
| GET | `/ai/weekly-report` | 周期报表草稿，1–90 天，可按项目 | 登录 |
| POST | `/ai/ask` | 问答式检索，回答附检索条件与支撑记录 | 登录 |

### 代码仓库 `/code`

| 方法 | 路径 | 作用 | 鉴权 |
| --- | --- | --- | --- |
| GET | `/code/repositories` | 仓库列表与最近同步状态 | 代码仓库任一二级菜单 |
| POST | `/code/repositories` | 新增 SVN 仓库 | `repositories:add` |
| PATCH | `/code/repositories/{repository_id}` | 更新仓库和路径规则 | `repositories:edit` |
| DELETE | `/code/repositories/{repository_id}` | 删除仓库及其提交事实 | `repositories:remove` |
| POST | `/code/repositories/{repository_id}/sync` | 启动异步任务，连续增量拉取到当前 HEAD | `repositories:sync` |
| GET | `/code/repositories/{repository_id}/sync` | 查询拉取状态、进度和统计 | `repositories:sync` |
| GET | `/code/commits` | 提交记录，支持仓库、项目、日期和关键词筛选 | 代码仓库任一二级菜单 |

### 日历订阅 `/calendar`

| 方法 | 路径 | 作用 | 鉴权 |
| --- | --- | --- | --- |
| GET | `/calendar/status` | 订阅开关与订阅地址 | 登录 |
| GET | `/calendar/items.ics` | 未闭环记录的到期日历（iCalendar） | 订阅令牌 |

日历客户端发不了自定义请求头，所以令牌只能放 URL 里。`/calendar/status` 会用 `CALENDAR_TOKEN`
给当前用户签发专属只读令牌；查询时仍按该用户当前角色的数据范围过滤。没配置签名密钥时入口直接关闭。

### 外部接入 `/integrations`

全部用共享令牌鉴权，约定只传最小字段，各渠道的复杂报文由各自的适配器转换后再调用。

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| POST | `/integrations/items` | 通用记录写入，供脚本与自动化使用 |
| POST | `/integrations/im/{channel}/webhook` | IM 机器人消息接入 |
| POST | `/integrations/email/webhook` | 邮件转记录（主题 + 正文一起解析） |
| POST | `/integrations/git/webhook` | 代码仓库事件接入，解析提交信息里的 `TH-123` 回写时间线 |
| POST | `/integrations/tickets/webhook` | 外部工单事件，按编号绑 `external_ref` 并同步状态 |

反过来`TICKET_SYNC_URL` 配好之后，本系统这边的状态变化会推给外部系统。
编号统一写成 `<系统>:<外部编号>`（`jira:PROJ-128`、`zentao:3412`）。

---

## 4. 配置

全部配置项在 `app/core/config.py`，可以用环境变量或 `.env` 覆盖（`.env.example` 是模板）。
下面只列需要关心的，其余用默认值即可。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://tracehub:tracehub@127.0.0.1:55432/tracehub` | 项目唯一的库；端口对应 compose 的 `TRACEHUB_DB_PORT` |
| `SECRET_KEY` | 开发占位值 | JWT 签名密钥，HS256 建议不短于 32 字节，**生产必须替换** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080`（7 天） | 令牌有效期 |
| `BOOTSTRAP_ADMIN_USERNAME` / `BOOTSTRAP_ADMIN_PASSWORD` | 空 | 首次运行 `app.bootstrap` 时创建账号；只在账号不存在时生效 |
| `BOOTSTRAP_ADMIN_DISPLAY_NAME` / `BOOTSTRAP_ADMIN_ROLE_NAME` | `管理员` / `系统管理员` | 初始账号昵称与初始角色名称，创建后均可动态修改 |
| `TIMEZONE` | `Asia/Shanghai` | 决定"今天/本周"与超期判断按哪一天算（见第 6 节） |
| `STORAGE_DIR` | 仓库根目录 `data/uploads` | 附件落盘目录；从 `backend/` 启动时相对写法为 `../data/uploads` |
| `MAX_UPLOAD_MB` | `20` | 单个附件大小上限 |
| `CORS_ORIGINS` | `http://localhost:5173,...` | 允许的前端来源，逗号分隔；开发期走 Vite 代理时用不到 |
| `AI_PROVIDER` | `none` | 环境变量兜底模型；`none` 不启用，`openai` 走 OpenAI 兼容接口 |
| `AI_BASE_URL` / `AI_API_KEY` / `AI_MODEL` | OpenAI 官方地址 / 空 / `gpt-4o-mini` | 页面未配置可用模型或调用全部失败时使用；Key 为空则 AI 功能降级为规则 |
| `AI_CONFIG_ENCRYPTION_KEY` | 空 | 模型配置 API Key 的 Fernet 来源；留空时从 `SECRET_KEY` 派生 |
| `AI_TIMEOUT_SECONDS` | `60` | 单个模型配置未单独设超时时的默认值 |
| `AI_TOTAL_TIMEOUT_SECONDS` | `25` | 一次业务调用（默认→备用→环境变量整条降级链）的总时间预算；比单个超时更严格，保证后端先于前端请求超时返回 |
| `AI_MAX_TOKENS` | `2048` | 单次对话最大输出 token；留空交给服务端默认 |
| `AI_LOG_CAPTURE_BODIES` | `true` | 是否在调用详情中保存完整 Prompt 与上游响应正文 |
| `AI_LOG_BODY_MAX_CHARS` | `100000` | 单条请求 / 响应正文最多保留的字符数，超出部分会标记截断 |
| `INGEST_TOKEN` | `dev-ingest-token` | 外部写入共享令牌，放在 `X-TraceHub-Token` 头里 |
| `CALENDAR_TOKEN` | 空 | 日历订阅令牌签名密钥；留空则 `/calendar/items.ics` 关闭 |
| `TICKET_SYNC_URL` / `TICKET_SYNC_TOKEN` | 空 | 外部工单同步地址与令牌；不配则只接收、不推送 |
| `SVN_PASSWORD_ENCRYPTION_KEY` | 空 | SVN 密码的 Fernet 密钥来源；留空时从 `SECRET_KEY` 派生 |
| `SVN_BINARY` | `svn` | 手动拉取使用的官方 SVN 客户端命令 |
| `SVN_TIMEOUT_SECONDS` | `20` | 单次 SVN 命令超时 |
| `SVN_SYNC_BATCH_SIZE` | `10` | 后台任务内部每个小批次的 revision 数；任务会连续处理到 HEAD |
| `SVN_COLLECT_DIFF` | `true` | 是否逐 revision 统计增删行数 |
| `SVN_DIFF_MAX_PATHS` | `1000` | 单个 revision 超过该路径数时跳过逐行统计；`0` 表示不限制 |

生产环境至少要把 `SECRET_KEY` 和 `INGEST_TOKEN` 换成随机值：

```bash
export SECRET_KEY=$(openssl rand -hex 32)
export INGEST_TOKEN=$(openssl rand -hex 16)
```

---

## 5. 数据库与迁移

表结构**只通过 Alembic 变更**，禁止 `create_all`（它只在测试夹具里用）。

```bash
uv run alembic upgrade head                                  # 升到最新
uv run alembic revision --autogenerate -m "add xxx field"    # 改完模型生成迁移
uv run alembic downgrade -1                                  # 回退一步
```

- 迁移脚本读取的是应用配置里的 `DATABASE_URL`，`alembic.ini` 不单独维护连接串。
- `0003_current_schema.py` 是**合并后的一次性表结构和初始化数据**，
  后续变更一律从 `0004` 开始追加新版本，不要再改基线文件。
- 基线已在 PostgreSQL 16 上实测通过（`upgrade head` → `alembic check` 无差异 → `downgrade base` 可完整回退）；
  `ai_meta` / `meta` 落成真正的 `jsonb`，时间列是 `timestamp without time zone`（UTC，见第 6 节）。
- 迁移只按 PostgreSQL 方言生成和验证，没有 `render_as_batch` 之类的跨方言兜底。
- `data/`（附件、周期报表）在 `.gitignore` 里，不入库。

模型约定：SQLAlchemy 2.0 风格（`Mapped[...]` / `mapped_column`），时间戳统一继承 `TimestampMixin`，
JSON 字段直接用 `sqlalchemy.dialects.postgresql.JSONB`，外键删除行为显式声明。

领域枚举（`models/enums.py`）统一用字符串存储，避免各家数据库原生枚举类型的迁移差异：

- 类型：`requirement` 需求 / `issue` 整改问题 / `followup` 待跟进
- 状态：`pending` 待处理 / `in_progress` 处理中 / `done` 已完成 / `on_hold` 挂起 / `wont_do` 不做
- 优先级：`high` / `medium` / `low`；角色由管理员在角色管理中动态创建和分配

---

## 6. 时间口径（改动前先看这里）

库里所有时间列是 **UTC 且不带时区**（`db/base.py` 的 `utcnow`），
而页面上说的"今天""本周"是**本地日历日**（`TIMEZONE`）。

两者换算只能走 `core/time.py`（`local_today` / `local_day_bounds` / `to_local_date`）。
**不要在业务代码里直接写 `date.today()`** —— 东八区凌晨 0 点到 8 点创建的记录会被算到前一天，
按"今天/昨天"筛选时就会漏掉它们。

---

## 7. 定时任务与运维命令

周报**不需要常驻调度进程**，命令行模块直接产出 Markdown，交给系统 cron 或 IM 机器人即可：

```bash
uv run python -m app.weekly_report --days 7                    # 打印近 7 天
uv run python -m app.weekly_report --days 30 --out /tmp/report.md
uv run python -m app.weekly_report --days 7 --project 1 --json

uv run python -m app.workers.digest --days 7                   # 落到 data/reports/（md + json）
uv run python -m app.weekly_report --days 7 --push              # 生成后推送到 DIGEST_WEBHOOK_URL
```

摘要外送是可选的：`DIGEST_WEBHOOK_URL` 为空时命令只在本地产出报表；配置后按
`DIGEST_WEBHOOK_FORMAT`（`markdown` / `json`）POST，令牌放在 `X-TraceHub-Token`。
推送失败返回非零退出码，但不影响本地文件生成，适合交给 cron 做失败告警。

用 Docker 起生产环境（在仓库根目录执行）：

```bash
docker compose up -d postgres
docker compose --profile app up -d
```

---

## 8. 测试与检查

```bash
uv run pytest            # 全部用例（当前 110 个），跑在独立 PG 测试库 tracehub_test 上
uv run ruff check .      # line-length 120、target py312，规则 E/F/I/UP/B
```

测试夹具在 `tests/conftest.py`：`client` 直接覆盖 `get_db` 依赖指向测试库，
`auth_headers` 给出登录后的请求头，`project` / `admin_user` 提供常用基础数据。
改行为就要补 / 改 `tests/test_*.py`，提交前两条命令都要过。

单元测试**跑在真实 PostgreSQL 上**（库名 `tracehub_test`，不存在会自动创建），和开发、生产同一个方言，
避免"测试库能过、线上才暴露"的差异。每个用例开始前 `TRUNCATE ... RESTART IDENTITY CASCADE` 清表，
用例之间互不影响，也不会碰开发库 `tracehub`。跑之前先 `docker compose up -d postgres`；
换库用 `TEST_DATABASE_URL` 覆盖。

---

## 9. 写代码的约定

完整规则见 [../docs/code-standards.md](../docs/code-standards.md) 的第 6、7 节，这里只留最容易被忽略的几条：

1. **只用官方支持的写法**：`Annotated` 依赖注入、SQLAlchemy 2.0 `Mapped` / `select()`、Alembic 迁移。
2. **依赖注入统一走 `core/deps.py`** 的 `DbSession` / `CurrentUser` / `require_menu_access` /
   `require_permission`，不要在函数体里按固定账号或固定角色名放行。
3. **查询参数写 `Annotated[..., Query(description="...")]`**，中文说明会进 `/docs`。
4. **筛选条件多的列表接口**把参数收成 `@dataclass` 再用 `Depends` 转换（见 `api/v1/items.py` 的 `ItemFilters`），
   分页统一用 `schemas/common.py` 的 `Page` 容器，每页上限 200。
5. **注释只写"为什么"**，反直觉的取舍、绕开的坑、口径定义必须留一句。
