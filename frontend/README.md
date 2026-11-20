# TraceHub 前端

TraceHub 的桌面 Web 前端，基于 [SoybeanAdmin](https://github.com/soybeanjs/soybean-admin)
v2.3.0（MIT）搭建，只增加 TraceHub 业务页面。

本文负责前端底座、路由生成、请求层、E2E 和生产构建入口。
本地环境和通用命令见 [development.md](../docs/development.md)，编码约定见
[standards.md](../docs/standards.md)，生产部署和运维见 [operations.md](../docs/operations.md)。

## 1. 技术底座

- Vue 3 + TypeScript + Vite + Naive UI + UnoCSS。
- 路由由 `@elegant-router/vue` 扫描 `src/views/` 生成，不手改生成文件。
- 请求层、主题、多标签页、水印、菜单搜索、i18n 和权限能力沿用底座实现。

## 2. 本地开发

完整环境准备和启动顺序见 [development.md](../docs/development.md#日常启动)。
依赖安装必须使用 `package.json` 声明的 `pnpm@12.10.1`，不要使用不匹配的全局
pnpm 版本。开发期请求走 `/proxy-default`，由 Vite 转发到
`http://127.0.0.1:18080/api/v1`。

## 3. 目录与页面

目录、分层和命名规则以 [standards.md](../docs/standards.md#2-项目结构) 为准。
业务页面统一放在 `src/views/`；页面入口是 `views/<页面>/index.vue`，详情页使用
`<资源单数>/[id].vue`。页面私有组件和 TS 跟页面放在同一目录下，页面样式放
`src/styles/pages/`。

## 4. 页面与路由

elegant-router 会扫描 `src/views/` 生成 `src/router/elegant/`，该目录是生成物，
不能在代码里手改。新增页面按以下顺序处理：

1. 新建 `src/views/<路由名>/index.vue`；分组目录不放 `index.vue`。
2. 在 `build/plugins/router.ts` 的 `businessRouteMeta` 补图标和排序。
3. 在 `src/locales/langs/zh-cn.ts` 和 `en-us.ts` 补 `route.<路由名>` 文案。
4. 详情页补 `hideInMenu`、`activeMenu`，必要时补 `singleTab` 和 `menuKeys`。

路由名和菜单 key 使用下划线形式，例如 `views/ledger/items/index.vue` 对应
`ledger_items`，公开 URL 仍是 `/ledger/items`。需要重新生成路由时执行
`pnpm gen-route`。更细的路由、请求和样式规则见
[standards.md](../docs/standards.md#4-前端规范)。

## 5. 请求与图标

- 请求实例、接口函数和类型的写法以
  [standards.md](../docs/standards.md#42-请求与类型) 为准。
- 图标统一使用 `<SvgIcon icon="mdi:xxx" />`。
- 新增图标后执行 `pnpm icons:offline`，并提交 `public/iconify/` 与
  `src/constants/offline-icons.json`。

## 6. 检查与测试

完整验证命令、首次安装浏览器和浏览器检查清单见
[development.md](../docs/development.md#验证门禁)。
E2E 默认使用 mock API，不依赖本地数据库；需要验证真实登录和接口链路时运行
`pnpm test:e2e:real`，只指向开发或测试环境。

## 7. 生产构建

```bash
pnpm build
```

构建使用 `.env.prod`，请求前缀为 `/api/v1`。将 `dist/` 交给静态服务器托管，
并确保 `/api/v1` 反向代理到后端；`frontend/Dockerfile` 已经把这套静态托管 +
反向代理打包成镜像，`docker compose --profile web up -d` 可直接使用。两种托管
方式的取舍和生产配置见 [operations.md](../docs/operations.md#前端托管)。

运维附件的 Word / Excel / PowerPoint 预览由 File Viewer 在浏览器内完成。
`@file-viewer/vite-plugin` 会在开发和构建时把 Worker/WASM 资源复制到
`public/file-viewer/` 和 `dist/file-viewer/`；发布时必须整体发布 `dist/`，
不能只复制 `index.html` 和 `assets/`。`public/file-viewer/` 是生成物，不提交到 Git。

## 8. 许可

SoybeanAdmin 为 MIT 协议，见 [LICENSE](./LICENSE)。
