# TraceHub 前端

TraceHub 的 Web 前端：需求与整改问题台账。

## 技术底座

这套前端**不是自己搭的壳**，而是直接使用 [SoybeanAdmin](https://github.com/soybeanjs/soybean-admin) v2.3.0（MIT）
作为底座，只往上加 TraceHub 的业务页面。因此：

- 目录结构、路由生成、请求层、主题体系、代码风格都沿用底座自身的规则，不另起一套；
- 业务页面全部收在 `src/views/`，底座其余部分保持原样，将来同步底座更新时冲突面小；
- 底座自带的能力（多标签页、主题抽屉、水印、菜单搜索、i18n、权限）保持可用，没有被裁剪。

技术栈与编码约定见仓库根目录的 [../docs/tech-stack.md](../docs/tech-stack.md) 与
[../docs/code-standards.md](../docs/code-standards.md)。

## 开发

```bash
# 依赖：必须用项目声明的 pnpm 版本（package.json 的 packageManager 字段）
npx -y pnpm@12.10.1 install

# 开发服务器 http://localhost:9527，/api 已代理到后端 127.0.0.1:18080
pnpm dev

# 类型检查 / 构建 / 风格
pnpm typecheck
pnpm build:test
pnpm lint
```

> 本机全局 pnpm 若是 10，**不要**直接拿它跑 `install`：它解析出的依赖图是错的
> （会把 `vite` 装成真正的 `vite@8`，而不是底座要求的 `@voidzero-dev/vite-plus-core`，
> 于是 `vite.config.ts` 类型报错）。`.npmrc` 里关掉了 pnpm 的自动版本切换，
> 所以涉及依赖变更时统一走 `npx -y pnpm@12.10.1 install`。

账号由后端 `python -m app.bootstrap` 按 `BOOTSTRAP_ADMIN_*` 创建；示例值为
`admin` / `admin123`，创建后可在系统管理中动态调整角色和权限。

## 目录

```
src/
├─ service/          唯一的请求实例 + 按业务域拆的接口函数
├─ typings/          全局类型：Api.* 与 App.* 命名空间、路由类型
├─ store/modules/    app / auth / route / tab / theme / meta（项目·标签·成员字典）
├─ router/           路由守卫 + elegant 目录下自动生成的路由表
├─ layouts/          base-layout / blank-layout 与顶栏、侧栏、标签页等模块
├─ components/       common（通用件）/ custom（TraceHub 业务件）
├─ hooks/            common（通用）/ business（台账业务逻辑）
├─ views/            页面；页面私有模块放 views/<页面>/modules/
├─ theme/            设计令牌（settings.ts）与 Naive UI 主题覆盖
├─ locales/          中英文文案
└─ styles/           UnoCSS 入口与全局 CSS 变量
```

路由由 `@elegant-router/vue` 扫描 `src/views/` 自动生成，菜单图标与排序写在
`build/plugins/router.ts` 的 `businessRouteMeta` 里。

## 许可

底座 SoybeanAdmin 为 MIT 协议，见 [LICENSE](./LICENSE)。
