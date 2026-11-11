# TraceHub 前端

TraceHub 的 Web 前端。

## 技术底座

基于 [SoybeanAdmin](https://github.com/soybeanjs/soybean-admin) v2.3.0（MIT），
只增加 TraceHub 业务页面。

- 目录结构、路由生成、请求层、主题体系和代码风格沿用底座规则。
- 业务页面全部放在 `src/views/`，页面私有模块放在 `src/views/<页面>/modules/`。
- 多标签页、主题抽屉、水印、菜单搜索、i18n 和权限能力保持可用。

目录结构和编码约定见 [../docs/code-standards.md](../docs/code-standards.md)。

## 本地开发

```bash
npx -y pnpm@12.10.1 install
pnpm dev
```

前端运行在 <http://localhost:9527>，开发期 `/api` 已代理到后端 `127.0.0.1:18080`。

> 不要使用全局 pnpm 10 安装依赖，它解析出的依赖图不正确；统一使用项目声明的
> `pnpm@12.10.1`。

## 检查

```bash
pnpm icons:check
pnpm typecheck
pnpm build:test
pnpm lint
```

`pnpm dev` / `pnpm build:test` 会先生成离线图标包；改了源码里的 Iconify 图标后，
执行 `pnpm icons:offline` 并提交 `public/iconify/` 与 `src/constants/offline-icons.json`。

## 目录

```text
src/
├─ service/          请求实例与业务接口
├─ typings/          Api.* / App.* 全局类型与路由类型
├─ store/modules/    app / auth / route / tab / theme / meta
├─ router/           路由守卫与自动生成的路由
├─ layouts/          base / blank 布局与顶栏、侧栏、标签页
├─ components/       common 通用件 / custom 业务件
├─ hooks/            common 通用逻辑 / business 业务逻辑
├─ views/            页面
├─ theme/            设计令牌与 Naive UI 主题覆盖
├─ locales/          中英文文案
└─ styles/           UnoCSS 入口与全局 CSS 变量
```

路由由 `@elegant-router/vue` 扫描 `src/views/` 生成，菜单图标与排序写在
`build/plugins/router.ts` 的 `businessRouteMeta`。

## 许可

SoybeanAdmin 为 MIT 协议，见 [LICENSE](./LICENSE)。
