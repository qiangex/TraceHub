# TraceHub 发布流程（完整参考）

日常发布只需要按[发布快速上手](release-quickstart.md)操作；第一次配置 GitHub Actions、分支和 Ruleset 请看[首次配置 GitHub 发布](github-release-setup.md)。本文是完整参考，用来解释发布链路、自动检查、生产更新、回滚和失败处理。遇到具体操作时，优先回到对应的快速上手或运维章节。

## 发布链路和操作边界

```text
dev 修改、提交、推送                         人工
        ↓
CI：Backend checks / Frontend checks          GitHub Actions 自动
        ↓
创建 dev → main Pull Request                 人工
        ↓
检查并合并 Pull Request                       人工
        ↓
从 main 创建并推送 vMAJOR.MINOR.PATCH 标签   人工
        ↓
Release workflow 再次运行完整 CI             GitHub Actions 自动
        ↓
检查版本号并创建 GitHub Release              GitHub Actions 自动
        ↓
备份、切换标签、启动生产环境                  人工
```

GitHub Release 是源码版本记录，不是生产部署。当前 workflow 不会自动修改生产服务器，也不会构建或推送 Docker 镜像。生产环境继续按照[开发与运维指南](guide.md#生产部署与运维)使用 Docker Compose，由维护者执行备份、切换版本、启动和健康检查；数据库迁移由 API 启动时自动执行。

## Workflow 做什么

### CI workflow

`.github/workflows/ci.yml` 在以下事件触发：

- Pull Request；
- 推送 `dev`；
- 推送 `main`；
- 被 Release workflow 通过 `workflow_call` 调用。

CI 包含两个必需 Job：

| Job | 检查内容 |
| --- | --- |
| `Backend checks` | 启动一次性的 PostgreSQL 16 + pgvector，安装后端依赖，执行结构检查、Ruff、Alembic 初始化迁移和后端测试 |
| `Frontend checks` | 安装前端依赖，执行离线图标检查、类型检查、测试构建、Lint，安装 Chromium 并运行 Playwright E2E |

CI 使用临时服务容器和测试数据库，不连接开发库或生产库。前端 E2E 失败时，workflow 会上传 `playwright-results` artifact，应该从失败 Job 中下载截图、报告或 trace 排查。

### Release workflow

`.github/workflows/release.yml` 响应匹配 `v*.*.*` 的标签推送，例如 `v0.1.1`；随后还会严格检查是否为数字版本。它按以下顺序执行：

1. 通过 `workflow_call` 再次运行完整 CI；
2. 检查标签严格符合 `vMAJOR.MINOR.PATCH`；
3. 检查标签版本是否与三个项目版本声明一致；
4. 使用 `gh release create --verify-tag --generate-notes` 创建同名 GitHub Release。

Release workflow 的 `publish` Job 需要 `contents: write`。仓库的 Actions 设置和 workflow 文件中的权限必须同时允许写入；首次配置见[首次配置手册](github-release-setup.md#3-检查-release-的写权限)。不要手动提前创建同名 Release。

## 分支、版本和标签规则

| 对象 | 用途和规则 |
| --- | --- |
| `dev` | 日常开发和集成。代码、迁移和版本号先在这里提交并通过 CI。 |
| `main` | 稳定分支。后续版本通过 `dev → main` Pull Request 更新。Ruleset 要求 Pull Request 和两个状态检查通过，并禁止删除和强制推送。 |
| `vMAJOR.MINOR.PATCH` | 正式版本标签，必须从已经同步到远程的 `main` 提交创建。已经推送的标签不能移动、删除或复用。 |

每个版本必须同时修改下面三个文件，并且版本号完全一致：

```text
backend/pyproject.toml
backend/app/__init__.py
frontend/package.json
```

修改 `backend/pyproject.toml` 后，还必须在 `backend` 目录运行 `uv lock`，提交生成的 `backend/uv.lock`。该文件不能手动修改；如果只改项目版本而没有更新锁文件，CI 的 `uv sync --locked` 会失败。

例如三个声明都写 `0.1.1`，Git 标签写 `v0.1.1`。Release workflow 会再次检查这三个值；不一致或锁文件未同步时不会创建 Release。版本提交需要使用项目的 Conventional Commits 工具，避免出现 `git commit message must match the Conventional Commits standard`。

本地未提交的文件不会进入 GitHub Actions。只有被明确暂存、提交并推送到 `dev`，再合并到 `main` 的内容，才会成为发布候选代码。因此发布前不要使用 `git add .` 把开发中的文件误加入提交。

## 标准发布顺序

日常执行命令和每一步的通过标准见[发布快速上手](release-quickstart.md)。这里保留顺序总览，方便查阅：

1. 在 `dev` 修改代码和三个版本声明，更新 `backend/uv.lock`，检查工作区并创建规范提交。
2. 推送 `dev`，等待 `Backend checks` 和 `Frontend checks` 通过。
3. 创建 `dev → main` Pull Request，确认 **base** 是 `main`、**compare** 是 `dev`。
4. 等待 Pull Request 检查通过，审查文件和迁移后人工合并。
5. 本地同步最新 `main`，确认三个版本声明和 `backend/uv.lock` 一致，从该提交创建新的版本标签并推送。
6. 在 **Actions → Release** 中等待 `Verify release` 和 `Create GitHub Release` 成功，在 **Releases** 页面确认版本记录。
7. 如果要上线生产，按[开发与运维：更新与备份](guide.md#更新与备份)备份、切换标签、启动并完成健康检查；API 启动时会自动执行数据库迁移。

首次建立 `main` 时，如果它直接从 CI 已通过的最新 `dev` 创建，两条分支没有差异，不需要创建空的 Pull Request。后续版本都应使用 `dev → main` Pull Request。

## 生产更新

GitHub Release 创建完成后，生产更新仍由维护者手动完成。日常部署时直接按[开发与运维：更新与备份](guide.md#更新与备份)执行；本节补充切换正式标签和回滚时需要的细节：

1. 在生产服务器备份 PostgreSQL、上传目录和 `.env`，并安排停写窗口；
2. 获取目标标签并切换到它，例如 `v0.1.1`：

   ```bash
   # 获取远程标签，确保部署使用最新标签引用
   git fetch --tags origin

   # 切换到目标 Release 标签；此时会处于 detached HEAD
   git switch --detach v0.1.1

   # 确认当前提交正好对应目标标签
   git describe --tags --exact-match HEAD
   ```

   `git describe` 应输出目标标签。`detached HEAD` 是按正式标签部署时的预期状态。
3. 按[生产部署与运维](guide.md#生产部署与运维)构建并启动 Compose。API 开始监听前会自动执行 `alembic upgrade head`，已应用的迁移不会重放。标准更新顺序如下：

   ```bash
   # 构建生产环境镜像或服务
   docker compose build

   # 启动更新后的 Compose 服务；API 开始监听前会自动执行数据库迁移
   docker compose up -d
   ```

4. 检查 `/health`、登录、关键业务页面和附件访问；
5. 健康检查通过后恢复定时任务和正常写入。

生产服务器应使用已经发布的标签，不要直接使用 `dev` 或 `main` 的最新提交。Release 不保存生产环境密钥，也不会替代生产服务器上的备份；数据库迁移由新版本 API 启动时自动执行。

## 回滚

应用代码可以切回上一个 Release 标签，再按生产更新流程重建和启动。数据库迁移要单独评估：如果新版本已经执行不可逆迁移，不能只回退应用代码，应在停写窗口恢复对应的数据库、上传目录和 `.env` 备份，避免 API 代码与数据库结构不一致。

## 失败处理

| 现象 | 处理方式 |
| --- | --- |
| 提交校验提示 Conventional Commits 错误 | 在 `frontend` 运行 `corepack pnpm commit:zh` 创建规范提交，再运行 `corepack pnpm sa git-commit-verify`。校验命令不会替你创建提交。 |
| `Backend checks` 或 `Frontend checks` 失败 | 打开失败 Job 的具体步骤；前端 E2E 下载 `playwright-results`。修复后重新推送 `dev`，不要给失败提交打正式标签。 |
| Pull Request 不能合并 | 检查两个 Job 是否通过、规则集是否要求了不存在的检查，以及 Pull Request 的 **base/compare** 是否填反。 |
| Ruleset 找不到状态检查 | 先让 `dev` 或 Pull Request 的 CI 成功运行一次，再刷新规则页面；选择 Job 名称 `Backend checks` 和 `Frontend checks`，不要选择 workflow 名称 `CI`。 |
| Release 没有创建 | 查看 **Actions → Release** 的失败步骤，检查标签格式、三个版本声明、`backend/uv.lock` 和 `contents: write` 权限。 |
| 报 `Resource not accessible by integration` | 检查 **Settings → Actions → General → Workflow permissions** 是否允许 **Read and write permissions**；若被组织锁定，请管理员调整。 |
| 标签已经存在或指向错误提交 | 不要删除、移动或复用正式标签。修复代码、递增补丁版本并使用新的标签。 |
| 本地有未提交代码 | CI 只检查已经推送的提交。先判断文件是否属于本次版本，逐个暂存或单独 stash，避免使用 `git add .`。 |
| 生产更新失败 | 保留日志和失败现场，停止继续写入，按运维指南恢复同一停写窗口的数据库、上传目录和 `.env` 备份。 |
