# TraceHub 发布快速上手

这份手册用于已经完成 GitHub 首次配置后的日常发布。每次发布新版本时，从 `dev` 开始，最后由 GitHub Actions 自动创建 Release。首次配置请看[首次配置 GitHub 发布](github-release-setup.md)；需要了解完整规则、生产更新、回滚和排障时，请看[发布流程](release.md)。

## 先看清哪些步骤需要手动操作

| 环节 | 谁来做 | 结果 |
| --- | --- | --- |
| 修改代码和版本号 | 你 | 产生待发布提交 |
| 提交并推送 `dev` | 你 | GitHub 收到开发分支 |
| 运行 CI | GitHub Actions 自动完成 | 检查后端和前端 |
| 创建 `dev → main` Pull Request | 你 | 请求把代码合并到稳定分支 |
| 检查并合并 Pull Request | 你 | `main` 获得已审核代码 |
| 创建并推送版本标签 | 你 | 标记正式版本源码 |
| 运行 Release workflow | GitHub Actions 自动完成 | 再次检查标签对应代码 |
| 创建 GitHub Release | GitHub Actions 自动完成 | 生成版本页面和变更说明 |
| 部署生产环境 | 你 | 按运维文档更新服务器 |

**Release 不会自动部署生产环境。** 创建 Release 后，仍需按[生产部署与运维](guide.md#生产部署与运维)操作。

## 每次发布的操作顺序

下面以发布 `0.1.1` 为例。发布其他版本时，把示例中的版本号统一替换成目标版本。

### 1. 在 `dev` 修改代码和三个版本号

先在仓库根目录检查当前分支和工作区：

```bash
# 查看远程仓库地址，确认目标仓库正确
git remote get-url origin
# 查看当前分支、远程跟踪关系和未提交文件
git status --short --branch
# 查看当前所在分支
git branch --show-current
```

确认 `origin` 指向目标仓库，当前分支是 `dev`，并且没有尚未处理的 `M`、`A` 或 `??` 文件。如果有未提交修改，先查看 `git diff -- 文件路径`，判断它是本次发布内容还是要保留到后续开发；不要直接切分支或运行 `git add .`。工作区处理完成后，切换并更新 `dev`：

如果 `origin` 不是你要发布的 GitHub 仓库，先停下，不要推送。如果当前分支不是 `dev`，在处理完未提交文件后执行 `git switch dev`，再继续更新分支。

```bash
# 切换到开发分支
git switch dev
# 只允许快进更新本地 dev，避免自动产生合并提交
git pull --ff-only origin dev
```

确认当前分支是 `dev` 后，完成代码修改，再把下面三个文件中的版本号改成同一个值 `0.1.1`：

```text
backend/pyproject.toml
backend/app/__init__.py
frontend/package.json
```

可以用命令核对：

```bash
# 检查三个版本文件中的版本号
rg -n '^version\s*=|__version__|"version"' \
  backend/pyproject.toml backend/app/__init__.py frontend/package.json
```

如果工作区有不属于本次发布的修改，不要执行 `git add .`。只暂存确定要发布的文件；不确定时先查看 `git diff -- 文件名`，或把开发中的文件单独 stash。

### 2. 创建符合规范的提交并推送 `dev`

项目要求使用 Conventional Commits。进入 `frontend` 目录运行交互式提交工具：

只暂存本次发布要包含的文件，例如三个版本文件和本次修改的业务文件，然后检查暂存区：

```bash
# 只暂存版本文件和本次发布的业务文件；替换示例路径
git add -- backend/pyproject.toml backend/app/__init__.py frontend/package.json path/to/changed-file
# 查看暂存区文件名，确认没有混入其他文件
git diff --cached --name-only
```

请把 `path/to/changed-file` 替换为本次真正要发布的文件；如果有多个文件，可以在同一条命令中继续列出明确路径。不要直接运行 `git add .`，以免把不准备发布的本地修改一起提交。确认暂存区后，再进入 `frontend` 目录运行提交工具：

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

提交工具中选择合适的类型（例如 `feat`、`fix` 或 `docs`），填写范围和描述。它会创建类似下面的提交标题：

```text
docs(release): update release guide
```

`git-commit-verify` 只负责检查提交说明，不能代替提交。直接先运行校验命令，或使用不符合 `type(scope): description` 格式的普通标题，会出现 `git commit message must match the Conventional Commits standard`。

### 3. 等待 `dev` 的 CI 通过

打开仓库的 **Actions → CI**，等待这两个 Job 都显示绿色：

- `Backend checks`
- `Frontend checks`

CI 失败时，打开失败 Job 查看具体步骤。修复代码后重新提交并推送 `dev`，不要给未通过 CI 的提交创建正式标签。

`Node.js 20 is deprecated` 这类提示表示某个 Action 使用了旧运行时；只要 Job 最终是绿色就不是失败原因。以 Job 的最终状态和具体错误步骤为准。

### 4. 创建并合并 `dev → main` Pull Request

在 GitHub 打开 **Pull requests → New pull request**，填写：

- **base**：`main`
- **compare**：`dev`

创建后等待 Pull Request 中的 `Backend checks` 和 `Frontend checks` 通过，检查文件列表和迁移内容，再点击 **Merge pull request**。

这是人工操作。规则集会阻止检查未通过的 Pull Request 合并。

### 5. 从最新 `main` 创建并推送版本标签

合并完成后，先确认工作区没有需要留在 `dev` 的未提交修改。如果还有开发中的文件，先在 `dev` 单独 stash，避免把它们带到 `main`。然后在仓库根目录执行：

```bash
# 查看当前分支、远程跟踪关系和未提交文件
git status --short --branch
```

如果这里显示 `M`、`A` 或 `??`，先处理这些文件，再继续切换 `main`；不要让未提交的开发内容跟着发布标签进入稳定分支。确认工作区可以切换后，再执行：

```bash
# 切换到稳定分支 main
git switch main
# 只允许快进同步远程 main
git pull --ff-only origin main
# 获取远程标签，确保标签检查使用最新信息
git fetch --tags origin
# 查询目标标签是否已经存在；没有输出才能创建
git tag --list 'v0.1.1'
```

如果上条命令有输出，说明该标签已经存在，不要继续创建或推送；检查版本号并改用一个新的版本号。如果没有输出，再创建本地标签并核对它指向的提交：

```bash
# 创建指向当前 main 的带注释标签
git tag -a v0.1.1 -m "release: v0.1.1"
# 输出 main 当前提交的完整哈希
git rev-parse main
# 输出标签指向提交的完整哈希
git rev-parse 'v0.1.1^{commit}'
```

`git tag --list` 没有输出时才能创建该标签。两个 `git rev-parse` 输出必须完全相同，表示标签指向 `main` 当前提交。确认无误后，再推送标签：

```bash
# 推送已核对的版本标签，触发 Release workflow
git push origin v0.1.1
```

标签格式必须是 `vMAJOR.MINOR.PATCH`，例如 `v0.1.1`。标签版本必须与三个版本文件中的 `0.1.1` 一致。已经推送的标签不要删除、移动或复用，发布修复时使用新的补丁版本，例如 `v0.1.2`。

### 6. 等待 GitHub 自动创建 Release

推送标签后，GitHub 会自动启动 **Actions → Release**：

1. `Verify release` 再次运行后端和前端 CI；
2. 检查标签格式和三个版本文件的版本号；
3. `Create GitHub Release` 自动创建 `TraceHub v0.1.1` 并生成变更说明。

打开仓库的 **Releases** 页面，看到对应版本后，GitHub 发布流程就完成了。不要手动提前创建同名 Release。

### 7. 按标签部署生产环境

Release 创建后，按[生产部署与运维](guide.md#生产部署与运维)执行备份、切换标签、迁移、启动和健康检查。生产服务器应使用已经发布的标签，例如 `v0.1.1`，不要直接使用 `dev` 的最新提交。

## 常见失败处理

| 现象 | 处理 |
| --- | --- |
| 提交校验提示 Conventional Commits 错误 | 在 `frontend` 运行 `corepack pnpm commit:zh` 创建规范提交，再运行校验命令 |
| CI 失败 | 查看失败 Job 的具体步骤，修复后重新推送 `dev` |
| Pull Request 不能合并 | 等待检查完成；若失败，先修复失败提交 |
| Release 没创建 | 检查 `vMAJOR.MINOR.PATCH` 标签格式、三处版本号和仓库 Actions 的写权限 |
| 标签已经存在 | 不要移动旧标签，修改版本号后使用新的补丁版本 |
| 本地有未提交代码 | CI 只检查已经提交并推送的内容；发布前明确这些文件是否属于本次版本，避免使用 `git add .` 误加入 |

首次配置分支、Ruleset、Actions 权限或第一个版本时，请阅读[首次配置 GitHub 发布](github-release-setup.md)。发布流程的完整说明见[发布流程](release.md)。
