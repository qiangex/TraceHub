# TraceHub 开发须知

改这个仓库的代码前，先读 **[docs/code-standards.md](docs/code-standards.md)**。
那份文档是编码约定的唯一来源，本文件只强调不能违背的部分。

## 硬规则

1. **只用官方支持的写法。** 不绕框架、不改依赖库源码、不用内部/私有 API。拿不准就查官方文档确认。
2. **前端以 SoybeanAdmin 为底座，照它的规则写。** 不自己另起一套结构、不手改自动生成的路由文件；
   业务页面放 `src/views/`，图标与排序补到 `build/plugins/router.ts`。前端细节见 `frontend/AGENTS.md`。
3. **按既有分层写，不新建平行结构。** 前端 `service / typings / store / router / layouts / components / hooks / views / theme`，
   后端 `api → schemas / services → models`。新增文件放到对应层里，不要图省事在页面里直接发请求或定义接口类型。
4. **技术方案从本项目需求推。** 不因为"别的项目这么写"或熟悉度做决定。
5. **改了就要验证。** 交付前跑完下面的检查，并说明跑了什么、结果如何；不写"应该没问题"。
6. **不改用户数据。** 演示/开发库里的记录不要顺手改状态、删记录；测试造成的改动要还原并说明。

## 命令

```bash
# 仓库根目录有 Makefile，日常用这几个；make help 看全部
make db                          # 起数据库并等到 healthy
make api                         # 起后端 127.0.0.1:18080
make web                         # 起前端 localhost:9527
make test && make lint           # 后端 pytest + 结构检查 + ruff

# 不用 make 时的等价命令
cd backend && uv run uvicorn app.main:app --reload --port 18080
cd backend && uv run pytest && uv run ruff check .

# 前端（localhost:9527，开发期 /api 已代理到后端）
# 依赖必须用 package.json 里声明的 pnpm 版本装，本机全局 pnpm 10 装出来的依赖图是错的
cd frontend
npx -y pnpm@12.10.1 install
pnpm dev
pnpm typecheck && pnpm build:test && pnpm lint
pnpm test:e2e
```

默认账号：`admin` / `admin123`。

## 交付前的浏览器检查

> 本项目只有桌面 Web，不适配平板、手机或 390px 窄屏。保留页面不横向溢出的现有兜底，
> 但不新增窄屏专属交互。

登录 → 今日行动 → 台账（筛选/批量/导出）→ 看板拖拽 → 问答 → 周报 → 项目 → 设置三段 → 详情 → 404，
控制台 **0 error、0 warning**；常规桌面视口下确认页面没有横向滚动，宽表格只在表格内部滚动。
其中登录、台账和项目主流程由 `frontend/tests/e2e/` 的 Playwright 用例覆盖；
默认使用 mock API，不会改动本地数据库。

## 文档

| 文档 | 内容 |
| --- | --- |
| [docs/code-standards.md](docs/code-standards.md) | **编码约定唯一来源**：目录结构、分层规则、命名格式、新增页面步骤、已知的坑、检查清单 |
| [docs/design.md](docs/design.md) | 产品边界、数据模型、页面、关键不变量与技术约束 |
| [docs/library.md](docs/library.md) | 资料库状态机、导入、OCR、检索、队列与备份 |
| [README.md](README.md) | 能力清单、启动方式、运行时配置 |
