# TraceHub 后端

FastAPI + Pydantic v2 + SQLAlchemy 2.0 + Alembic，数据库为 PostgreSQL 16 + pgvector。

本文负责后端 API 域、权限、数据访问、测试和后台任务边界。
本地环境和通用命令见 [development.md](../docs/development.md)，编码约定见
[standards.md](../docs/standards.md)，生产部署和运维见
[operations.md](../docs/operations.md)。

## 1. 启动

环境准备、启动顺序、服务地址和默认账号统一见
[development.md](../docs/development.md#日常启动)。后端入口是
`app/main.py`，本地使用 `make api` 启动。

## 2. 目录与分层

目录结构、分层规则、拆分方式和命名约定以
[standards.md](../docs/standards.md#2-项目结构) 为准。后端代码入口：

- `app/api/v1/`：按域聚合 HTTP 路由。
- `app/schemas/`、`app/services/`、`app/models/`：输入输出、业务规则和数据模型。
- `app/core/`、`app/db/`：配置、权限、数据范围、时间、存储和数据库基础设施。
- `app/workers/`：资料任务和周期报表；`alembic/versions/`：迁移；`tests/`：pytest。

## 3. API 域

所有业务接口都在 `/api/v1` 下，完整参数和响应以 Swagger 为准。

| 前缀 | 负责内容 |
| --- | --- |
| `/system/auth` | 登录、当前用户、退出 |
| `/system/users`、`/system/depts`、`/system/roles`、`/system/menus` | 成员、部门、角色和菜单 |
| `/ledger/items`、`/ledger/attachments` | 记录、看板、批量操作、导出、跟进和附件 |
| `/ledger/projects`、`/ledger/tags`、`/ledger/reminders` | 项目、标签和提醒 |
| `/ledger/worklogs` | 人天报工、汇总和导出 |
| `/library/documents`、`/library/versions`、`/library/uploads`、`/library/links` | 资料、版本、上传、预览和证据关联 |
| `/library/import-tasks` | 资料导入任务 |
| `/ops/units`、`/ops/servers`、`/ops/deployments`、`/ops/databases` | 运维档案单位、服务器、程序部署和数据库 |
| `/ops/attachments` | 单位附件的上传、预览、下载、删除和恢复 |
| `/ops/delete-requests`、`/ops/purge-records` | 删除审批和彻底删除凭证 |
| `/ai` | 模型配置、调用记录、解析、问答、查重和周报 |

接口约定：

- HTTP 状态码即结果，响应体直接是数据，不包 `{code, data}`。
- 错误使用 FastAPI `{"detail": "中文文案"}`。
- 列表分页统一使用 `Page`，每页上限 200。
- `/system/auth/login` 是唯一公开的业务接口；`/health` 不鉴权，其他业务接口需要 Bearer Token。

## 4. 认证与权限

- 登录成功后签发 HS256 JWT；退出登录会递增用户令牌版本，使旧令牌立即失效。
- 页面接口校验菜单授权，写接口校验按钮权限，权限码集中在
  `app/core/permissions.py`。
- 记录、项目、工时、资料、统计和提醒查询必须经过
  `app/core/data_scope.py`，不能只做菜单鉴权。
- 角色授权在保存和编辑时都要复核操作者自身的权限与数据范围。
- 生产启动会校验 `SECRET_KEY` 和数据库口令；内置管理员密码开发与生产使用同一个默认值，
  首次登录后按内网安全要求修改。

### 运维档案安全边界

- 服务器和数据库密码必须加密入库，只以掩码展示；查看明文需要
  `ops:secret:view` 并写入审计，列表、详情、日志、导出和删除凭证不得出现明文。
- 变更记录保留字段级旧值和新值；密码只记录“已修改”。彻底删除时业务数据和
  变更记录一起删除。
- 锁定只禁止删除，不禁止修改。锁定单位只能通过删除申请进入回收站；
  待审批期间冻结编辑和附件操作，管理员强制解锁必须填写原因。
- 删除审批和彻底删除默认只授予系统管理员。删除凭证永久保留，但不得包含密码、
  服务器地址、业务明细、附件名或字段变更前后值。

## 5. 数据库与迁移

表结构只通过 Alembic 变更，业务代码禁止使用 `create_all`。

- 连接串由 `alembic/env.py` 从应用配置读取，并导入 `app.models` 收集元数据。
- 当前 `0001_initial_schema.py` 是初始化迁移，包含完整表结构、默认数据和
  `vector`、`pg_trgm` 扩展。
- 可重建阶段优先直接修改 `0001`，改完用 `make db-reset` 在开发库验证。
- 进入不可重建阶段后，迁移从 `0002` 开始追加，不再修改已执行的历史迁移。
- 迁移只按 PostgreSQL 方言生成和验证。

迁移命令和开发库重建步骤见 [development.md](../docs/development.md#数据库迁移)。

## 6. 测试

- 完整验证命令见 [development.md](../docs/development.md#验证门禁)。
- 测试使用真实 PostgreSQL 的独立库 `tracehub_test`，不存在时自动创建。
- 每个用例开始前清空测试表，不会影响开发库 `tracehub`。
- 换库时设置 `TEST_DATABASE_URL`。
- 测试库通过 SQLAlchemy 元数据重建 schema，不执行 Alembic；迁移仍需在真实
  PostgreSQL 上单独验证。
- `tests/test_api_contract.py` 双向校验前端 service 与后端 OpenAPI。
- `tests/test_query_budget.py` 约束列表查询的 SQL 数量，避免 N+1。

## 7. 后台任务

- 本地默认 `LIBRARY_INLINE_PROCESSING=true`，API 内联处理资料任务。
- 生产由 `doc-worker` 消费转换、OCR、向量化和导入任务。
- Worker 领取、租约、重试和导入规则以实现和相关测试为准。
- 周报命令见 [development.md](../docs/development.md#后台任务)；
  独立 Worker 通过 Docker Compose 运行，见
  [operations.md](../docs/operations.md#资料-worker)。

## 8. 修改后端

新增接口时按 [standards.md](../docs/standards.md#6-新增模块) 的顺序完成
model、schema、service、route、权限、迁移和测试。

提交前确认：

- 路由只做 HTTP 解析、依赖和状态码。
- 业务规则、事务和权限在 service 层闭环。
- API 路径和前端 `service` 同步，契约测试通过。
- 新表、字段、索引和默认数据都有对应迁移或种子更新。

## 9. 排障

本地排障统一见 [development.md](../docs/development.md#本地排障)；
生产故障和恢复流程见 [operations.md](../docs/operations.md#故障处置)。
