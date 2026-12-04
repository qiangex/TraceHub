# TraceHub 开发须知

改这个仓库的代码前，先读 [docs/standards.md](docs/standards.md)。
本文件只保留不能违背的协作规则；命令、文档导航和排障步骤不在这里重复。

## 硬规则

1. **只用官方支持的写法。** 不绕框架、不改依赖库源码、不用内部/私有 API。拿不准就查官方文档确认。
2. **前端以 SoybeanAdmin 为底座，照它的规则写。** 不自己另起一套结构、不手改自动生成的路由文件；
   业务页面放 `src/views/`，图标与排序补到 `build/plugins/router.ts`。前端细节见
   `frontend/README.md` 和 `docs/standards.md`。
3. **按既有分层写，不新建平行结构。** 前端沿用 `service / typings / store / router / layouts / components / hooks / views / theme` 等现有分层，
   后端调用方向为 `api → services → models`，`schemas` 用于两端输入输出。新增文件放到对应层里，
   不要图省事在页面里直接发请求或定义接口类型。
4. **技术方案从本项目需求推。** 不因为"别的项目这么写"或熟悉度做决定。
5. **改了就要验证。** 验证范围见[验证门禁](docs/development.md#验证门禁)。
6. **保护用户数据。** 复测只操作专用测试记录。按用户要求保留带标记的测试数据，并在交付时列出。
7. **按新建项目开发。** 直接维护当前 API、数据库模型和初始化迁移。已经确认无现行用途的旧接口、别名、兼容分支和历史部署步骤可直接删除。

## 开发与交付

- 本地环境、启动、迁移、后台任务和测试命令只看
  [docs/development.md](docs/development.md)。
- 交付前必须执行[验证门禁](docs/development.md#验证门禁)，并报告实际执行的命令和结果；
  不要省略检查，也不要写“应该没问题”。
- 前端改动还要完成[浏览器检查](docs/development.md#浏览器检查)。
- 生产部署、升级、备份和故障处置只看
  [docs/operations.md](docs/operations.md)。

项目概览和完整文档导航见根 [README.md](README.md)。
