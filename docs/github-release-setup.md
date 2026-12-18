# 首次配置 GitHub 发布流程（仅首次）

这份手册只用于第一次把 TraceHub 的 GitHub 发布链路配置好。配置完成后不要重复执行本手册；日常发布请直接阅读[发布快速上手](release-quickstart.md)，需要查看完整规则、生产更新、回滚和排障时再阅读[发布流程](release.md)。

如果目标仓库已经完成部分配置，或已经存在正式 Release，请先检查仓库当前状态，再从尚未完成的步骤继续；不要重复创建已有的分支、标签或 Release。已有正式版本时，使用下一个版本号，不要移动、删除或复用旧标签。

首次配置需要在本地终端和 GitHub 网页之间切换。终端命令默认在仓库根目录执行。明确写出 `frontend` 目录时，先执行 `cd frontend`，完成后执行 `cd ..` 返回仓库根目录。

完成后，日常发布链路如下：

```text
dev 推送
   ↓
CI 检查
   ↓
dev → main Pull Request
   ↓
合并到 main
   ↓
推送 vMAJOR.MINOR.PATCH 标签
   ↓
Release workflow 再次执行 CI
   ↓
自动创建 GitHub Release
   ↓
维护者按标签手动部署生产环境
```

GitHub Release 是版本记录，不是生产部署。Release workflow 不会修改生产服务器，也不会构建或推送 Docker 镜像。

## 先理解三个对象

| 对象 | 作用 |
| --- | --- |
| `dev` | 日常开发和集成分支 |
| `main` | 已通过检查、准备发布的稳定分支 |
| `vMAJOR.MINOR.PATCH` | 指向某个稳定提交的正式版本标签，例如 `v0.1.0` |

GitHub Actions 中有两个 workflow：

- **CI**：在 Pull Request，以及推送 `dev`、`main` 时运行 `Backend checks` 和 `Frontend checks`。
- **Release**：推送版本标签后再次运行完整 CI，检查标签和三个版本声明，后端 CI 同时验证 `backend/uv.lock`，最后自动创建 GitHub Release。

## 0. 开始前确认

你需要具备以下条件：

1. 本地已经安装 Git、Node.js 和项目要求的 pnpm；本地环境要求见[开发与运维指南](guide.md#本地开发)。
2. 你能向 `qiangex/TraceHub` 推送分支和标签。
3. 你有仓库 **Settings** 管理权限，可以配置 Actions 权限、默认分支和 Ruleset。
4. 仓库或组织没有禁用 GitHub Actions。

先在仓库根目录执行：

```bash
# 查看远程仓库地址，确认目标仓库正确
git remote get-url origin

# 查看当前所在分支
git branch --show-current

# 查看当前分支、远程跟踪关系和未提交文件
git status --short --branch
```

确认：

- `origin` 指向 `qiangex/TraceHub`；
- 当前分支是 `dev`；
- `git status` 输出中的修改都已经明确属于本次发布，或已经单独保存。

如果 `origin` 指向其他仓库，先停下，不要推送。如果当前不是 `dev`，先按下面的未提交文件说明处理工作区；确认没有要保留的修改后，再执行 `git switch dev`。不要在 `main` 或其他分支上提交首次配置内容。

本地有未提交文件时不要执行 `git add .`。逐个查看不确定的文件：

```bash
# 查看指定文件的未提交修改；把路径替换成真实文件名
git diff -- path/to/file
```

暂时不准备发布的已跟踪文件可以单独 stash：

```bash
# 只把指定的已跟踪文件暂存到 stash，不影响其他文件
git stash push -m "wip before GitHub release setup" -- path/to/file

# 查看当前分支、远程跟踪关系和未提交文件
git status --short --branch
```

把示例中的 `path/to/file` 换成真实路径。发布配置完成后，切回 `dev`，用 `git stash list` 找到记录，再执行 `git stash pop 'stash@{0}'` 恢复。不要使用 `git reset --hard` 清理工作区，它可能丢失本地代码。

`git stash` 默认不会收起未跟踪文件（状态显示 `??`）。这类文件要么保留在工作区并确保后续只暂存明确需要的路径，要么先复制到安全位置；不要以为普通 `git stash` 已经替你保存它们。

在执行后续的 `git pull`、创建 `main` 或创建标签前，`git status --short --branch` 应只显示当前分支信息，不应有未处理的 `M`、`A` 或 `??`。如果还有输出，先判断这些文件属于本次配置还是日常开发，再逐个提交、stash 或保留在安全位置。

## 1. 确认 workflow 已经进入 `dev`

GitHub 只有在 workflow 文件已经提交并推送后，才能运行 CI 和 Release。先刷新远程信息并查看 `origin/dev`：

```bash
# 更新远程分支引用，并清理远程已经删除的本地引用
git fetch origin --prune

# 查看远程 dev 最近 5 个提交，确认 workflow 提交是否已经存在
git log --oneline --decorate -5 origin/dev

# 查看远程 dev 上 CI workflow 的关键配置
git show origin/dev:.github/workflows/ci.yml | grep -nE 'setup-uv|node-version|workflow_call'

# 查看远程 dev 上 Release workflow 的关键配置
git show origin/dev:.github/workflows/release.yml | grep -nE 'workflow_call|contents: write|gh release create'
```

如果命令能显示 workflow 内容，说明文件已经在远程，可以跳过本节，继续第 2 步。本仓库当前的 workflow 已经在 `origin/dev` 上时，使用这个分支即可，不要重复提交。

如果提示文件不存在，才需要提交 workflow。只暂存 workflow 文件和你明确要同时发布的文档：

```bash
# 切换到开发分支
git switch dev

# 只允许快进更新本地 dev，避免自动产生合并提交
git pull --ff-only origin dev

# 只暂存两个 workflow 文件
git add -- .github/workflows/ci.yml .github/workflows/release.yml

# 查看暂存区文件名，确认没有混入其他文件
git diff --cached --name-only
```

暂存区只能包含你确认要提交的文件。项目要求使用 Conventional Commits，进入 `frontend` 目录运行交互式工具：

```bash
# 进入前端目录，使用项目提供的提交工具
cd frontend

# 交互式创建符合 Conventional Commits 的提交
corepack pnpm commit:zh

# 检查最近一次提交的说明格式
corepack pnpm sa git-commit-verify

# 返回仓库根目录
cd ..
```

在交互界面选择：

1. 类型：`ci`；
2. 范围：`release`；
3. 描述：`add GitHub Actions release workflow`。

提交标题应为：

```text
ci(release): add GitHub Actions release workflow
```

`git-commit-verify` 只检查提交说明，不会创建提交，也不会推送代码。直接使用普通标题（例如 `add GitHub Actions release workflow`）会触发 Conventional Commits 校验错误。

提交后检查：

```bash
# 查看最近一次提交的摘要和文件统计
git show --stat --oneline HEAD

# 查看提交后工作区是否还有未处理的文件
git status --short
```

如果工作区仍有你明确保留的业务修改，这是允许的；不要再执行 `git add .`。

## 2. 推送 `dev` 并确认第一次 CI

把包含 workflow 的 `dev` 推送到 GitHub：

```bash
# 将本地 dev 推送到远程，并建立 origin/dev 跟踪关系
git push -u origin dev
```

如果显示 `Everything up-to-date`，说明提交已经在远程，直接打开 Actions 检查运行记录即可。

在 GitHub 仓库页面打开 **Actions → CI**，进入最新运行记录，等待下面两个 Job 都变成绿色：

- `Backend checks`：启动一次性 PostgreSQL 16 + pgvector，执行后端结构检查、Ruff、Alembic 迁移和测试；
- `Frontend checks`：安装依赖，执行离线图标检查、类型检查、测试构建、Lint 和 Chromium E2E。

只有两个 Job 都成功，才算本步骤完成。CI 失败时先打开失败步骤和 Playwright artifact，修复后重新推送 `dev`，不要给失败提交创建正式标签。

如果日志中出现 `Node.js 20 is deprecated`，说明某个 Action 仍在使用旧的 Node.js 20 运行时。当前 workflow 使用 `actions/setup-python@v7`、`actions/setup-node@v7` 和 Node.js 22；更新后的运行通常不应再出现这条提示。若 Job 仍失败，以最终的红叉和具体失败步骤为准。

## 3. 检查 Release 的写权限

Release workflow 需要 `contents: write` 才能创建 GitHub Release。仓库设置必须允许 workflow 使用写权限：

1. 打开仓库 **Settings → Actions → General**；
2. 找到 **Workflow permissions**；
3. 选择 **Read and write permissions**；
4. 点击 **Save**，重新打开页面确认设置仍然生效。

不要额外勾选“允许 GitHub Actions 创建和批准 Pull Request”，本流程不需要它。若选项被组织策略锁定，请由组织管理员调整；不要把个人访问令牌或生产密钥写进仓库或 workflow。

普通 CI 在 `ci.yml` 中只请求 `contents: read`，只有 Release workflow 请求 `contents: write`。这一步通常只需首次配置时检查，或在 Release 创建失败后重新确认。

## 4. 创建稳定分支 `main`

确认 `dev` 的 CI 通过后，先判断本地和远程是否已有 `main`：

```bash
# 更新远程分支引用，并清理远程已经删除的本地引用
git fetch origin --prune

# 查询远程是否存在 main 分支；没有输出表示远程没有 main
git ls-remote --heads origin main

# 查询本地是否存在 main 分支；没有输出表示本地没有 main
git branch --list main
```

根据输出选择一种情况：

### 本地和远程都没有 `main`

从 CI 已通过的最新 `dev` 创建并推送：

```bash
# 切换到开发分支
git switch dev

# 只允许快进更新本地 dev，避免自动产生合并提交
git pull --ff-only origin dev

# 从当前 dev 创建本地 main
git switch -c main

# 首次把 main 推送到远程，并建立跟踪关系
git push -u origin main
```

### 远程已有 `main`，本地没有

创建跟踪远程分支的本地分支：

```bash
# 从远程 main 创建本地跟踪分支
git switch --track -c main origin/main

# 只允许快进同步远程 main
git pull --ff-only origin main
```

### 本地和远程都已有 `main`

直接同步它：

```bash
# 切换到稳定分支 main
git switch main

# 只允许快进同步远程 main
git pull --ff-only origin main
```

### 本地已有 `main`，远程还没有

先确认这个本地分支确实从 CI 已通过的最新 `dev` 建立，再首次推送：

```bash
# 切换到稳定分支 main
git switch main

# 首次把 main 推送到远程，并建立跟踪关系
git push -u origin main
```

不要重复创建同名分支，也不要为了同步分支使用 `git push --force`。

如果这是第一次从 `dev` 创建 `main`，两条分支会指向同一个提交，GitHub 不会产生可合并的空 Pull Request，这是正常的。推送 `main` 后，在 **Actions → CI** 中确认 `main` 触发的两个 Job 也通过。

建议把 `main` 设为默认分支：进入 **Settings → General → Default branch**，选择 `main` 并保存。不要删除 `dev`。

## 5. 为 `main` 创建 Ruleset

先确保第 2 步或第 4 步至少有一次 CI 成功运行。这样状态检查名称才能出现在规则页面。

在仓库页面打开：

**Settings → Rules → Rulesets → New ruleset → New branch ruleset**

按下面填写：

1. **Ruleset name**：`Protect main`；
2. **Enforcement status**：`Active`；
3. **Target branches**：选择 **Include by pattern**，填写 `main`；
4. **Bypass list**：暂时留空；
5. 启用 **Restrict deletions**；
6. 启用 **Block force pushes**；
7. 启用 **Require a pull request before merging**；
8. 启用 **Require status checks to pass**，添加以下两个 Job：
   - `Backend checks`；
   - `Frontend checks`。

这里选择的是 Job 名称，不是 workflow 名称 `CI`，也不是 `Release`。如果列表显示为 `CI / Backend checks`、`CI / Frontend checks`，选择对应的两个 Job。暂时不要启用 **Require merge queue**，因为仓库没有配置 merge queue。

保存后，在规则集详情页确认：

- 目标是 `main`；
- 状态是 **Active**；
- 规则包含 Pull Request、两个必需状态检查、禁止删除和禁止强制推送。

如果仓库没有 **Rules → Rulesets**，使用旧版入口 **Settings → Branches → Add branch protection rule**，并按以下方式设置：

1. **Branch name pattern** 填 `main`；
2. 启用 **Require a pull request before merging**；
3. 启用 **Require status checks to pass before merging**，并添加 `Backend checks` 和 `Frontend checks`；
4. 启用 **Block force pushes**；
5. 启用 **Do not allow deletions**；
6. 点击 **Create** 或保存规则。

保存后回到 Branches 页面，确认规则的分支模式为 `main`，并确认上述选项都已启用。

## 6. 用首个版本验证完整链路（仅首次且标签不存在时）

首次建立 `main` 后，不需要创建空的 `dev → main` Pull Request，可以用 `main` 当前提交直接验证首个版本。

当前 TraceHub 已经有 `v0.1.0` 和对应的 GitHub Release。如果你是在当前仓库补做配置，请跳过本节，不要重复创建或推送 `v0.1.0`。下面的命令只适用于尚未发布首个版本、且目标标签不存在的仓库。

首个版本的三个版本文件应保持同一个版本号：

```text
backend/pyproject.toml
backend/app/__init__.py
frontend/package.json
```

`backend/uv.lock` 由 `uv` 生成，也必须与 `backend/pyproject.toml` 中的版本一致。不要手动编辑锁文件；修改后端版本后，在 `backend` 目录运行 `uv lock` 并提交结果。先确认三个版本声明都是 `0.1.0`，且锁文件一致：

```bash
# 切换到稳定分支 main
git switch main

# 只允许快进同步远程 main
git pull --ff-only origin main

# 获取远程标签，确保标签检查使用最新信息
git fetch --tags origin

# 检查三个版本文件中的版本号
grep -nE '^version[[:space:]]*=|__version__|"version"' \
  backend/pyproject.toml backend/app/__init__.py frontend/package.json

# 确认后端锁文件与项目版本一致
cd backend && uv lock --check
cd ..
```

输出中的三个版本号必须都是 `0.1.0`，且 `uv lock --check` 必须通过。如果不一致，回到 `dev` 修改并提交，重新等待 CI，再通过 Pull Request 更新 `main`。

确认标签不存在后创建并推送：

```bash
# 查询本地是否已经存在 v0.1.0；没有输出才可以创建
git tag --list 'v0.1.0'
```

上条命令没有输出时执行：

```bash
# 创建指向当前 main 提交的带注释标签
git tag -a v0.1.0 -m "release: v0.1.0"

# 查看标签对象，确认它指向预期提交
git show --no-patch --format=fuller v0.1.0

# 输出 main 当前提交的完整哈希
git rev-parse main

# 输出标签实际指向提交的完整哈希
git rev-parse 'v0.1.0^{commit}'
```

先确认 `git show` 显示的是 `main` 当前提交，并且两条 `git rev-parse` 输出完全相同。核对通过后，再单独推送标签：

```bash
# 将已核对的版本标签推送到远程，触发 Release workflow
git push origin v0.1.0
```

推送后打开 **Actions → Release**，等待以下部分都成功：

1. `Verify release` 下的 `Backend checks` 和 `Frontend checks`；
2. `Create GitHub Release`。

最后打开 **Releases** 页面，新仓库首次发布时应看到 `TraceHub v0.1.0`。不要手动提前创建同名 Release。当前 TraceHub 仓库已经有此 Release，不要重复创建。

这一步只完成 GitHub 版本发布。要更新生产环境，按[开发与运维：更新与备份](guide.md#更新与备份)备份、切换标签、启动并完成健康检查；API 启动时会自动执行数据库迁移。

## 7. 配置完成后的检查清单

- [ ] workflow 文件已在 `origin/dev`；
- [ ] `dev` 的 CI 中 `Backend checks` 和 `Frontend checks` 都通过；
- [ ] `main` 已创建并设为默认分支；
- [ ] `main` 的 Ruleset 状态为 **Active**；
- [ ] Ruleset 要求两个状态检查通过，并禁止删除和强制推送；
- [ ] Actions 的 workflow permissions 允许写入内容；
- [ ] 三个版本声明一致，且 `backend/uv.lock` 已同步；
- [ ] `v0.1.0` 已推送；
- [ ] `TraceHub v0.1.0` 已出现在 Releases 页面。

从下一个版本开始，直接按[发布快速上手](release-quickstart.md)操作：在 `dev` 修改和提交，创建 `dev → main` Pull Request，合并后从 `main` 创建新的版本标签。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| Actions 页面没有 CI | 确认 workflow 已提交并推送到 `dev`，并确认仓库或组织没有禁用 Actions |
| Ruleset 中找不到状态检查 | 先让 `dev` 或 Pull Request 的 CI 成功运行一次，再刷新规则页面；添加 `Backend checks` 和 `Frontend checks` |
| Release 报 `Resource not accessible by integration` | 检查 **Settings → Actions → General → Workflow permissions** 是否允许 **Read and write permissions**；若被组织锁定，请管理员调整 |
| Release 没有创建 | 检查标签格式、三个版本声明、`backend/uv.lock` 和 `contents: write` 权限；查看 **Actions → Release** 的失败步骤 |
| 标签格式检查失败 | 标签必须严格为 `v数字.数字.数字`，例如 `v0.1.0` |
| 标签版本和项目版本不一致 | 在 `dev` 统一三个版本声明并同步 `backend/uv.lock`，合并到 `main` 后使用新的标签；不要移动已推送的标签 |
| 第一次无法创建 Pull Request | 如果 `main` 直接从最新 `dev` 创建，两条分支没有差异，不需要创建空 Pull Request |
