# TraceHub

一个能搜的「需求 + 整改问题」台账。各项目的需求和日常整改问题集中记录，
支持按项目、负责人、状态和时间检索，并提供 AI 辅助、资料证据链和人天工时统计。

## 功能概览

| 域 | 能力 |
| --- | --- |
| 记录 | 快速录入、台账筛选、跟进时间线、字段审计、批量修改、XLSX 导出和回收站 |
| 视图 | 今日行动、项目管理、记录看板、提醒和自然语言检索 |
| AI | 一句话生成草稿、相似查重、讨论总结和自动周报；没有模型时规则能力仍可用 |
| 资料库 | 上传、V1/V2 版本、预览、OCR、混合检索；记录固定引用具体资料版本 |
| 导入 | 从资料版本批量创建任务，持久化草稿，人工确认后入库，可顺手写报工 |
| 工时 | 人天精度 0.5；估点与实际报工分开，支持项目汇总和 XLSX 导出 |
| 系统管理 | 部门、成员、角色、菜单、标签，以及 AI 模型配置与调用记录 |

## 文档

- [设计说明](docs/design.md) —— 产品边界、核心模型、页面和关键约束
- [资料库设计](docs/library.md) —— 版本、导入、OCR、检索、队列和备份
- [开发规范](docs/code-standards.md) —— 目录结构、分层、命名、页面流程和检查清单
- [后端说明](backend/README.md) —— 接口、配置和后端启动细节
- [前端说明](frontend/README.md) —— 底座规则、依赖和前端启动细节

## 技术栈

| 层 | 选型 |
| --- | --- |
| 后端 | Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic |
| 数据库 | PostgreSQL 16 + pgvector |
| 资料处理 | 独立 `library-worker`：LibreOffice、OCRmyPDF + Tesseract、fastembed |
| 前端 | Vue 3 + TypeScript + Vite + Naive UI + UnoCSS，基于 SoybeanAdmin v2.3.0 |
| 包管理 | 后端 uv，前端 pnpm 12 |

技术决策见 [设计说明](docs/design.md)，代码结构见 [开发规范](docs/code-standards.md)。

## 快速启动

前置：Docker、Python 3.12+、uv、Node.js。首次准备：

```bash
make setup
```

日常开发分别开三个终端：

```bash
make db
make api
make web
```

后端 <http://127.0.0.1:18080>，接口文档 <http://127.0.0.1:18080/docs>，
健康检查 <http://127.0.0.1:18080/health>；前端 <http://localhost:9527>。

默认开发账号为 `admin` / `admin123`。生产环境拒绝使用该默认密码启动，首次部署步骤见下文。
需要独立运行资料处理时再启动 `make library-worker`。

`make help` 列出全部命令。`make db-reset` 会清空数据库 schema，上传文件保留；
不用 make 的详细命令见 [后端说明](backend/README.md) 和 [前端说明](frontend/README.md)。

## 生产部署

前端另行静态托管，仓库的 Compose 只启动 PostgreSQL、API 和资料 Worker：

```bash
cp .env.example .env
# 在 .env 中至少修改：ENVIRONMENT=production、POSTGRES_PASSWORD、SECRET_KEY、CORS_ORIGINS
# SECRET_KEY 至少 32 位随机值；POSTGRES_PASSWORD 至少 12 位且不能是常见弱口令
openssl rand -hex 32     # 填入 .env 的 SECRET_KEY
openssl rand -base64 24  # 填入 .env 的 POSTGRES_PASSWORD
docker compose up -d postgres

# 首次部署：先执行迁移，再预置管理员密码（生产启动会拒绝 admin123）
docker compose --profile app run --rm --no-deps api alembic upgrade head
docker compose --profile app run --rm --no-deps api \
  python -c "from getpass import getpass; from app.core.security import hash_password; print(hash_password(getpass('新密码: ')))"

# 把上一步输出的哈希写入下方 HASH，再执行（自定义过数据库名/用户时同步替换）
HASH='$2b$12$...'
docker compose exec -T postgres psql -U tracehub -d tracehub \
  -v hash="$HASH" -c "UPDATE sys_user SET hashed_password = :'hash' WHERE username = 'admin';"

docker compose --profile app up -d
```

数据库和附件分别在具名卷 `tracehub-postgres-data`、`tracehub-uploads` 中，
`docker compose down` 不会删除。不要执行 `down -v`，除非明确要清空数据。
API 容器只有在数据库可连接且管理员已不是默认密码时才会通过启动检查。

## 运行时配置

配置统一放在仓库根目录 `.env`，本地后端和 Docker Compose 共用：

| 配置 | 作用 |
| --- | --- |
| `ENVIRONMENT` | `development / test / production`；生产会拒绝默认密钥、弱数据库口令和默认管理员密码 |
| `SECRET_KEY` | JWT 签名与 AI Key 派生密钥；生产必须使用至少 32 位的随机值 |
| `POSTGRES_PASSWORD` | Compose 数据库口令；生产必须至少 12 位且非弱口令 |
| `CORS_ORIGINS` | 允许访问 API 的前端来源，逗号分隔 |
| `LOGIN_MAX_ATTEMPTS` | 同一账号在窗口内的登录失败上限 |
| `LOGIN_IP_MAX_ATTEMPTS` | 同一来源 IP 在窗口内的登录失败上限 |
| `LOGIN_WINDOW_SECONDS` | 登录失败计数的滑动窗口秒数 |
| `TRUSTED_PROXY_IPS` | 可信反向代理的直连地址，逗号分隔；只对这些来源采信 `X-Forwarded-For` |
| `AI_CONFIG_ENCRYPTION_KEY` | 模型 API Key 的加密密钥；留空时从 `SECRET_KEY` 派生 |
| `LIBRARY_INLINE_PROCESSING` | 开发默认 `true`，在 API 请求内处理；Docker 生产默认 `false`，由 Worker 消费 |
| `LIBRARY_EMBEDDING_CACHE_DIR` | 本地向量模型缓存目录；留空使用 fastembed 默认位置 |

Compose 固定使用 `POSTGRES_*` 构造连接串，口令不需要手工编码。本地后端直连外部数据库时
可以设置 `DATABASE_URL`，需要自行 URL 编码，且它优先于 `POSTGRES_*`；Compose 接外部库
请用 override 覆盖 `POSTGRES_HOST` / `POSTGRES_PORT` 等参数。`TRUSTED_PROXY_IPS` 只填写
反向代理的直连地址，不要填写客户端网段或 `X-Forwarded-For` 里的任意地址。

登录失败计数保存在 API 进程内存中，账号和 IP 两个维度分别计数。当前方案适用于单实例部署；
多副本部署时需要在网关做共享限流，或接入 Redis 等共享存储，否则每个副本会独立计数。

资料库的格式白名单、相似度阈值、OCR 语言、转换超时和向量模型在
`backend/app/core/library_policy.py` 维护。AI 模型连接、超时和调用日志策略在
「系统管理 → AI 能力 → 模型配置」中维护。

## 常用命令

```bash
make test && make lint

# 命令行生成周报，交给 cron 或其他调度器执行
cd backend && uv run python -m app.weekly_report --days 7
cd backend && uv run python -m app.weekly_report --days 30 --out /tmp/report.md
```

开发规则以 [开发规范](docs/code-standards.md) 为准，提交前按其中的检查清单执行。
