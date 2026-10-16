# TraceHub

一个能搜的「需求 + 整改问题」台账。

把各个项目的需求和日常沟通中需要整改的问题记到一个地方，随手能记、随时能查。后续在这个基础上长 AI 自动化和工具集成。

## 已经能用的

| 能力 | 说明 |
|---|---|
| 快速记录 | 顶部一个输入框，3 秒记一条；也可用完整表单指定类型 / 项目 / 负责人 / 截止日期 / 标签 |
| 记录台账 | 左侧筛选栏 + 右侧列表，关键词、项目、类型、状态、负责人、时间任意组合；快捷视图含「全部 / 我负责的 / 已超期 / 回收站」 |
| 批量操作 | 勾选多行后批量改状态、改负责人、加标签、清空负责人 |
| 导出 CSV | 按当前筛选条件导出，UTF-8 BOM，Excel 直接打开不乱码，单次最多 5000 条 |
| 待办中心 | 未闭环 / 已超期 / 今日到期的分组首页 |
| 提醒铃 | 顶部铃铛聚合超期、今日到期、即将到期、久未更新，可只看我的 |
| 项目看板 | 按状态分列，拖拽卡片即流转状态 |
| 智能问答 | 用一句话检索，例如「上周提的问题处理完了吗」；无大模型 Key 时用内置规则解析，回答只基于库内记录 |
| 周报汇总 | 近 7 / 14 / 30 天（可按项目）的新增、完成、超期，出草稿一键复制 |
| AI 辅助 | 一句话出草稿、标题查重、跟进记录总结；都不依赖大模型 Key（没有 Key 时走内置规则，接入后自动升级） |
| 跟进与附件 | 每条记录一条时间线，追加沟通记录、粘贴截图、上传附件 |
| 外部接入 | 群机器人 / 邮件 / 脚本写入走 `/api/v1/integrations/*`（共享令牌鉴权）；提交信息里带 `TH-123` 自动回写时间线；外部工单按编号双向同步；日历订阅见下方配置 |
| 基础数据 | 项目、标签、成员、AI 能力接入状态 |

菜单分两级、命名统一四字，页面布局约定见 [docs/design.md](docs/design.md)。

## 文档

- [设计说明](docs/design.md)
- [技术选型](docs/tech-stack.md)
- [开发规范](docs/code-standards.md) —— 目录结构、分层规则、命名与格式、新增页面的步骤、已知的坑

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic |
| 数据库 | PostgreSQL 16 + pgvector（开发与生产同一套；容器编排见 `docker-compose.yml`） |
| 前端 | Vue 3 + Vite + TypeScript + Naive UI + UnoCSS（基于 [SoybeanAdmin](https://github.com/soybeanjs/soybean-admin) 底座） |
| 包管理 | 后端 uv，前端 pnpm 12 |

选型理由见 [docs/tech-stack.md](docs/tech-stack.md)。怎么组织代码见 [docs/code-standards.md](docs/code-standards.md)：
前端**不是自己搭的壳**，而是直接以 SoybeanAdmin 为底座，业务页面全部放在 `src/views/`；
分层沿用 `service / typings / store / router / layouts / components / hooks / views / theme`，
页面不直接发请求，接口类型只在 `typings/api` 定义，路由由目录结构自动生成（菜单图标与排序集中在
`build/plugins/router.ts`），页面私有组件放在 `views/<页面>/modules/`。

## 启动

### 后端

```bash
# 先起数据库（PostgreSQL 16 + pgvector，宿主端口 55432）
docker compose up -d postgres

cd backend
cp .env.example .env              # 按需修改，默认连 127.0.0.1:55432 的 tracehub 库
uv sync                           # 安装依赖
uv run alembic upgrade head       # 建表
uv run python -m app.seed         # 可选：写入演示数据
uv run uvicorn app.main:app --reload --port 18080
```

接口文档：<http://127.0.0.1:18080/docs>

默认账号：`admin` / `admin123`（**上线前务必修改**）。

### 前端

```bash
cd frontend
npx -y pnpm@12.10.1 install   # 必须用项目声明的 pnpm 版本，pnpm 10 会装出错误的依赖图
pnpm dev
```

打开 <http://localhost:9527>。开发期 Vite 已把 `/api` 代理到 `127.0.0.1:18080`，无需处理跨域。

### 生产（Docker）

```bash
cp .env.example .env                 # API 容器要求 SECRET_KEY / INGEST_TOKEN 必填
openssl rand -hex 32                 # 生成后填进 .env 的 SECRET_KEY
openssl rand -hex 16                 # 生成后填进 .env 的 INGEST_TOKEN
docker compose --profile app up -d   # 起 postgres + api
```

数据落在具名卷 `tracehub-postgres-data`（库）与 `tracehub-uploads`（附件）里，`docker compose down` 不会丢；
只有显式 `down -v` 才会删除卷。

## 外部接入怎么配

都在 `backend/.env` 里，不配也不影响台账本身的使用：

| 配置 | 作用 |
|---|---|
| `INGEST_TOKEN` | 外部写入令牌。IM 机器人 / 邮件 / 脚本 / 外部工单推事件时放在请求头 `X-TraceHub-Token` 里 |
| `CALENDAR_TOKEN` | 日历订阅的**只读**令牌。留空则订阅入口关闭；配好后订阅地址是 `/api/v1/calendar/items.ics?token=<CALENDAR_TOKEN>`，台账工具栏的「日历订阅」按钮会直接给地址 |
| `TICKET_SYNC_URL` | 外部工单同步的回调地址。留空则只接收、不推送；配上之后本系统这边状态一变就 POST 过去（带 `TICKET_SYNC_TOKEN` 时会放在 `X-TraceHub-Token` 头里） |
| `AI_PROVIDER` / `AI_API_KEY` | 大模型接入。留空时 AI 功能走内置规则，一样能用 |

外部工单同步约定：编号统一写成 `<系统>:<外部编号>`（`jira:PROJ-128`、`zentao:3412`），可以用界面上的
「外部编号」手工绑，也可以让外部系统推事件时自动绑。对接 Jira / 禅道 / 自研只需写一个报文适配器，
两边都只传最小字段，详见 [docs/design.md](docs/design.md) 第九节。

## 开发约定

```bash
cd backend && uv run pytest          # 后端测试
cd backend && uv run ruff check .    # 后端静态检查
cd frontend && pnpm typecheck        # 前端类型检查
cd frontend && pnpm build:test       # 前端构建
cd frontend && pnpm lint             # 前端风格检查（oxlint + eslint）
```

定时周报：命令行模块直接产出 Markdown，交给系统 cron 或 IM 机器人即可，不需要常驻调度进程。

```bash
cd backend && uv run python -m app.weekly_report --days 7               # 打印近 7 天周报
cd backend && uv run python -m app.weekly_report --days 30 --out /tmp/report.md
```

写代码只用官方支持的写法：后端 `Annotated` 依赖注入、SQLAlchemy 2.0 `Mapped`/`select()`、Alembic 迁移（不用 `create_all`）；
前端 Vue 3 `<script setup>` + Composition API，并遵守底座 SoybeanAdmin 自带的目录约定与路由生成机制。
