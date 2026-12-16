# TraceHub 发布流程

第一次配置 GitHub 发布流程请先阅读[首次配置手册](github-release-setup.md)。

本项目的 GitHub 发布流程负责验证代码、创建版本记录和生成 GitHub Release，不负责生产部署，也不构建或推送 Docker 镜像。生产环境继续按照 [开发与运维指南](guide.md#生产部署与运维) 使用 Docker Compose，由维护者在生产服务器执行备份、迁移和启动。

## 流程组成

`.github/workflows/ci.yml` 在 Pull Request 以及 `dev`、`main` 分支推送时执行：

- 后端结构检查、Ruff、空数据库 Alembic 初始化迁移和 PostgreSQL 测试；
- 前端离线图标检查、类型检查、测试构建、Lint 和 Chromium E2E；
- 失败时保留 Playwright 测试产物，便于定位问题。

`.github/workflows/release.yml` 在推送 `vMAJOR.MINOR.PATCH` 格式的标签时执行全部 CI。检查通过后，GitHub 自动创建同名 Release 并生成变更说明。

CI 使用一次性 PostgreSQL 16 + pgvector 服务容器。测试连接只用于 CI，测试夹具会创建带随机后缀的临时数据库，运行结束后删除。CI 不连接开发库或生产库。

## 发布前准备

1. 确认当前工作区和分支。发布标签只能来自已经推送到 GitHub 的稳定分支提交；本地未提交文件不会进入 CI，也不会进入标签。首次配置请按[首次配置手册](github-release-setup.md#先判断你现在从哪一步开始)检查工作区，避免把开发中的文件误加入提交。
2. 确认目标稳定分支。首次发布时，如果 `main` 还不存在，先从 CI 已通过的最新 `dev` 创建 `main`；此时两条分支指向同一提交，不需要创建空的 `dev → main` Pull Request。后续版本先推送 `dev`，再通过 Pull Request 合并到 `main`。
3. 更新后端和前端的版本号。当前版本分别位于 `backend/pyproject.toml`、`backend/app/__init__.py` 和 `frontend/package.json`，三处必须保持一致。版本提交先走 `dev` 的 CI，再合并到 `main`。
4. 在本地按 [验证门禁](guide.md#验证门禁) 执行检查。GitHub CI 还会在标签对应的提交上再次执行完整检查。
5. 从最新 `main` 创建并推送带注释的版本标签。以首个版本为例：

   ```bash
   git checkout main
   git pull --ff-only origin main
   git tag -a v0.1.0 -m "release: v0.1.0"
   git push origin v0.1.0
   ```

创建标签前，先运行 `git tag --list 'v0.1.0'`，确认同名标签不存在，再用 `git rev-parse main` 和 `git rev-parse 'v0.1.0^{commit}'` 确认标签指向 `main` 当前提交。推送标签后，GitHub Actions 会重新执行 CI。所有检查通过后，在仓库的 Releases 页面查看自动生成的 Release notes。不要手动提前创建同名 Release。
发布流程还会检查标签版本是否同时匹配后端 `pyproject.toml`、后端运行时版本和前端 `package.json`；不一致时不会创建 Release。

## 首次配置后的日常发布顺序

以后每个版本都按以下顺序操作：

1. 在 `dev` 完成代码和三处版本号修改，使用项目的 Conventional Commits 工具提交。
2. 推送 `dev`，在 **Actions → CI** 中等待 `Backend checks` 和 `Frontend checks` 通过。
3. 创建 `dev → main` Pull Request，确认 **base** 是 `main`、**compare** 是 `dev`。
4. 等待 Pull Request 检查通过，并确认文件列表和迁移内容正确后合并。
5. 本地执行 `git switch main && git pull --ff-only origin main`，从该提交创建新的 `vMAJOR.MINOR.PATCH` 标签并推送。
6. 在 **Actions → Release** 中等待 `Verify release` 下的两个 CI Job 和 `Create GitHub Release` 通过，再到 **Releases** 页面确认版本记录。
7. 生产环境备份后切换到该标签部署。

如果某个版本的 CI 或 Release workflow 失败，先修复并发布新的补丁版本。不要移动或复用已经推送的正式标签。

## 生产更新

Release 创建后，生产更新仍由维护者按运维指南执行：

1. 在生产服务器备份 PostgreSQL、上传目录和 `.env`。
2. 拉取对应版本的源码标签，例如 `git fetch --tags origin && git checkout v0.1.0`。
3. 按文档构建服务、执行 `alembic upgrade head`，再启动 Compose 服务。
4. 检查 `/health`、登录、关键业务页面和附件访问。

GitHub Release 不会自动修改生产环境，也不会保存生产环境密钥。发布标签只代表已经通过 CI 验证的源码快照。

## 回滚

应用代码可以切回上一个 Release 标签，再按更新流程重建和启动服务。数据库迁移需要单独评估：如果新版本已经执行了不可逆迁移，不要只回退应用代码，应从对应备份恢复数据库，避免 API 代码和表结构不一致。

## 失败处理

- CI 失败：修复分支后重新合并，不要为未通过 CI 的提交创建正式标签。
- Release 创建失败：确认标签格式为 `vMAJOR.MINOR.PATCH`，并检查仓库 Actions 是否允许写入 Releases。
- 生产更新失败：保留失败现场和日志，按运维指南恢复同一停写窗口的数据库、上传目录和 `.env` 备份。
