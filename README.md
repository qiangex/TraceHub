# TraceHub

TraceHub 是面向研发与运维的追溯平台，当前以「需求 + 整改问题」台账为核心，
提供资料证据链、AI 辅助和人天工时统计。产品定位为单组织、单实例的桌面 Web。

## 功能概览

| 模块 | 能力 |
| --- | --- |
| 台账记录 | 快速录入、筛选、跟进时间线、字段审计、批量修改、XLSX 导出和回收站 |
| 工作视图 | 今日行动、项目管理、记录看板、提醒和自然语言检索 |
| 资料与证据 | 上传、V1/V2 版本、预览、OCR、混合检索；记录固定引用具体资料版本 |
| 资料导入 | 从资料版本批量创建任务，持久化草稿，人工确认后入库，可同时报工 |
| AI 辅助 | 生成草稿、相似查重、讨论总结和自动周报；未配置模型时保留规则能力 |
| 工时与周报 | 人天精度 0.5；估点与实际报工分开，支持项目汇总、导出和命令行周报 |
| 系统管理 | 部门、成员、角色、菜单、标签，以及 AI 模型配置和调用记录 |

## 技术栈

| 层 | 选型 |
| --- | --- |
| 后端 | Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic |
| 数据库 | PostgreSQL 16 + pgvector |
| 资料处理 | 独立 `doc-worker`：LibreOffice、OCRmyPDF + Tesseract、fastembed |
| 前端 | Vue 3 + TypeScript + Vite + Naive UI + UnoCSS，基于 SoybeanAdmin v2.3.0 |
| 包管理 | 后端 uv，前端 pnpm 12.10.1 |

## 快速开始

前置：Docker、Python 3.12+、uv、Node.js 20.19+。

```bash
cp .env.example .env
# 本地开发：把 ENVIRONMENT 改为 development，SECRET_KEY 用示例值，
# POSTGRES_PASSWORD 改为 tracehub，LIBRARY_INLINE_PROCESSING 改为 true
make setup

# 日常开发分别启动
make db-start  # 只启动 PostgreSQL
make api       # 启动后端
make web       # 启动前端
```

启动后访问 <http://localhost:9527>。服务地址、默认账号和完整命令见
[docs/development.md](docs/development.md#日常启动)；独立资料 Worker 见
[docs/operations.md](docs/operations.md#资料-worker)。

`make db-start` 只启动数据库，不会启动 API、前端或资料 Worker。

想用 Docker 跑整套服务（含前端站点）：

```bash
docker compose --profile web up -d --build   # 站点 http://127.0.0.1:18081
```

`--profile backend` 只起后端，前端交给宿主机 Nginx。部署细节见
[docs/operations.md](docs/operations.md#部署结构)。

## 文档导航

| 文档 | 负责内容 |
| --- | --- |
| [docs/development.md](docs/development.md) | 本地开发、常用命令、迁移、测试和排障 |
| [docs/standards.md](docs/standards.md) | 编码约定、分层、命名和代码评审规则 |
| [docs/operations.md](docs/operations.md) | 生产部署、升级、备份恢复、巡检和故障处置 |
| [backend/README.md](backend/README.md) | 后端 API 域、权限、测试和后台任务 |
| [frontend/README.md](frontend/README.md) | 前端底座、路由、请求层、E2E 和构建 |
