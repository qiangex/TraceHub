# TraceHub 开发与运维

- [先判断要做什么](#先判断要做什么)
- [本地开发](#本地开发) · [验证门禁](#验证门禁) · [浏览器检查](#浏览器检查)
- [生产部署与运维](#生产部署与运维) · [更新与备份](#更新与备份) · [故障处置](#故障处置)

编码约定见 [开发规范](standards.md)。分支合并与生产部署见[生产部署与运维](#生产部署与运维)和[更新与备份](#更新与备份)。下文的 Make 和 Compose 命令默认在仓库根目录执行；进入 `backend` 或 `frontend` 的命令会单独说明。

## 先判断要做什么

| 目标 | 从哪里开始 |
| --- | --- |
| 第一次在本地启动项目 | 阅读[本地开发](#本地开发)的“首次准备”，然后执行 `make setup` |
| 日常修改代码 | 执行[日常启动](#日常启动)，修改后按[验证门禁](#验证门禁)检查 |
| 修改数据库模型或迁移 | 先看[数据库迁移](#数据库迁移)，再执行后端测试和空库迁移验证 |
| 把 `dev` 的改动合并到 `main` | 先看[分支与合并](#分支与合并)，通过 `dev → main` Pull Request 合并 |
| 更新生产环境 | 阅读[更新与备份](#更新与备份)，用 `scripts/deploy.sh` 部署目标提交 |
| 处理生产故障 | 先看[故障处置](#故障处置)，需要回滚时看[回滚](#回滚) |

## 本地开发

### 首次准备

准备 Python 3.12+、[uv](https://docs.astral.sh/uv/)、Node.js 20.19+（建议使用 CI 同版本的 Node.js 22）和 `npx`，以及 PostgreSQL 16 上的专用开发库和账号。
开发库需要 `vector`（pgvector）和 `pg_trgm` 扩展，账号无权创建时由数据库管理员启用。还没有 PostgreSQL 实例时，可按本文[独立启动 PostgreSQL](#独立启动-postgresql)准备 PostgreSQL 16，再为本地开发创建专用库和账号。

首次配置前先确认根目录没有已有 `.env`。已有文件时编辑它，不要覆盖。新建开发配置时在仓库根目录执行：

```bash
# 仅当 .env 不存在时复制模板，避免覆盖已有配置
test -e .env || cp .env.example .env
```

编辑 `.env`，至少设置以下值，并把连接串替换为专用开发库地址：

```dotenv
# 本地开发模式，不能保留模板中的 production
ENVIRONMENT=development
# 仅供本地开发使用的密钥；生产环境必须换成随机密钥
SECRET_KEY=dev-only-secret-key-change-me-in-production
# 指向 PostgreSQL 开发库，格式为 postgresql+psycopg://用户:口令@主机:端口/库名
DATABASE_URL=postgresql+psycopg://tracehub:口令@主机:5432/tracehub
# 允许本地前端访问 API
CORS_ORIGINS=http://localhost:9527,http://127.0.0.1:9527
```

连接串中的口令特殊字符须做 URL 编码。`.env` 含有凭据，请妥善保管。

运行后端测试前，再在 `.env` 中增加独立的测试连接串。连接串末尾的库名是临时库名前缀，必须以 `_test` 结尾，且不能和 `DATABASE_URL` 使用同一个库名。无需预先创建这个 `_test` 库；pytest 会连接 PostgreSQL 的 `postgres` 维护库，并创建名为此前缀加随机后缀的临时库，测试结束后删除。测试账号因此需要连接 `postgres`、创建数据库，并在新建库中创建扩展的权限：

```dotenv
# 仅 make test 使用；测试夹具会在此库名前追加随机后缀创建临时库
TEST_DATABASE_URL=postgresql+psycopg://tracehub_test:口令@主机:5432/tracehub_test
```

在仓库根目录运行首次准备命令。`make setup` 会先安装后端和前端依赖，再对 `DATABASE_URL` 指向的开发库执行迁移；它不会替你创建 PostgreSQL 实例或数据库账号。

```bash
# 安装后端和前端依赖，并初始化 DATABASE_URL 指向的开发库
make setup
```

下面两条是独立的辅助命令，不需要在首次准备时接着运行：

```bash
# 只重装依赖，不执行数据库迁移
make install
```

```bash
# 查看 Makefile 提供的全部命令
make help
```

迁移完成后，默认开发账号为 `admin`，密码为 `tracehub!123`。

直接运行前端命令时，在 `frontend` 中先检查 pnpm 版本：

```bash
# 进入前端目录
cd frontend

# 确认 pnpm 与 package.json 声明的 12.10.1 一致
pnpm --version

# 返回仓库根目录
cd ..
```

如果当前终端没有对应版本，把下文命令中的 `pnpm` 换成 `npx -y pnpm@12.10.1`；不要混用其他 pnpm 主版本。

### 日常启动

在仓库根目录打开两个终端：一个运行后端，一个运行前端。两个服务都启动后，再打开前端地址。

终端一：

```bash
# 启动后端 API，修改 Python 文件后自动重载
make api
```

终端二：

```bash
# 启动前端开发服务器，默认监听 9527
make web
```

| 服务 | 地址 |
| --- | --- |
| 前端 | <http://localhost:9527> |
| API | <http://127.0.0.1:18080> |
| Swagger | <http://127.0.0.1:18080/docs> |
| 健康检查 | <http://127.0.0.1:18080/health> |

前端开发请求从 `/proxy-default` 经 Vite 转发到后端 `/api/v1`。
前端环境配置见 `frontend/` 下的 `.env`、`.env.test` 和 `.env.prod`，资料库处理策略见 `backend/app/core/library_policy.py`。

### 数据库迁移

`make migrate` 会迁移 `DATABASE_URL` 当前指向的数据库；它不会读取 `TEST_DATABASE_URL`。运行前先确认 `.env` 中的 `DATABASE_URL` 指向预期的开发库，切勿用它误操作测试库或生产库。查看当前 Alembic 版本时在仓库根目录执行：

```bash
# 进入后端目录
cd backend

# 查看 DATABASE_URL 指向数据库的 Alembic 当前版本
uv run alembic current

# 返回仓库根目录
cd ..
```

修改已经执行过的 `0001_initial_schema.py` 后，不要在已有业务数据的库上反复覆盖；应指向全新的空开发库运行 `make migrate`，验证表结构、扩展和默认数据。

`make reset-db` 会删除 `DATABASE_URL` 指向数据库 `public` schema 下的应用表（包括 `alembic_version`），保留 `vector` 和 `pg_trgm` 扩展，然后执行初始化迁移。目标库中的全部数据都会丢失，只能用于专用开发库。执行前先停止 API 和 Worker，避免运行中的进程在重建期间继续连接。默认需要输入数据库名确认；非交互执行时传入 `CONFIRM=<数据库名>`：

```bash
make reset-db
make reset-db CONFIRM=tracehub
```

执行账号需要拥有这些应用表。如果 `DATABASE_URL` 账号不是表所有者，可临时设置具有权限的 `DATABASE_ADMIN_URL`，它必须与 `DATABASE_URL` 指向同一个 PostgreSQL 实例。生产环境重建前还必须设置 `TRACEHUB_INITIAL_ADMIN_PASSWORD`，否则命令会在删除表之前拒绝执行。

### 后台任务与工具

本地资料任务默认由 API 内联处理。启用独立 Worker 时，确保 Worker 能访问同一个外部开发库。容器日志命令见[生产日常运维](#生产日常运维)。

下列命令在 `backend` 目录执行。先进入目录：

```bash
# 进入后端目录
cd backend
```

| 操作 | 命令 |
| --- | --- |
| 生成最近 7 天周报 | `uv run python -m app.weekly_report --days 7` |
| 导出 30 天周报 | `uv run python -m app.weekly_report --days 30 --out /tmp/report.md` |
| 导出指定项目的 JSON 周报 | `uv run python -m app.weekly_report --days 7 --project 1 --json` |
| 生成 JSON 和 Markdown 周期报表 | `uv run python -m app.workers.digest --days 7`，输出到 `data/reports/` |
| 内嵌 Markdown 本地图片 | `uv run python -m app.embed_images 原稿.md`，生成 `原稿.内嵌.md` |

报表可交给 cron 或 CI 调度。资料导入支持 `data:` 内嵌图片，文件大小须在 `MAX_UPLOAD_MB` 以内。
图片内嵌命令支持 `-o 输出.md` 指定文件，或 `--dry-run` 只统计。相对图片路径以原稿目录为准。

仍在 `backend` 目录时，只在专用开发库验证清理任务。先预览回收站命中数量：

```bash
# 在专用开发库中先预览将被清理的回收站记录
uv run python -m app.workers.ops_cleanup --dry-run
```

确认预览结果和目标数据库都正确后，才执行回收站清理：

```bash
# 确认预览结果后执行回收站清理
uv run python -m app.workers.ops_cleanup
```

AI 调用日志清理会删除已到期的调用正文，但保留审计记录和统计数据：

```bash
# 清理已到期的 AI 调用正文，保留审计记录和统计数据
uv run python -m app.workers.ai_log_cleanup
```

完成后返回仓库根目录：

```bash
# 返回仓库根目录
cd ..
```

生产执行方式见 [定时清理](#定时清理)。

### 验证门禁

交付前完整执行以下自动化检查，报告实际命令和结果。前端改动还要执行浏览器检查。

#### 自动化检查

显式设置 `TEST_DATABASE_URL`，使用开发或测试 PostgreSQL 实例上的专用账号。`.env.example` 中的测试连接串模板可按实际环境取消注释并修改。库名以 `_test` 结尾，且与 `DATABASE_URL` 的库名不同。
pytest 会追加随机后缀创建临时库，结束时删除。账号需要连接 `postgres` 维护库、创建数据库并启用 `vector` 和 `pg_trgm` 的权限。
pytest 使用 SQLAlchemy 元数据建表，改表结构后还要在空开发库验证 Alembic 初始化迁移。

```bash
# 运行后端测试；pytest 会使用 TEST_DATABASE_URL 创建临时测试库
make test

# 运行目录结构检查和后端 Ruff
make lint
```

以下命令在 `frontend` 目录执行。首次跑 E2E 前安装 Chromium：

```bash
# 进入前端目录
cd frontend

# 安装 Playwright Chromium 浏览器
pnpm exec playwright install chromium

# 返回仓库根目录
cd ..
```

安装命令结束后会返回仓库根目录。需要执行检查时，再进入 `frontend` 目录运行：

```bash
# 进入前端目录
cd frontend

# 检查离线图标产物是否与源码一致
pnpm icons:check

# 执行 TypeScript 类型检查
pnpm typecheck

# 构建测试环境前端包
pnpm build:test

# 执行前端 Lint；该命令可能自动修复文件
pnpm lint

# 运行使用 mock API 的 Chromium E2E
pnpm test:e2e

# 返回仓库根目录
cd ..
```

`make lint` 检查结构并运行后端 Ruff。前端 `pnpm lint` 会自动修复，单独格式化用 `pnpm fmt`；运行后请检查 `git diff`，确认自动修复没有改动不属于本次任务的文件。

E2E 默认使用 mock API。验证真实链路时，先在专用开发库运行 `make migrate`，用 `make api` 启动后端，再从前端目录运行：

```bash
# 进入前端目录
cd frontend

# 使用真实开发 API 运行 E2E；不要指向生产环境
pnpm test:e2e:real

# 返回仓库根目录
cd ..
```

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

应用使用 Docker Engine 和 Compose v2，连接外部 PostgreSQL。API 与 `doc-worker` 共享宿主机的上传目录。项目没有需要构建分发的客户端，也不创建 Git 标签或 GitHub Release：合并到 `main` 并通过 CI 后，由维护者把目标提交部署到生产。

### 分支与合并

| 对象 | 规则 |
| --- | --- |
| `dev` | 日常开发和集成。推送后 GitHub Actions 运行 `Backend checks` 和 `Frontend checks`。 |
| `main` | 稳定分支。只通过 `dev → main` Pull Request 更新；Ruleset 要求 Pull Request 和两个检查通过，禁止删除和强制推送。 |

- 创建 Pull Request 时确认 **base** 是 `main`、**compare** 是 `dev`，检查文件列表和迁移内容后合并；不要给失败提交合并。
- 生产只部署 `main` 上的提交，不部署 `dev`。这一点由 `scripts/deploy.sh` 强制校验：目标提交不在 `origin/main` 历史里时直接拒绝，应急排障才显式加 `--allow-any-commit`。
- 三个版本声明（`backend/pyproject.toml`、`backend/app/__init__.py`、`frontend/package.json`）仅作展示，不作为发布前提；修改 `backend/pyproject.toml` 的版本后仍需在 `backend` 执行 `uv lock`，否则 CI 的 `uv sync --locked` 会失败。

### 首次部署

1. 在 PostgreSQL 16 上准备专用库和账号，启用 `vector` 和 `pg_trgm`，授予应用账号在目标库的 `public` schema 建表的权限。
   没有现成实例时见 [独立启动 PostgreSQL](#独立启动-postgresql)。
2. 从 [`.env.example`](../.env.example) 创建 `.env`，已有文件直接编辑。执行下面的命令并填写实际值：

   ```bash
   # 复制生产配置模板；已有 .env 时不要覆盖它
   test -e .env || cp .env.example .env

   # 限制只有当前用户可以读写配置文件
   chmod 600 .env

   # 生成随机生产密钥，复制结果填入 .env 的 SECRET_KEY
   openssl rand -hex 32
   ```

   保留 `ENVIRONMENT=production`，配置 `DATABASE_URL`、`SECRET_KEY` 和站点的 `CORS_ORIGINS`。数据库地址须能从容器访问，连接串中的特殊字符须做 URL 编码。
3. 创建上传目录，赋予容器用户 `UID 10001` 写权限。自定义 `TRACEHUB_UPLOAD_DIR` 时，先在 `.env` 中填写同一路径，再替换下面命令中的目录。

   ```bash
   # 创建本地上传目录
   mkdir -p data/uploads

   # 将目录所有者设为容器内运行应用的 UID 10001
   sudo chown -R 10001:10001 data/uploads
   ```

#### 准备首次管理员密码

生产环境首次迁移必须设置管理员密码。编辑 `.env`，临时加入：

```bash
# TRACEHUB_INITIAL_ADMIN_PASSWORD=用于首次创建管理员的管理员密码
```

该管理员密码与开发环境使用相同规则，没有额外的长度或空白限制，也可以直接使用开发环境的管理员密码。
生产环境仍通过该变量指定首次管理员管理员密码；未设置该变量时，首次迁移会直接失败，不会创建可登录的管理员。
下一节的启动命令会让 API 容器先执行幂等迁移，首次迁移时用该值生成管理员密码。迁移完成后，从 `.env` 删除 `TRACEHUB_INITIAL_ADMIN_PASSWORD`。
如果数据库已经完成迁移，修改该变量不会由 Alembic 重放；后续请在系统管理中修改密码。

#### 启动服务

```bash
# 后续任一步失败时立即停止，避免把未就绪的服务误判为部署成功
set -e

# 构建并启动 API、资料 Worker 和 Web 前端
docker compose up -d --build

# 查看各服务状态和健康状态
docker compose ps

# 检查 API 健康端点；成功时返回健康状态
curl -fsS http://127.0.0.1:18080/health
```

前端默认以 HTTP 监听宿主机 `18081`；对公网提供服务时，应由 HTTPS 反向代理转发到该端口。API 的 `18080` 只绑定宿主机回环地址，不直接对公网开放。API `healthy` 后登录检查台账和附件预览。已有宿主机 Nginx 时见[前端托管](#前端托管)。

如果生产环境由宿主机 Nginx 托管前端，首次部署使用下面的命令，不启动 Compose 的 `web` 服务；随后还要按[前端托管](#前端托管)构建并发布静态文件：

```bash
# 构建或启动失败时立即停止
set -e

# 构建 API 和资料 Worker 镜像
docker compose build api doc-worker

# 启动 API 和资料 Worker
docker compose up -d api doc-worker
```

### 生产日常运维

| 操作 | 命令 |
| --- | --- |
| 查看状态 | `docker compose ps`：查看 API、Worker 和 Web 容器状态 |
| 跟踪日志 | `docker compose logs --tail=100 -f`：跟踪所有服务日志 |
| 查看资料 Worker 日志 | `docker compose logs --tail=100 doc-worker`：只看资料处理日志 |
| 停止服务 | `docker compose stop`：停止容器但保留容器和数据卷 |
| 启动已有容器或应用 `.env` 变更 | `docker compose up -d`：按当前配置启动服务 |
| 单独更新前端镜像 | `docker compose up -d --build --no-deps web`：只重建并重启 Web，不重启 API 和 Worker |

#### 定时清理

由宿主机定时任务在仓库根目录运行，保留天数见 [`.env.example`](../.env.example)。

```bash
# 由宿主机定时任务调用，清理已到期的运维档案
docker compose exec -T api python -m app.workers.ops_cleanup

# 清理已到期的 AI 调用正文
docker compose exec -T api python -m app.workers.ai_log_cleanup
```

AI 清理任务只删除到期调用正文，保留审计记录和统计数据。

### 更新与备份

生产更新由维护者在生产服务器执行。先在同一个停写窗口暂停写入定时任务，并备份 PostgreSQL、上传目录和 `.env`。部署使用脚本 `scripts/deploy.sh`：

```bash
# 确认在生产仓库根目录，且工作区没有本地修改
git status --short --branch

# 部署当前检出的提交（API、Worker、Web 全部服务）
scripts/deploy.sh

# 部署 main 的最新提交
git fetch origin main
scripts/deploy.sh origin/main

# 使用宿主机 Nginx 托管前端时，只部署后端
scripts/deploy.sh --services api doc-worker
```

脚本按以下顺序执行：

1. 确认 `.env` 存在、工作区干净；指定目标版本时先执行 `git checkout --detach <目标>`；
2. 校验当前提交在 `origin/main` 历史里（`git merge-base --is-ancestor HEAD origin/main`），不在就拒绝部署；只有显式加 `--allow-any-commit` 才会带上醒目警告继续，不要把它当常规参数；
3. 从 `.deploy-state` 读取上一次部署成功的提交；用 `TRACEHUB_IMAGE_TAG=<提交短哈希>` 构建并启动 `docker compose build`、`docker compose up -d`；
4. 逐个校验本次实际部署的服务：`api` 探 `/health`（端口取 `TRACEHUB_API_PORT`，默认 `18080`），`web` 探首页（`TRACEHUB_WEB_PORT`，默认 `18081`），`doc-worker` 查容器运行状态和重启次数，全部就绪后再观察一个稳定窗口（`API_STABILIZE_SECONDS`，默认 10 秒）确认没有崩溃重启，然后把当前提交写入 `.deploy-state`；
5. 构建、启动或校验失败时输出失败服务和日志，并自动检出上一次部署成功的提交重新构建启动。

只部署后端（`--services api doc-worker`）时不会校验 `web`；单独部署 `web` 时也不会因为 `api` 本来就在运行而误判成功。

API 启动前会自动执行幂等迁移，已应用的迁移不会重放。健康检查通过后恢复定时任务，检查 `/health`、登录、关键业务页面和附件访问。

使用宿主机 Nginx 托管前端时，脚本只更新 `api` 和 `doc-worker`；前端静态文件按[前端托管](#前端托管)重新构建并发布完整的 `frontend/dist`（包括 `file-viewer/`），不要启动 Compose 的 `web` 服务。

### 回滚

应用代码回滚使用 `scripts/deploy.sh <上一次部署的提交>`；脚本健康检查失败时也会自动检出 `.deploy-state` 记录的上一次成功提交重新构建启动。数据库迁移要单独评估：如果新版本已经执行不可逆迁移，不能只回退应用代码，应在停写窗口恢复同一窗口的数据库、上传目录和 `.env` 备份，避免 API 代码与数据库结构不一致。恢复时保留原 `.env` 中的密钥，启动后抽查记录和附件能否访问。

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
# 若启动或就绪检查失败，停止后续命令
set -e

# 在数据库主机启动 PostgreSQL 16 + pgvector 容器
docker run -d \
  --name tracehub-postgres \
  --restart unless-stopped \
  -e 'POSTGRES_PASSWORD=ADMIN_PASSWORD' \
  -p 10.0.0.10:5432:5432 \
  -v tracehub-postgres-data:/var/lib/postgresql/data \
  pgvector/pgvector:pg16

# 检查 PostgreSQL 是否已就绪；成功时返回 accepting connections
docker exec tracehub-postgres pg_isready -h 127.0.0.1 -U postgres -d postgres
```

如果尚未返回 `accepting connections`，等待片刻后重新运行检查命令。

保存管理员密码。重建容器时继续挂载 `tracehub-postgres-data` 数据卷。

#### 2. 创建数据库和应用账号

等 `pg_isready` 返回 `accepting connections` 后，用 SQL 客户端以 `postgres` 管理员连接 `postgres` 库。
将 `APP_PASSWORD` 换成应用账号的独立强密码。开启自动提交，逐条执行 SQL。

```sql
-- 创建应用数据库
CREATE DATABASE tracehub;
-- 创建应用账号；替换占位密码，并按 SQL 字符串规则处理其中的单引号
CREATE USER tracehub WITH PASSWORD 'APP_PASSWORD';
-- 允许应用账号连接目标数据库
GRANT CONNECT ON DATABASE tracehub TO tracehub;
```

仍用管理员账号，将连接切换到 `tracehub` 库，启用扩展并授权应用账号在 `public` schema 建表。

```sql
-- 在 tracehub 数据库启用向量扩展
CREATE EXTENSION IF NOT EXISTS vector;
-- 启用模糊搜索扩展
CREATE EXTENSION IF NOT EXISTS pg_trgm;
-- 允许应用账号在 public schema 建表和使用对象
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
# 下载 PostgreSQL 14 对应的 pgvector 镜像
docker pull pgvector/pgvector:0.8.2-pg14-trixie
```

```bash
# 任一步失败时立即停止，避免继续切换未就绪的数据库容器
set -e

# 停止旧数据库容器
docker stop postgres14

# 改名保留旧容器，便于必要时回退
docker rename postgres14 postgres14-before-pgvector

# 使用原数据卷启动带 pgvector 的兼容镜像
docker run -d \
  --name postgres14 \
  --volumes-from postgres14-before-pgvector \
  -p 127.0.0.1:5432:5432 \
  pgvector/pgvector:0.8.2-pg14-trixie

# 确认新容器中的数据库已经就绪
docker exec postgres14 pg_isready -h 127.0.0.1 -d postgres
```

`--volumes-from` 复用原容器的数据挂载，数据库账号和密码沿用原值。两个容器共用数据目录，只运行其中一个。示例端口供宿主机本机访问，有跨主机访问需求时按原部署配置端口和网络。

数据库就绪后，用管理员连接 TraceHub 的目标库。用下面的 SQL 检查 `vector` 和 `pg_trgm` 是否可用。`installed_version` 有值表示已在当前库启用。

```sql
-- 检查当前 PostgreSQL 安装了哪些扩展，以及它们在此实例中的可用版本
SELECT name, default_version, installed_version
FROM pg_available_extensions
WHERE name IN ('vector', 'pg_trgm');
```

目标库和应用账号尚未创建时，先执行[创建数据库和应用账号](#2-创建数据库和应用账号)中的建库和建用户 SQL。确认扩展可用后，在目标库执行扩展和授权语句。最后配置 `DATABASE_URL`，按[首次部署](#首次部署)启动 API，启动时会自动执行初始化迁移。

### 前端托管

Compose 自带前端容器，将 `/api/` 转发给 API。用宿主机 Nginx 托管时，执行 `docker compose up -d --build api doc-worker`，日常启动和应用 `.env` 变更用 `docker compose up -d api doc-worker`。

在有 Node.js 和[项目指定 pnpm](#首次准备)的构建机上，先按[更新与备份](#更新与备份)检出要部署的提交（与后端部署使用同一个提交），再从仓库根目录运行以下命令：

```bash
# 进入前端目录
cd frontend

# 按锁文件安装与发布版本匹配的依赖
pnpm install --frozen-lockfile

# 生成生产环境静态文件
pnpm build

# 返回仓库根目录
cd ..
```

将完整的 `frontend/dist/`（包括 `file-viewer/`）发布到 Nginx 站点的 `root` 目录。前端静态文件由维护者在构建机上生成并发布，CI 不产出构建产物。
在站点的 `server` 中添加以下路由。

```nginx
# 静态前端文件；支持 Vue Router history 路由刷新
location / {
    try_files $uri $uri/ /index.html;
}

# 将 API 请求转发到宿主机发布的回环端口
location /api/ {
    client_max_body_size 64m;
    proxy_pass http://127.0.0.1:18080;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

代理端口与 `TRACEHUB_API_PORT` 一致。按单次请求的文件总量加 multipart 开销设置上传上限。启用 HTTPS，将 API 实际收到的代理直连地址填入 `TRUSTED_PROXY_IPS`。
