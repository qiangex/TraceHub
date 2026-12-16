# 第一次配置 GitHub 发布流程

这份手册给第一次使用 GitHub Actions 发布 TraceHub 的维护者。请按顺序操作，命令在**本地终端**执行，带有“打开 GitHub”的步骤在浏览器中执行。

这份手册把“输入什么、在哪里输入、成功后看到什么、失败时停在哪里”都写出来了。第一次操作时不要跳过检查命令；它们用于确认你没有在错误的分支、错误的仓库或错误的提交上继续操作。

文中的命令按下面的规则阅读：

- 标有“仓库根目录”的命令，在 `/Users/aqiang/workspace/python/TraceHub` 执行。终端提示符通常以 `TraceHub` 结尾。
- 标有“frontend 目录”的命令，先执行 `cd frontend`，命令完成后再执行 `cd ..` 返回仓库根目录。
- 标有“GitHub 页面”的步骤，在浏览器中完成，不是在终端输入。
- 没有额外注明目录的终端命令，默认在仓库根目录执行。
- 代码块中的 `v0.1.0` 是这次首个版本的实际值。以后发布时要把它替换成新的版本号，并同时替换三处版本文件。

每一步都有一个“通过标准”。没有达到通过标准时先停在当前步骤，查看对应的排障说明，不要继续创建分支、标签或 Release。

完成后，发布链路会是：

```text
dev 推送 → CI 检查
              ↓
        Pull Request 合并到 main
              ↓
       推送 v0.1.0 版本标签
              ↓
       Release workflow 再跑一次 CI
              ↓
       自动创建 GitHub Release
              ↓
      维护者按标签手动更新生产环境
```

GitHub Release 只记录通过 CI 的源码版本，不会自动部署生产环境，也不会构建或推送 Docker 镜像。

先记住两个概念：**标签（tag）**是 Git 中指向某个提交的版本标记，例如 `v0.1.0`；**Release**是 GitHub 根据这个标签生成的可阅读版本页面，包含标题和自动生成的变更说明。本项目只需要推送标签，Release 由 workflow 自动创建。

## 先判断你现在从哪一步开始

先在仓库根目录执行下面三条命令：

```bash
git remote get-url origin
git branch --show-current
git status --short --branch
```

你应当看到：

1. 第一条命令指向 `qiangex/TraceHub`；如果显示了别的仓库，先不要推送。
2. 第二条命令显示 `dev`；如果显示 `main` 或其他分支，先执行 `git switch dev`，不要在错误分支上创建发布提交。
3. 第三条命令的第一行类似 `## dev...origin/dev`。后面的 `M`、`??` 表示本地有未提交文件。

本地有未提交文件时，**不要执行 `git add .`**。先按文件的用途选择一种处理方式：

| 本地修改的用途 | 应该怎么做 | 什么时候才能继续发布 |
| --- | --- | --- |
| 这次版本要包含的业务代码 | 单独暂存这些业务文件，完成验证后提交并推送到 `dev` | 该提交的 CI 通过，并且 Pull Request 包含它 |
| 暂时不想发布的开发中代码 | 只把这些文件临时 stash，或先复制到安全位置 | 工作区干净，且确认之后会恢复这些文件 |
| 不确定是否应该发布 | 先停下，查看 `git diff -- 文件名` | 明确它属于本次版本或下一次版本 |

例如，只暂存当前两个登录测试文件可以这样做（文件名必须换成你实际要处理的文件）：

```bash
git diff -- frontend/src/views/_builtin/login/modules/pwd-login.vue frontend/tests/e2e/auth.spec.ts
git stash push -m "wip before GitHub release setup" -- \
  frontend/src/views/_builtin/login/modules/pwd-login.vue \
  frontend/tests/e2e/auth.spec.ts
git status --short --branch
```

`git stash` 只会暂存指定文件。发布流程完成后，先切回日常开发分支 `dev`，再用 `git stash list` 找到这条记录，并用 `git stash pop 'stash@{0}'` 恢复。不要在 `main` 上恢复日常开发代码。不要因为工作区有修改就使用 `git reset --hard`，这个命令可能直接丢失本地代码。

上面的示例适用于已被 Git 跟踪的文件。如果 `git status` 显示 `?? 文件名`，表示这是新文件；只有确定也要暂存它时，才在命令中增加 `-u`，并且仍然只指定需要暂存的路径。

当前仓库的工作流提交已经在 `origin/dev` 上时，不需要重复提交工作流文件。用下面的命令确认：

```bash
git fetch origin --prune
git log --oneline --decorate -5 origin/dev
git show origin/dev:.github/workflows/ci.yml | rg -n 'setup-uv|node-version|workflow_call'
```

如果日志中已经包含 `ci(release): add GitHub Actions release workflow`，并且工作流文件存在，可以跳过第 1 步，从第 2 步开始。若工作流文件尚未进入 `origin/dev`，才执行第 1 步。

如果 `git status --short` 显示本手册或其他发布文档有新的本地修改，不能因为工作流提交已经存在就跳过这些文档的提交。只暂存文档文件，使用 `docs(release): expand GitHub release setup guide` 作为提交标题，完成提交校验后再推送 `dev`。仍然不要把旁边的业务修改一起加入。

## 开始前确认

你需要具备下面的条件：

1. 本地已经安装 Git、Node.js 和项目要求的 pnpm。项目的本地环境要求见[开发与运维指南](guide.md#本地开发)。
2. 你能向 `qiangex/TraceHub` 推送分支和标签。
3. 你有仓库的 **Settings** 管理权限。创建分支保护规则和修改 Actions 权限需要这项权限。
4. GitHub 仓库没有被组织策略禁用 Actions。

仓库地址、当前分支和工作区状态已经在上一节检查过。若你刚刚关闭了终端，先回到仓库根目录，再重新执行上一节的三条检查命令。不要把无关文件和发布流程文件放进同一个提交。

本仓库当前三个版本文件都是 `0.1.0`：

```text
backend/pyproject.toml
backend/app/__init__.py
frontend/package.json
```

## 1. 把工作流文件提交到 `dev`

工作流文件只有提交并推送到 GitHub 后，GitHub 才能运行它们。先更新本地 `dev`：

```bash
git switch dev
git pull --ff-only origin dev
```

如果 `git pull` 提示 `本地有未提交修改`，不要使用 `--rebase` 或强制覆盖。回到“先判断你现在从哪一步开始”，先处理工作区，再重新执行这两条命令。

本次发布流程提交以下五个文件：

```text
.github/workflows/ci.yml
.github/workflows/release.yml
docs/release.md
docs/github-release-setup.md
README.md
```

只暂存这些文件，并检查暂存区文件名：

```bash
git add .github/workflows/ci.yml .github/workflows/release.yml docs/release.md docs/github-release-setup.md README.md
git diff --cached --name-only
```

输出中只能看到上面五个文件。项目规定使用前端的交互式提交工具生成提交信息：

```bash
cd frontend
corepack pnpm commit
corepack pnpm sa git-commit-verify
cd ..
```

运行 `corepack pnpm commit` 后会出现三个交互式问题。使用方向键选择，按 Enter 确认：

1. **请选择提交类型**：选择 `ci`。
2. **请选择提交范围**：选择 `release`。
3. **请输入描述信息**：输入 `add GitHub Actions release workflow`，不要在末尾再加句号。

最终生成的提交标题应当是：

```text
ci(release): add GitHub Actions release workflow
```

如果误选或想退出，在交互界面按 `Ctrl+C`，不会创建提交。回到终端后可以用 `git diff --cached --name-only` 再次检查暂存区。不要把下面这种普通英文标题直接交给项目校验器：

```text
add GitHub Actions release workflow
```

它缺少 `type(scope): description` 结构，会触发 `git commit message must match the Conventional Commits standard`。

`corepack pnpm commit` 会根据你选的三项直接创建 Git 提交；后面的 `corepack pnpm sa git-commit-verify` 只检查提交说明，不会替你创建提交或推送代码。请按这个顺序执行，不能只运行校验命令。

提交后确认内容和工作区：

```bash
git show --stat --oneline HEAD
git status --short
```

如果 `git status --short` 仍显示你之前的业务修改，这是允许的；只要这些文件没有进入刚才的提交即可。

通过标准：`git show --stat --oneline HEAD` 的第一行是 `ci(release): ...`，文件列表只包含本次工作流和文档文件；`git status --short` 中如果还有 `M`，必须是你明确保留的本地业务修改。此时不要执行 `git add .`，否则会把它们加入下一次提交。

## 2. 推送 `dev`，确认第一次 CI

把包含工作流文件的 `dev` 推送到 GitHub：

```bash
git push -u origin dev
```

如果终端提示 `Everything up-to-date`，说明提交已经在远程，不需要重复推送；继续打开 Actions 检查运行记录。如果提示认证失败，先完成 GitHub 登录或配置 SSH，再重新执行同一条推送命令，不要改写远程地址。

打开浏览器进入 `https://github.com/qiangex/TraceHub`，然后：

1. 点击顶部 **Actions**。
2. 在左侧选择 **CI**。
3. 打开最新的一次运行记录。
4. 等待 **Backend checks** 和 **Frontend checks** 两个 Job 都显示绿色对勾。

打开运行记录后，点击每个 Job 可以展开具体步骤。绿色对勾表示该 Job 的所有步骤都成功；黄色圆点表示仍在运行；红色叉号表示失败。只有两个 Job 都是绿色时才算本步骤通过。

两个 Job 的检查内容如下：

| Job | 会做什么 |
| --- | --- |
| Backend checks | 启动一次性的 PostgreSQL 16 + pgvector，执行结构检查、Ruff、Alembic 初始化迁移和后端测试 |
| Frontend checks | 安装依赖，检查离线图标、类型、测试构建和 Lint，安装 Chromium 后执行 E2E |

第一次运行可能需要几分钟。前端 E2E 失败时，在失败的 Job 页面底部下载 `playwright-results` artifact。CI 变红时先修复代码并重新推送，**不要给未通过 CI 的提交打正式版本标签**。

如果 Actions 页面没有看到 CI：

- 确认刚才的提交已经推送到 GitHub，而不是只在本地；
- 确认提交中包含 `.github/workflows/ci.yml`；
- 打开 **Settings → Actions → General**，确认 Actions 没有被禁用。

此前日志中出现过的 `Node.js 20 is deprecated` 属于 Actions 运行时弃用提示，不等于这次 Job 失败。当前 `ci.yml` 使用 Node.js 22，并把 `astral-sh/setup-uv` 固定到 v10.4.2 的提交；如果新运行仍显示旧的 `setup-uv@v5`，先确认打开的是包含最新提交的 `dev` 运行记录，并在 GitHub 的 workflow 文件页面检查实际内容。以 Job 最终红叉/绿勾为准。

## 3. 检查 Release 的写权限

普通 CI 只需要读取仓库内容。创建 GitHub Release 的 Job 需要 `contents: write`，`release.yml` 已经声明了这项权限，但仓库或组织策略仍可能限制它。

在 GitHub 打开：

**Settings → Actions → General → Workflow permissions**

具体操作：

1. 进入 `https://github.com/qiangex/TraceHub` 仓库首页，点击仓库顶部的 **Settings**。如果看不到这个入口，说明当前账号没有仓库设置权限，需要仓库管理员代为操作。
2. 左侧导航找到 **Actions**，展开后点击 **General**。
3. 向下滚动到 **Workflow permissions**。
4. 选择 **Read and write permissions**，点击 **Save**。
5. 保存后重新打开该页面，确认当前仍选中 **Read and write permissions**。

这里设置的是 `GITHUB_TOKEN` 的仓库级上限；具体工作流仍由 YAML 中的 `permissions` 决定。本项目的普通 CI 在 `ci.yml` 明确使用 `contents: read`，只有 Release workflow 请求 `contents: write` 来创建 Release。不要勾选额外的“允许 GitHub Actions 创建和批准 Pull Request”权限，本流程不需要它。如果这里的选项被组织策略锁定，需要请组织管理员修改；不要把个人访问令牌或生产密钥写进仓库或 workflow 文件。

这一步只需要在首次配置或仓库权限策略变化时检查。普通 CI 不会写入仓库内容。

## 4. 从 `dev` 建立稳定分支 `main`

确认 `dev` 的 CI 通过后，在本地从最新的 `dev` 创建 `main`：

```bash
git fetch origin
git switch dev
git pull --ff-only origin dev
git switch -c main
git push -u origin main
```

这五条命令的作用分别是：刷新远程引用、切到开发分支、确保本地包含远程最新提交、从该提交创建稳定分支、把稳定分支推送到 GitHub。创建前如果 `git status --short` 显示了不想带入 `main` 的修改，先按开头的工作区处理步骤处理。

如果本地和远程都已经有 `main`，不要再次执行 `git switch -c main`，改用：

```bash
git switch main
git pull --ff-only origin main
```

如果只有远程 `origin/main` 而本地没有 `main`，先获取远程分支，再创建一个跟踪它的本地分支：

```bash
git fetch origin
git switch --track -c main origin/main
git pull --ff-only origin main
```

如果不确定 `main` 是否已经存在，先执行：

```bash
git fetch origin --prune
git ls-remote --heads origin main
git branch --list main
```

两条命令都没有输出时才执行 `git switch -c main`。远程有 `main`、本地没有时使用 `git switch --track -c main origin/main`；本地和远程都有时使用 `git switch main`，再执行 `git pull --ff-only origin main`。如果只有本地 `main` 而 GitHub 上还没有 `origin/main`，先确认它确实是从 CI 通过的最新 `dev` 创建，再用 `git push -u origin main` 首次推送。不要重复创建同名分支，也不要为了“同步”执行 `git push --force`。

推送 `main` 后，回到 **Actions → CI**，打开由 `main` 分支推送触发的运行记录，确认两个 Job 也通过。这个运行记录是后面设置必需状态检查时最容易核对的基准。

建议把 `main` 设为 GitHub 默认分支，这样新建 Pull Request 时会默认指向稳定分支：

1. 打开 **Settings → General**。
2. 找到 **Default branch**。
3. 点击编辑按钮，把默认分支改为 `main` 并保存。

不要删除 `dev`。之后建议保持以下职责：

| 分支或标签 | 用途 |
| --- | --- |
| `dev` | 日常开发和集成 |
| `main` | 已通过检查、准备发布的稳定代码 |
| `vMAJOR.MINOR.PATCH` | 正式版本标签，例如 `v0.1.0` |

## 5. 为 `main` 设置保护规则

先确保第 2 步的 CI 至少成功运行过一次，否则状态检查名称可能还不能在规则页面中选择。

在 GitHub 打开（仓库页面，不是个人设置页面）：

**Settings → Rules → Rulesets → New ruleset → New branch ruleset**

进入表单后按以下内容填写：

1. **Ruleset name** 填 `Protect main`。
2. **Enforcement status** 选择 **Active**。
3. 在 **Target branches** 区域点击 **Add target**，选择 **Include by pattern**，输入 `main` 并确认。不要选 `dev`，也不要把 `v*` 标签当作分支目标。
4. **Bypass list** 暂时保持空白。这样规则不会给特定用户或角色配置绕过通道。
5. 在 **Rules** 区域启用 **Restrict deletions** 和 **Block force pushes**。
6. 启用 **Require a pull request before merging**。个人仓库可以暂时不要求额外审批，多人协作时再设置至少一名审批人。
7. 启用 **Require status checks to pass**，点击添加检查，在搜索框中逐个搜索并选择：
   - `Backend checks`
   - `Frontend checks`
8. 暂时不要启用 **Require merge queue**；本仓库没有配置 merge queue。
9. 检查目标和规则后，点击页面底部的 **Create ruleset** 或 **Save changes**。

这里要添加的是 Job 名称，不是 workflow 名称 `CI`，也不是 `Release`。如果列表显示为 `CI / Backend checks`、`CI / Frontend checks` 或带有仓库上下文的同名检查，选择对应的两个 Job；如果列表中完全没有这两个名称，先回到第 2 步让一次 CI 成功完成，再刷新规则页面。

保存后，在规则集详情页确认目标显示为 `main`、状态为 **Active**，并且规则列表中有 **Require a pull request before merging**、**Require status checks to pass**、**Restrict deletions** 和 **Block force pushes**。如果仓库界面没有 **Rules → Rulesets**，可以使用旧版入口 **Settings → Branches → Add branch protection rule**：在 **Branch name pattern** 填 `main`，启用 **Require a pull request before merging**、**Require status checks to pass before merging**（并在出现的检查列表中选择两个 Job）、**Block force pushes** 和 **Do not allow deletions**，最后点击 **Create**。如果旧版页面上的选项名称略有差异，以括号中的行为描述为准。

## 6. 第一次建立 `main` 后如何处理 Pull Request

如果第 4 步是从当前最新 `dev` 创建 `main`，两个分支此时指向同一个提交，GitHub 会显示 **There isn’t anything to compare**，不会有可创建的 Pull Request。这是首次建立稳定分支的正常结果：当前代码已经通过 CI 并直接成为 `main` 的起点，此时跳过本节的合并动作，继续第 7 步创建首个标签。

从下一次版本开始，先把代码提交并推送到 `dev`，再建立 `dev → main` 的 Pull Request。操作如下：

1. 打开仓库首页，点击 **Compare & pull request**；如果没有这个按钮，进入 **Pull requests → New pull request**。
2. **base** 选择 `main`，**compare** 选择 `dev`。
3. 填写标题和说明，确认文件列表只包含预期变更。
4. 点击 **Create pull request**。
5. 等待 Pull Request 页面中的 **Backend checks**、**Frontend checks** 通过。
6. 检查变更说明、数据库迁移和验证结果后，点击 **Merge pull request**，再确认合并。

Pull Request 页面上方的 **base** 是接收变更的分支，必须是 `main`；**compare** 是提供变更的分支，通常是 `dev`。创建后先看 **Checks** 区域，确认 `Backend checks` 和 `Frontend checks` 变绿，再合并。若按钮显示 **Merge blocked**，点击旁边的详情链接查看是检查失败、检查仍在运行，还是规则集缺少审批。

合并后在本地同步 `main`：

```bash
git switch main
git pull --ff-only origin main
```

如果分支保护阻止合并，先看 Pull Request 的 **Checks** 页签。通常是某个 CI Job 失败，或者规则集添加了一个不存在的状态检查名称。

## 7. 创建第一个版本标签

先确认 `main` 已经包含刚才合并的代码，并且三个版本文件一致：

```bash
git switch main
git pull --ff-only origin main
rg -n '^version\s*=|__version__|"version"' backend/pyproject.toml backend/app/__init__.py frontend/package.json
```

命令输出应包含以下三行，并且版本号完全相同：

```text
backend/pyproject.toml:3:version = "0.1.0"
backend/app/__init__.py:3:__version__ = "0.1.0"
frontend/package.json:3:  "version": "0.1.0",
```

如果三处不一致，先在 `dev` 修改并提交，重新走 CI 和 Pull Request；不要在当前提交上直接打标签。

第一个版本目前是 `0.1.0`，预期能看到三处都是 `0.1.0`。版本号必须符合 `MAJOR.MINOR.PATCH`，标签必须在前面加 `v`，例如版本 `0.1.0` 对应标签 `v0.1.0`。

先检查标签是否已经存在：

```bash
git tag --list 'v0.1.0'
```

没有输出时，创建带注释的标签并查看它指向的提交：

```bash
git tag -a v0.1.0 -m "release: v0.1.0"
git show --no-patch --format=fuller v0.1.0
```

确认显示的是 `main` 当前提交后，再把标签推送到 GitHub：

```bash
git push origin v0.1.0
```

可用下面的命令在推送前再次核对标签和分支是否指向同一个提交：

```bash
git rev-parse main
git rev-parse 'v0.1.0^{commit}'
```

两行输出必须完全相同。若标签已经存在，`git tag --list 'v0.1.0'` 会有输出；不要删除或移动已有正式标签，改用新的补丁版本号。

推送标签后不需要在 GitHub 页面手动点击 **Draft a new release**。`release.yml` 会自动触发；手动先创建同名 Release 会导致自动创建步骤报“Release 已存在”。

## 8. 查看 Release workflow 的结果

回到 GitHub 的 **Actions**：

1. 左侧选择 **Release**。
2. 打开刚才由 `v0.1.0` 触发的运行记录。
3. 确认 **Verify release** 通过。
4. 确认 **Create GitHub Release** 通过。

在可复用工作流展开后，`Verify release` 下会看到 `Backend checks` 和 `Frontend checks` 两个检查；它们都通过后，`Create GitHub Release` 才会开始。不要在 `Verify release` 运行期间手动创建 Release。

Release workflow 会按这个顺序工作：

1. 对标签对应的源码再次执行完整 CI；
2. 检查标签是否严格符合 `vMAJOR.MINOR.PATCH`；
3. 检查标签版本是否同时匹配三个版本文件；
4. 创建标题为 `TraceHub v0.1.0` 的 Release，并自动生成变更说明。

最后打开仓库的 **Releases** 页面，应能看到 `TraceHub v0.1.0`。看到它表示 GitHub 发布流程完成；这一步仍然没有更新生产环境。

## 9. 按 Release 更新生产环境

创建 Release 后，再在生产服务器执行部署。先备份 PostgreSQL、上传目录和 `.env`，然后使用发布标签：

```bash
git fetch --tags origin
git switch --detach v0.1.0
```

`git fetch --tags origin` 只获取标签，不会把生产服务器切到最新 `main`。执行 `git switch --detach` 后，用 `git status --short --branch` 确认工作区没有意外修改，再用下面的命令确认当前提交确实是目标标签：

```bash
git describe --tags --exact-match HEAD
```

该命令应输出 `v0.1.0`。detached HEAD 下 `git status --short --branch` 通常会显示 `## HEAD (no branch)`，这是预期状态。接着按[生产部署与运维](guide.md#生产部署与运维)执行构建、`alembic upgrade head` 和 Compose 启动，并检查 `/health`、登录、关键页面和附件访问。

不要在生产服务器直接使用 `dev` 或 `main` 的最新提交作为版本依据。数据库迁移如果不可逆，回滚时不能只切回旧代码，应按运维指南从对应备份恢复数据库。

## 10. 后续版本怎么发布

以后发布 `0.1.1`、`0.2.0` 等版本时，重复下面的顺序：

1. 在代码变更中同步修改 `backend/pyproject.toml`、`backend/app/__init__.py` 和 `frontend/package.json`。
2. 推送开发分支并等待 CI 通过。
3. 通过 Pull Request 合并到 `main`。
4. 从最新 `main` 创建对应的带注释标签，例如 `v0.1.1`。
5. 推送标签，等待 Release workflow 创建 GitHub Release。
6. 生产服务器备份后切换到该标签并部署。

已经推送的版本标签不要移动或复用。如果某个版本发布后发现问题，修复并发布新的补丁版本，在 Release notes 中说明修复内容。

## 常见问题

| 现象 | 处理方式 |
| --- | --- |
| 本地有未提交代码，CI 是否会把它一起跑进去 | 不会。GitHub Actions 只检出已经推送到 GitHub 的提交或标签。本地 `git status` 中的 `M`、`??` 文件不会出现在 CI 中；只有执行 `git add`、提交并推送后才会进入 CI。发布前仍要明确这些修改是本次版本还是下一次版本，避免误把开发中代码加入发布。 |
| Actions 页面没有 CI | 检查工作流文件是否已经提交并推送到 GitHub，确认 Actions 未被仓库或组织策略禁用 |
| Backend checks 或 Frontend checks 失败 | 打开失败 Job 的具体步骤查看日志；修复代码后重新推送，先不要创建版本标签 |
| E2E 在登录后仍停在 `/login` | 打开失败步骤的截图和 trace，确认登录请求是否成功、是否发生重定向。若只是等待时间超过默认 5 秒，应在代码中修复等待条件并提交到 `dev` 后重新跑 CI；不要通过打标签绕过失败。 |
| 规则页面找不到状态检查 | 先让 `dev` 或 Pull Request 上的 CI 成功运行一次，再刷新规则页面；添加 `Backend checks` 和 `Frontend checks` |
| Release 没有创建 | 查看 Release workflow 的失败步骤，重点检查标签格式、三处版本号和 `contents: write` 权限 |
| 报 `Resource not accessible by integration` | 检查 **Settings → Actions → General → Workflow permissions**，确认允许工作流写入仓库内容；若被组织锁定，请管理员调整 |
| 标签格式检查失败 | 标签必须严格是 `v数字.数字.数字`，例如 `v0.1.0`；`release-0.1.0` 和 `v0.1` 都不符合 |
| 标签版本和项目版本不一致 | 在三个版本文件中统一版本号，合并新提交后使用新的补丁标签；不要移动已经推送的标签 |
| 手动创建 Release 后 workflow 失败 | 删除未发布的同名草稿 Release，或按新版本号重新发布；以后只推送标签，让 workflow 自动创建 Release |

完成首次配置后，可以用下面的清单复核：

- [ ] `dev` 上的 CI 通过；
- [ ] `main` 已创建并设为默认分支；
- [ ] `main` 规则集已启用，并要求 `Backend checks`、`Frontend checks`；
- [ ] 三处版本号一致；
- [ ] `v0.1.0` 标签已推送；
- [ ] Release workflow 两个 Job 都通过；
- [ ] **Releases** 页面出现 `TraceHub v0.1.0`；
- [ ] 生产更新使用了该标签，并完成健康检查。
