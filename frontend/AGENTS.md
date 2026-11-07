# TraceHub 前端开发须知

这个目录是 **SoybeanAdmin v2.3.0 底座 + TraceHub 业务页面**。
编码约定的唯一来源是仓库根目录的 [../docs/code-standards.md](../docs/code-standards.md)，
这里只列底座带来的、改代码时必须知道的几条。

## 底座规则优先

1. **照底座的写法写。** 需要参考时看底座自己的实现（`src/layouts`、`src/store`、`packages/*`），
   不要凭别的项目或旧版 TraceHub 的印象造新结构。
2. **不绕框架。** 只用 Vue 3 / vue-router / Pinia / Naive UI / UnoCSS / elegant-router 的官方用法，
   不改 `node_modules`、不 import 内部文件、不为了「临时跑通」写 hack。
3. **路由是生成的，不要手写。** `src/router/elegant/` 下的文件由 `@elegant-router/vue` 扫描
   `src/views/` 生成，手改会在下次 dev/build 时被覆盖。要加页面就加 `src/views/<name>/index.vue`，
   图标与排序补到 `build/plugins/router.ts` 的 `businessRouteMeta`。
4. **自动导入不用手写 import。** Naive UI 组件、`src/components` 下的组件、`src/hooks`、`src/utils`
   在 `.vue` 模板里由 unplugin 自动注册；但在 `.ts` 文件里必须显式 import。

## 依赖安装

```bash
npx -y pnpm@12.10.1 install   # 必须用 package.json 里声明的 pnpm 版本
```

本机全局 pnpm 10 解析出的依赖图是错的（`vite` 会被装成真 `vite@8`），**不要**用它 install。

## 提交前必须跑

```bash
pnpm typecheck && pnpm build:test && pnpm lint && pnpm test:e2e
```

再按根目录 AGENTS.md 的浏览器清单实测一遍，控制台要 0 error、0 warning。
`test:e2e` 默认使用 mock API；需要验证真实后端时先启动 `make db && make api`，
再运行 `pnpm test:e2e:real`。

## 提交信息

沿用底座的 Conventional Commits 约定：`<type>(<scope>): <subject>`，
scope 用仓库实际的模块名（`views` / `components` / `hooks` / `service` / `store` / `locales` / `deps` …），
类型与 scope 的权威列表在 `packages/scripts/src/locales/index.ts`。
用 `pnpm commit` 交互式生成，`pnpm sa git-commit-verify` 校验。
