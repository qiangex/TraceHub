# TraceHub 开发须知

改这个仓库的代码前，先读 **[docs/code-standards.md](docs/code-standards.md)**。
那份文档是编码约定的唯一来源，本文件只强调不能违背的部分。

## 硬规则

1. **只用官方支持的写法。** 不绕框架、不改依赖库源码、不用内部/私有 API。拿不准就查官方文档确认。
2. **按既有分层写，不新建平行结构。** 前端 `service / typings / store / router / layouts / components / hooks / views / theme`，
   后端 `api → schemas / services → models`。新增文件放到对应层里，不要图省事在页面里直接发请求或定义接口类型。
3. **技术方案从本项目需求推。** 不因为"别的项目这么写"或熟悉度做决定。
4. **改了就要验证。** 交付前跑完下面的检查，并说明跑了什么、结果如何；不写"应该没问题"。
5. **不改用户数据。** 演示/开发库里的记录不要顺手改状态、删记录；测试造成的改动要还原并说明。

## 命令

```bash
# 后端（127.0.0.1:18080）
cd backend && uv run uvicorn app.main:app --reload --port 18080
cd backend && uv run pytest && uv run ruff check .

# 前端（localhost:5173，开发期 /api 已代理到后端）
cd frontend && pnpm dev
cd frontend && pnpm typecheck && pnpm build
```

默认账号：`admin` / `admin123`。

## 交付前的浏览器检查

登录 → 待办中心 → 台账（筛选/批量/导出/日历订阅）→ 看板拖拽 → 问答 → 周报 → 项目 → 设置三段 → 详情 → 404，
控制台 **0 error、0 warning**；再用 390px 窄屏确认没有横向滚动、侧栏变抽屉。

## 文档

| 文档 | 内容 |
| --- | --- |
| [docs/code-standards.md](docs/code-standards.md) | **编码约定唯一来源**：目录结构、分层规则、命名格式、新增页面步骤、已知的坑、检查清单 |
| [docs/tech-stack.md](docs/tech-stack.md) | 技术选型与理由 |
| [docs/design.md](docs/design.md) | 产品与交互设计 |
| [README.md](README.md) | 能力清单、启动方式、外部接入配置 |
