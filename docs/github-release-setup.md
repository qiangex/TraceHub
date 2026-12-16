# 第一次配置 GitHub 发布流程

这份手册给第一次使用 GitHub Actions 发布 TraceHub 的维护者。请按顺序操作，命令在**本地终端**执行，带有“打开 GitHub”的步骤在浏览器中执行。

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

## 开始前确认

你需要具备下面的条件：

1. 本地已经安装 Git、Node.js 和项目要求的 pnpm。项目的本地环境要求见[开发与运维指南](guide.md#本地开发)。
2. 你能向 `qiangex/TraceHub` 推送分支和标签。
3. 你有仓库的 **Settings** 管理权限。创建分支保护规则和修改 Actions 权限需要这项权限。
4. GitHub 仓库没有被组织策略禁用 Actions。

先在本地确认自己操作的是正确的仓库：

```bash
git remote get-url origin
git branch --show-current
git status --short
```

`git remote get-url origin` 应该显示 TraceHub 仓库地址，当前分支应为 `dev`。`git status --short` 如果显示了你不准备发布的业务修改，请先单独提交或处理这些修改，再继续下面的步骤。不要把无关文件和发布流程文件放进同一个提交。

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

在交互式提交工具中选择 CI 相关类型，提交主题可以使用：

```text
ci(release): add GitHub Actions release workflow
```

提交后确认内容和工作区：

```bash
git show --stat --oneline HEAD
git status --short
```

如果 `git status --short` 仍显示你之前的业务修改，这是允许的；只要这些文件没有进入刚才的提交即可。

## 2. 推送 `dev`，确认第一次 CI

把包含工作流文件的 `dev` 推送到 GitHub：

```bash
git push -u origin dev
```

打开浏览器进入 `https://github.com/qiangex/TraceHub`，然后：

1. 点击顶部 **Actions**。
2. 在左侧选择 **CI**。
3. 打开最新的一次运行记录。
4. 等待 **Backend checks** 和 **Frontend checks** 两个 Job 都显示绿色对勾。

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

## 3. 检查 Release 的写权限

普通 CI 只需要读取仓库内容。创建 GitHub Release 的 Job 需要 `contents: write`，`release.yml` 已经声明了这项权限，但仓库或组织策略仍可能限制它。

在 GitHub 打开：

**Settings → Actions → General → Workflow permissions**

确认工作流可以使用仓库内容的读写权限，然后点击 **Save**。如果这里的选项被组织策略锁定，需要请组织管理员修改；不要把个人访问令牌或生产密钥写进仓库或 workflow 文件。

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

如果本地已经有 `main`，不要再次执行 `git switch -c main`，改用：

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

在 GitHub 打开：

**Settings → Rules → Rulesets → New ruleset → New branch ruleset**

按以下内容填写：

1. **Ruleset name** 填 `Protect main`。
2. **Enforcement status** 选择 **Active**。
3. 在目标分支中添加 `main`。
4. 启用 **Restrict deletions** 和 **Block force pushes**。
5. 启用 **Require a pull request before merging**。个人仓库可以暂时不要求额外审批，多人协作时再设置至少一名审批人。
6. 启用 **Require status checks to pass**，点击添加检查，选择：
   - `Backend checks`
   - `Frontend checks`
7. 保存规则集。

这里要添加的是 Job 名称，不是 workflow 名称 `CI`，也不是 `Release`。如果列表中没有这两个名称，先回到第 2 步让一次 CI 成功完成，再刷新规则页面。

## 6. 用 Pull Request 把代码合并到 `main`

第一次可以直接建立 `dev → main` 的 Pull Request，熟悉流程后再从功能分支合并：

1. 打开仓库首页，点击 **Compare & pull request**；如果没有这个按钮，进入 **Pull requests → New pull request**。
2. **base** 选择 `main`，**compare** 选择 `dev`。
3. 填写标题和说明，确认文件列表只包含预期变更。
4. 点击 **Create pull request**。
5. 等待 Pull Request 页面中的 **Backend checks**、**Frontend checks** 通过。
6. 检查变更说明、数据库迁移和验证结果后，点击 **Merge pull request**，再确认合并。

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

推送标签后不需要在 GitHub 页面手动点击 **Draft a new release**。`release.yml` 会自动触发；手动先创建同名 Release 会导致自动创建步骤报“Release 已存在”。

## 8. 查看 Release workflow 的结果

回到 GitHub 的 **Actions**：

1. 左侧选择 **Release**。
2. 打开刚才由 `v0.1.0` 触发的运行记录。
3. 确认 **Verify release** 通过。
4. 确认 **Create GitHub Release** 通过。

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

此时处于 detached HEAD 是正常的，因为服务器运行的是固定版本标签。接着按[生产部署与运维](guide.md#生产部署与运维)执行构建、`alembic upgrade head` 和 Compose 启动，并检查 `/health`、登录、关键页面和附件访问。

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
| Actions 页面没有 CI | 检查工作流文件是否已经提交并推送到 GitHub，确认 Actions 未被仓库或组织策略禁用 |
| Backend checks 或 Frontend checks 失败 | 打开失败 Job 的具体步骤查看日志；修复代码后重新推送，先不要创建版本标签 |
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
