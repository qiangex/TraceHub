# TraceHub

一个能搜的「需求 + 整改问题」台账。

把各个项目的需求和日常沟通中需要整改的问题记到一个地方，随手能记、随时能查。后续在这个基础上长 AI 自动化和工具集成。

## 已经能用的

| 能力 | 说明 |
|---|---|
| 快速记录 | 顶部一个输入框，3 秒记一条；也可用完整表单指定类型 / 项目 / 负责人 / 截止日期 / 标签 |
| 记录台账 | 左侧筛选栏 + 右侧列表，关键词、项目、类型、状态、负责人、时间任意组合；快捷视图含「全部 / 我负责的 / 已超期 / 回收站」 |
| 批量操作 | 勾选多行后组合状态、项目、负责人、标签等修改，确认后一次提交 |
| 导出 CSV | 按当前筛选条件导出，UTF-8 BOM，Excel 直接打开不乱码，单次最多 5000 条 |
| 今日行动 | 今日聚焦、行动队列、项目风险雷达与团队流转趋势 |
| 提醒铃 | 顶部铃铛聚合超期、今日到期、即将到期、久未更新，可只看我的 |
| 项目看板 | 按状态分列，拖拽卡片即流转状态 |
| 台账检索 | 用一句话检索记录台账，例如「上周提的问题处理完了吗」；无大模型 Key 时用内置规则解析，回答只基于库内记录 |
| 周报汇总 | 近 7 / 14 / 30 天（可按项目）的新增、完成、超期、SVN 提交与报工，出草稿一键复制 |
| 工时统计 | 按人天报工（精度 0.5），可直接填写工作内容，也可选关联记录；默认统计本人，支持项目汇总和 CSV 导出 |
| 资料库 | 多文件上传、回收站、在线预览、V1/V2 版本管理、相似文件归并、OCR、中文关键词 + 语义检索；记录详情固定关联具体资料版本，新版本不会改变旧依据 |
| 资料导入 | 在「记录管理 → 导入任务」中从资料库批量选择具体版本，每份资料独立入队；解析进度、失败原因、持久化草稿和生成记录都保留在任务历史里，人工核对后再入库；支持规则 + 大模型两层解析，标题只取核心语义，内嵌图片随对应记录写成附件 |
| AI 辅助 | 一句话出草稿、标题查重、跟进记录总结；都不依赖大模型 Key（没有 Key 时走内置规则，接入后自动升级） |
| 模型管理 | 系统管理 → AI 能力下分模型配置、调用记录两个二级页面；统一接入外部 / 本地 / Magpie 的 OpenAI 兼容服务，维护全局唯一的默认与备用模型、自动降级、密钥掩码，以及调用次数、成功率、Token、耗时与失败审计 |
| 跟进与附件 | 每条记录一条时间线，追加沟通记录、粘贴截图、上传附件 |
| 代码仓库 | 一级菜单下分仓库接入、提交记录和同步状态三个二级页面；仓库接入时维护 SVN 地址与账号，在页面按 revision 手动拉取提交，提交信息里的 `TH-123` 回写台账时间线 |
| 外部接入 | 群机器人 / 邮件 / 脚本写入走 `/api/v1/integrations/*`（共享令牌鉴权）；外部工单按编号双向同步；日历订阅见下方配置 |
| 基础数据 | 项目、标签、成员、AI 能力接入状态 |

菜单按工作流分层（入口 → 记录管理 → 报表中心 → 代码仓库 → 系统管理），
页面骨架（工具条 + 可选标题 + 表单进弹窗）与布局约定见 [docs/design.md](docs/design.md)。

## 文档

- [设计说明](docs/design.md)
- [资料库设计](docs/library.md)
- [资料导入与工时设计](docs/import-and-worklog.md)
- [SVN 接入](docs/svn-integration.md)
- [技术选型](docs/tech-stack.md)
- [开发规范](docs/code-standards.md) —— 目录结构、分层规则、命名与格式、新增页面的步骤、已知的坑

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic |
| 数据库 | PostgreSQL 16 + pgvector（开发与生产同一套；容器编排见 `docker-compose.yml`） |
| 资料处理 | 独立 `library-worker`：LibreOffice、OCRmyPDF + Tesseract、fastembed + BGE-small-zh-v1.5 |
| 前端 | Vue 3 + Vite + TypeScript + Naive UI + UnoCSS（基于 [SoybeanAdmin](https://github.com/soybeanjs/soybean-admin) 底座） |
| 包管理 | 后端 uv，前端 pnpm 12 |

选型理由见 [docs/tech-stack.md](docs/tech-stack.md)。怎么组织代码见 [docs/code-standards.md](docs/code-standards.md)：
前端**不是自己搭的壳**，而是直接以 SoybeanAdmin 为底座，业务页面全部放在 `src/views/`；
分层沿用 `service / typings / store / router / layouts / components / hooks / views / theme`，
页面不直接发请求，接口类型只在 `typings/api` 定义，路由由目录结构自动生成（菜单图标与排序集中在
`build/plugins/router.ts`），页面私有组件放在 `views/<页面>/modules/`。

## 启动

仓库根目录有 `Makefile`，日常三条命令（库、后端、前端各占一个终端窗口）：

```bash
make db      # 起数据库并等到 healthy（PostgreSQL 16 + pgvector，宿主 55432）
make api     # 起后端 http://127.0.0.1:18080
make web     # 起前端 http://localhost:9527
make library-worker  # 可选：关掉内联处理后，单独消费资料转换 / OCR / 向量任务
```

首次准备跑一次 `make setup`（起库 + 装前后端依赖 + 建表 + 初始化部门/角色/账号 + 写入演示数据）。
初始化数据由基线迁移写入；`app.bootstrap` 仅在账号缺失时兜底，账号和角色之后都可在系统管理中动态调整。
`make help` 列出全部命令：

| 命令 | 作用 |
| --- | --- |
| `make setup` | 首次准备：起库 + 装依赖 + 建表 + 初始账号 + 演示数据 |
| `make db` / `make db-stop` | 起数据库并等到 healthy / 停数据库（数据保留在具名卷里） |
| `make api` / `make web` | 起后端 18080（带 `--reload`）/ 起前端 9527 |
| `make library-worker` | 起资料库 Worker；本地需要 LibreOffice、OCRmyPDF、Tesseract |
| `make migrate` / `make bootstrap` / `make seed` | 建表升级 / 创建初始账号 / 写入演示数据 |
| `make test` / `make lint` | 后端测试（PG 测试库 `tracehub_test`）/ 后端 ruff 检查 |

`make` 只是把官方命令包了一层，参数都写在 `Makefile` 里，`make -n <目标>` 能看到实际执行什么。
不想用 make，或者要自己调参数，照下面的手动命令来；**每段都标了在哪个目录跑**，别混着复制。

### 1. 数据库（在仓库根目录）

```bash
docker compose up -d postgres     # PostgreSQL 16 + pgvector，映射到宿主 55432
docker compose ps                 # 看状态，healthy 即可
```

起一次就常驻，重启电脑后再执行一遍这条命令即可。`docker compose stop postgres` 只是停容器，数据保留。

### 2. 后端（在 backend/）

首次准备，只做一次：

```bash
cd backend
cp .env.example .env              # 默认连 127.0.0.1:55432 上的 tracehub 库，一般不用改
uv sync                           # 安装依赖（Python 3.12+ 与 uv 需先装好）
uv run alembic upgrade head       # 建表并初始化部门、角色、账号、菜单
uv run python -m app.bootstrap    # 幂等兜底：初始化账号不存在时才创建
uv run python -m app.seed         # 可选：写入 4 条演示数据
```

日常启动，每次就这一条：

```bash
cd backend
uv run uvicorn app.main:app --reload --port 18080
```

接口文档 <http://127.0.0.1:18080/docs>，健康检查 <http://127.0.0.1:18080/health>。
基线内置 `admin` / `admin123` 和 `aqiang` 两个初始化账号，密码只保存 bcrypt 哈希。
`BOOTSTRAP_ADMIN_*` 仅用于初始化账号缺失时的兜底。默认密码仅供开发，**上线前务必在用户管理中修改**。

### 3. 前端（在 frontend/）

首次准备，只做一次：

```bash
cd frontend
npx -y pnpm@12.10.1 install       # 必须用项目声明的 pnpm 版本，pnpm 10 会装出错误的依赖图
```

日常启动，每次就这一条：

```bash
cd frontend
pnpm dev
```

打开 <http://localhost:9527>。开发期 Vite 已把 `/api` 代理到 `127.0.0.1:18080`，无需处理跨域。

### 生产部署（Docker，整栈一把起）

开发时用上面的第 1～3 步，走不到这里；这套是给服务器用的，库和 API 都在容器里跑，前端另有静态托管。
在仓库根目录执行：

```bash
cp .env.example .env                 # API 容器要求 SECRET_KEY / INGEST_TOKEN 必填
openssl rand -hex 32                 # 生成后填进 .env 的 SECRET_KEY
openssl rand -hex 16                 # 生成后填进 .env 的 INGEST_TOKEN
# 同时设置 BOOTSTRAP_ADMIN_USERNAME / BOOTSTRAP_ADMIN_PASSWORD，首次启动会创建首个账号
docker compose --profile app up -d   # 起 postgres + api + library-worker
```

数据落在具名卷 `tracehub-postgres-data`（库）与 `tracehub-uploads`（附件）里，`docker compose down` 不会丢；
只有显式 `down -v` 才会删除卷。

资料库 Worker 与 API 分开部署：API 只接收上传并把任务写入 PostgreSQL，Worker 负责 LibreOffice 转换、
OCR、文本分块、向量生成和版本识别。Worker 默认限制为 2 CPU / 2GB 内存、只保留 `no-new-privileges`，
并清空 Linux capabilities；可通过 `LIBRARY_WORKER_CPUS`、`LIBRARY_WORKER_MEMORY_LIMIT` 调整。

资料库支持 `.doc`、`.docx`、`.xls`、`.xlsx`、`.txt`、`.md`、`.markdown`、`.pdf`。
生产默认把 Office 转成 PDF，PDF 使用 PDF.js 预览，Excel 使用网格预览；扫描 PDF、Word / Excel 内嵌图片
会走 OCR。检索使用 PostgreSQL `pg_trgm` + pgvector 混合召回，默认只搜当前版本，台账检索可显式包含历史版本。
完整状态机、阈值、备份和降级说明见 [docs/library.md](docs/library.md)。

## 运行时与外部接入配置

都在 `backend/.env` 里。外部接入项不配也不影响台账本身；资料库配置可按部署规模调整：

| 配置 | 作用 |
|---|---|
| `INGEST_TOKEN` | 外部写入令牌。IM 机器人 / 邮件 / 脚本 / 外部工单推事件时放在请求头 `X-TraceHub-Token` 里 |
| `CALENDAR_TOKEN` | 日历订阅签名密钥。留空则订阅入口关闭；台账工具栏的「日历订阅」按钮会按当前用户签发专属只读地址，订阅结果遵循该用户的角色数据范围 |
| `TICKET_SYNC_URL` | 外部工单同步的回调地址。留空则只接收、不推送；配上之后本系统这边状态一变就 POST 过去（带 `TICKET_SYNC_TOKEN` 时会放在 `X-TraceHub-Token` 头里） |
| `AI_PROVIDER` / `AI_API_KEY` | 环境变量兜底模型。系统管理 → AI 能力 → 模型配置里可维护默认 / 备用模型；页面配置缺失或全部失败时才用它，留空则 AI 功能走内置规则 |
| `AI_CONFIG_ENCRYPTION_KEY` | 模型配置中 API Key 的加密密钥。留空时从 `SECRET_KEY` 派生；轮换该密钥前需先重新保存各模型配置的 Key |
| `AI_TOTAL_TIMEOUT_SECONDS` | 一次 AI 调用（默认→备用→环境变量整条降级链）的总时间预算，默认 `25` 秒，应小于前端请求超时（30 秒），避免后端在前端已超时后还在跑 |
| `AI_LOG_CAPTURE_BODIES` / `AI_LOG_BODY_MAX_CHARS` | 是否在调用记录中保存 Prompt 与上游响应正文，以及单条正文最大字符数。默认开启、保留 `100000` 字符；敏感环境可关闭 |
| `SVN_PASSWORD_ENCRYPTION_KEY` | SVN 密码的加密密钥。留空时从 `SECRET_KEY` 派生；轮换前需先重新保存各仓库的 SVN 密码 |
| `LIBRARY_INLINE_PROCESSING` | 本地开发默认 `true`，请求内直接处理；Docker 生产默认 `false`，由 `library-worker` 消费 |
| `LIBRARY_AUTO_MERGE_SCORE` / `LIBRARY_AUTO_MERGE_CONTENT_SCORE` | 自动版本归并的最低综合分和正文相似度；默认 `0.88 / 0.80` |
| `LIBRARY_CONFIRM_MERGE_SCORE` | 进入人工确认的最低相似度，默认 `0.72` |
| `LIBRARY_CONFIRM_NEAR_SCORE` / `LIBRARY_CONFIRM_NAME_SCORE` | 文件名几乎一致但正文改动较大时，进入人工确认的综合分 / 文件名分下限；默认 `0.60 / 0.90` |
| `LIBRARY_OCR_ENGINE` | OCR 适配器名称，当前支持 `tesseract` |
| `LIBRARY_EMBEDDING_MODEL` | 本地向量模型，默认 `BAAI/bge-small-zh-v1.5`，512 维 |
| `LIBRARY_SEARCH_SEMANTIC_MIN_SCORE` | 资料语义检索的最低余弦相似度，默认 `0.55`；低于下限的最近邻不会当作命中 |

外部工单同步约定：编号统一写成 `<系统>:<外部编号>`（`jira:PROJ-128`、`zentao:3412`），可以用界面上的
「外部编号」手工绑，也可以让外部系统推事件时自动绑。对接 Jira / 禅道 / 自研只需写一个报文适配器，
两边都只传最小字段，详见 [docs/design.md](docs/design.md) 第九节。

SVN 接入先在「代码仓库 → 仓库接入」中建立仓库，再到「仓库接入」或「同步状态」页按 revision
手动拉取。SVN 密码会加密保存，后续拉取无需重复输入；一次拉取会异步处理到当前 HEAD，
页面实时显示进度。完整步骤见
[docs/svn-integration.md](docs/svn-integration.md)。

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
cd backend && uv run python -m app.weekly_report --days 7 --push        # 生成后推到 DIGEST_WEBHOOK_URL
```

配置 `DIGEST_WEBHOOK_URL` 后可直接把摘要推到群机器人或内部网关；`DIGEST_WEBHOOK_FORMAT=markdown`
发送 `{"text": "..."}`，`json` 发送完整结构化报表。请求头带 `X-TraceHub-Token`（对应
`DIGEST_WEBHOOK_TOKEN`）。推送失败会返回非零退出码，cron 能据此告警；本地 Markdown 仍会照常生成。

写代码只用官方支持的写法：后端 `Annotated` 依赖注入、SQLAlchemy 2.0 `Mapped`/`select()`、Alembic 迁移（不用 `create_all`）；
前端 Vue 3 `<script setup>` + Composition API，并遵守底座 SoybeanAdmin 自带的目录约定与路由生成机制。
