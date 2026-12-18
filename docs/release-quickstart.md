# TraceHub 发布快速上手

这篇文档用于**日常创建 GitHub Release**，前提是 GitHub Actions、分支规则和 Release 权限已经完成首次配置。

先按目标选择文档：

| 目标 | 文档 |
| --- | --- |
| 第一次配置 GitHub 发布 | [首次配置 GitHub 发布](github-release-setup.md) |
| 日常创建 GitHub Release | 当前文档 |
| 把已发布版本更新到生产环境 | [开发与运维：更新与备份](guide.md#更新与备份) |
| 回滚或处理复杂故障 | [完整发布流程](release.md) |

日常发布的顺序是：

```text
dev 修改并提交 → 推送 dev → CI 通过 → 合并 dev → main
→ 从最新 main 创建 vMAJOR.MINOR.PATCH 标签
→ GitHub Actions 创建 Release → 按需部署生产
```

GitHub Release 只记录源码版本，不会自动部署生产环境。

## 1. 在 `dev` 准备版本

在仓库根目录检查远程仓库、分支和工作区：

```bash
# 确认远程仓库地址，避免推送到错误的仓库
git remote get-url origin

# 查看当前分支、远程跟踪关系和未提交文件
git status --short --branch

# 确认当前所在分支
git branch --show-current
```

确认 `origin` 正确、当前分支是 `dev`，并处理完所有 `M`、`A`、`??` 文件。未准备发布的文件可以单独保存；不要使用 `git add .`。

更新 `dev`：

```bash
# 切换到开发分支
git switch dev

# 只允许快进同步远程 dev，避免自动产生合并提交
git pull --ff-only origin dev
```

完成代码修改后，把下面三个文件的版本号改成同一个值，例如 `0.1.1`：

```text
backend/pyproject.toml
backend/app/__init__.py
frontend/package.json
```

`backend/uv.lock` 也会记录后端项目版本，但它是生成文件，不要手动修改。修改 `backend/pyproject.toml` 后执行：

```bash
# 更新锁文件中的 tracehub-api 版本
cd backend
uv lock

# 验证锁文件与项目声明一致
uv lock --check

# 返回仓库根目录
cd ..
```

核对版本号：

```bash
# 检查三个版本文件中的版本号
grep -nE '^version[[:space:]]*=|__version__|"version"' \
  backend/pyproject.toml backend/app/__init__.py frontend/package.json

# 确认后端锁文件与 pyproject.toml 一致
cd backend && uv lock --check
cd ..
```

## 2. 提交并推送 `dev`

只暂存本次发布要包含的文件，把示例路径替换成实际文件：

```bash
# 只暂存本次发布的文件；把示例路径替换成实际修改过的文件
git add -- backend/pyproject.toml backend/uv.lock backend/app/__init__.py frontend/package.json path/to/changed-file

# 查看暂存区文件名，确认没有混入其他文件
git diff --cached --name-only
```

确认暂存区后创建规范提交并推送：

```bash
# 进入前端目录，使用项目提供的提交工具
cd frontend

# 交互式创建符合 Conventional Commits 的提交
corepack pnpm commit:zh

# 检查最近一次提交的说明格式
corepack pnpm sa git-commit-verify

# 返回仓库根目录
cd ..

# 推送 dev，触发 GitHub CI
git push origin dev
```

这里的 `commit:zh` 是项目定义的脚本名称：`zh` 表示使用中文提示。它会让你依次选择提交类型、作用范围并填写说明，然后创建符合 Conventional Commits 格式的 Git 提交。`corepack` 会按 `frontend/package.json` 中声明的 pnpm 版本运行命令，当前项目指定的是 pnpm 12.10.1。

提交说明使用 Conventional Commits，例如 `docs(release): update release guide`。

## 3. 等待 CI 通过

打开 GitHub 的 **Actions → CI**，确认以下两个 Job 都是绿色：

- `Backend checks`
- `Frontend checks`

`Backend checks` 使用 `uv sync --locked`；如果 `backend/pyproject.toml` 改了版本而 `backend/uv.lock` 没有同步，该 Job 会直接失败。

CI 失败时，修复代码、重新提交并推送 `dev`，不要给失败提交创建正式标签。

## 4. 合并 `dev → main`

在 **Pull requests → New pull request** 创建 Pull Request：

- **base**：`main`
- **compare**：`dev`

等待检查通过，检查文件列表和数据库迁移内容，然后合并 Pull Request。

## 5. 从最新 `main` 创建标签

合并后，在仓库根目录执行：

```bash
# 查看当前分支、远程跟踪关系和未提交文件
git status --short --branch

# 切换到稳定分支 main
git switch main

# 只允许快进同步远程 main
git pull --ff-only origin main

# 获取远程标签，确保标签检查使用最新信息
git fetch --tags origin
```

确认工作区干净后设置版本号。下面以 `0.1.1` 为例，发布其他版本时只改这一行：

```bash
# 设置本次发布的版本号；发布其他版本时只修改这一行
RELEASE_VERSION=0.1.1
```

检查标签是否已存在：

```bash
# 查询目标版本标签；没有输出才能创建
git tag --list "v${RELEASE_VERSION}"
```

没有输出才能继续。已有标签不能删除、移动或复用，应递增补丁版本。

创建标签并确认它指向当前 `main`：

```bash
# 创建指向当前 main 提交的带注释标签
git tag -a "v${RELEASE_VERSION}" -m "release: v${RELEASE_VERSION}"

# 输出 main 当前提交的完整哈希
git rev-parse main

# 输出标签实际指向提交的完整哈希
git rev-parse "v${RELEASE_VERSION}^{commit}"
```

两条 `git rev-parse` 输出必须完全相同，然后推送标签：

```bash
# 推送已核对的版本标签，触发 Release workflow
git push origin "v${RELEASE_VERSION}"
```

标签格式必须是 `vMAJOR.MINOR.PATCH`，版本号必须与三个版本声明一致，且 `backend/uv.lock` 必须同步。

## 6. 确认 GitHub Release

推送标签后，GitHub 会自动运行 **Actions → Release**：

1. `Verify release` 再次运行后端和前端 CI；
2. 检查标签格式和三个版本声明，并由后端 CI 验证锁文件；
3. `Create GitHub Release` 创建版本页面并生成变更说明。

打开 **Releases** 页面，看到对应版本后，GitHub 发布完成。不要手动提前创建同名 Release。

## 7. 需要上线生产时

按[开发与运维：更新与备份](guide.md#更新与备份)执行备份、切换到刚发布的标签、启动和健康检查；API 启动时会自动执行数据库迁移。生产服务器使用已发布的标签，不直接部署 `dev` 或 `main` 的最新提交。

## 完成标准

GitHub 发布完成需要满足：

- `dev → main` Pull Request 已合并；
- `vMAJOR.MINOR.PATCH` 标签指向合并后的 `main` 提交；
- `Verify release` 和 `Create GitHub Release` 都成功；
- **Releases** 页面能看到对应版本。

如果还要上线生产，再确认生产迁移、`/health`、登录、关键页面和附件访问均正常。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| 提交校验失败 | 在 `frontend` 运行 `corepack pnpm commit:zh`，再运行 `corepack pnpm sa git-commit-verify`。 |
| CI 失败 | 查看失败 Job，修复后重新推送 `dev`；前端 E2E 失败时下载 `playwright-results`。 |
| Pull Request 不能合并 | 确认 **base** 是 `main`、**compare** 是 `dev`，并等待两个必需 Job 通过。 |
| Release 没有创建 | 检查标签格式、三个版本声明、`backend/uv.lock` 和 Actions 写入权限。 |
| 标签已经存在 | 不要移动旧标签，递增补丁版本后创建新标签。 |
