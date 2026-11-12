# TraceHub 开发规范

这份文档是 TraceHub 的**编码约定唯一来源**。新增功能、改页面、加接口都按这里写；
和这里冲突的旧写法，改到哪、修到哪。

产品边界与数据模型见 [design.md](design.md)，资料库子系统的状态、阈值和运维约束见
[library.md](library.md)。

## 目录

- [0. 基本原则](#0-基本原则)
- [1. 项目结构与命名](#1-项目结构与命名)
- [2. 前端规范](#2-前端规范)
- [3. 后端规范](#3-后端规范)
- [4. 注释](#4-注释)
- [5. 新增页面流程](#5-新增页面流程)
- [6. 已知的坑](#6-已知的坑)
- [7. 交付前检查](#7-交付前检查)
- [8. 口径定义](#8-口径定义)

## 0. 基本原则

1. **只用官方支持的写法。** 不绕框架、不改依赖库源码、不用内部或私有 API 做临时绕过。
   拿不准就查官方文档确认，不凭印象写。
2. **从本项目需求推方案。** 不因为“别的项目这么写”或“我更熟”就照搬技术方案和结构。
3. **说了就要验证。** 改完按《交付前检查》执行，不写“应该能跑”。

前端额外加一条：**底座规则优先于个人偏好。** 本文没写到的细节，先看 SoybeanAdmin 自己的实现。

## 1. 项目结构与命名

### 1.1 前端目录

依赖只能从上往下：`views → components / hooks → store / service → typings / utils / enum / constants`。
反向依赖（`utils` import 页面、`service` import 组件）一律不允许。

```text
frontend/src/
├─ main.ts / App.vue        入口与根组件，只做装配，不写业务
├─ service/
│  ├─ request/              唯一的请求实例、拦截器、错误文案与查询参数工具
│  └─ api/                  按业务域拆的接口函数，一个接口一个函数
├─ typings/
│  ├─ api/                  与接口一一对应的类型（Api.* 命名空间），按域拆 .d.ts
│  ├─ app.d.ts              App.* 全局类型（含 i18n schema）
│  └─ router.d.ts           路由 meta 的类型扩展
├─ store/modules/           Pinia store：app / auth / route / tab / theme / meta
├─ router/
│  ├─ elegant/              自动生成的路由表与导入映射，禁止手改
│  ├─ routes/               底座内置路由（登录、403/404/500、根路由）
│  └─ guard/                登录校验、权限、页面标题、标签登记
├─ layouts/
│  ├─ base-layout/          业务页面的整页骨架
│  ├─ blank-layout/         登录、异常页用的空壳
│  └─ modules/              global-header / global-sider / global-menu / global-tab / global-content…
├─ components/
│  ├─ common/               与业务无关的通用件（app-provider、svg-icon、markdown-block…）
│  └─ custom/               与台账业务绑定的组件（item-form-dialog、quick-capture…）
├─ hooks/
│  ├─ common/               底座内置通用 hooks（use-table、use-boolean…）与本地补充
│  └─ business/             业务逻辑，如 use-ledger 管筛选、分页、导出、批量
├─ views/                   页面；私有组件放 <页面>/components/，私有 TS 放 <页面>/modules/
├─ theme/                   设计令牌（settings.ts）、主题变量（vars.ts）与 Naive UI 覆盖
├─ locales/                 中英文文案（langs/zh-cn.ts、langs/en-us.ts）
├─ styles/                  UnoCSS 入口、全局 CSS 与页面级样式（pages/<域>/<页面>.css）
└─ enum/ constants/ utils/  枚举、常量表、纯函数工具
```

### 1.2 后端目录

```text
backend/app/
├─ api/v1/      路由层：唯一出现 HTTP 概念的地方（路径、Query/Depends、状态码）
│  ├─ system/   认证、用户、部门、角色、菜单
│  ├─ ledger/   记录、项目、标签、附件、工时、提醒
│  ├─ library/  资料库与导入任务
│  ├─ ai/       AI 配置、调用审计与智能能力
│  └─ __init__.py 聚合各域路由（域内按资源拆文件，并由域 router.py 汇总）
├─ schemas/     Pydantic 入参出参，按 system / ledger / library / ai 分域
│  └─ common.py
├─ services/    业务逻辑，按 system / ledger / library / ai 分域
│  └─ library/parsing/  资料解析器（md / office / llm …）
├─ models/      SQLAlchemy 2.0 模型，按 system / ledger / library / ai 分域
│  └─ enums.py types.py
├─ core/        config / deps（依赖与权限）/ security / time
├─ db/          base（Base、TimestampMixin、utcnow）/ session
├─ workers/     后台任务（library/ 下按 worker / inline 拆分）
└─ main.py      FastAPI 入口；另有 weekly_report.py 可执行模块
```

调用方向：`api → service → model`，`schemas` 双向使用。路由里不写业务逻辑；
业务判断放 service，需要拒绝时抛 `HTTPException`，service 不返回 `Response`、不自己拼路径。
同一业务的模型、schema、service、route 使用相同的实体名，分别落在对应域的目录里，
不再新增 `*_service.py` 这类平铺文件。

新增实体时按同一顺序落文件：

1. `models/<域>/<实体单数>.py` 定义 ORM 类，并在该域 `__init__.py` 导出。
2. `schemas/<域>/<实体单数>.py` 定义 `<实体>Create / Update / Out / Detail`。
3. `services/<域>/<实体单数>.py` 放业务规则，复杂解析等子能力再建子目录；
   同一域内实体较多时按实体拆文件（如 `library/document.py`、`library/version.py`），
   不再把所有实体堆进一个 `service.py`。
   单个实体职责过多时可改为同名包（如 `services/ledger/item/`），包内按
   `query.py` / `command.py` / `board.py` / `ownership.py` 这类明确职责拆文件，
   并在 `__init__.py` 统一导出，调用方仍只 import `services.<域>.<实体>`。
4. `api/v1/<域>/<资源复数>.py` 定义路由，最后在域 `router.py` 聚合。

`python3 scripts/check_structure.py` 会检查这些顶层目录不再出现平铺业务文件，
并检查后端模块名、单字母变量、`__all__` 导出、页面样式位置、前端组件重名、
组件名与文件名一致性、页面私有组件前缀和 service 动作词；`make lint` 已包含该检查。

### 1.3 命名

前端文件和目录全部使用 **kebab-case**（`quick-capture.vue`、`item-form-dialog.vue`）。

- 页面统一写 `<目录>/index.vue`。
- 页面私有组件与样式以页面主实体名开头：列表页用复数（`items-*`、`documents-*`），
  单条实体用单数（`item-*`、`project-*`、`worklog-*`），资料详情用完整实体名
  （`library-document-*`）。不用 `qa`、`filters` 这类脱离页面就无法判断归属的名字。
  例如 `search/components/search-document-item.vue` 对应
  `styles/pages/search/search-document-item.css`。
- `components/**` 和 `views/**/components/**` 下的组件必须写
  `defineOptions({ name: 'PascalCase' })`，且组件名必须等于文件名的 PascalCase；
  页面入口 `index.vue` / `[id].vue` 不手写组件名，交给路由插件注入。
- composable 写 `use-xxx.ts`。
- store 写 `store/modules/<域>/index.ts`。
- 接口类型写 `typings/api/<域>.d.ts`。
- 带参数的路由文件写 `[id].vue`。

后端表名统一使用 `<域前缀>_<实体>[_<限定词>]`，2–3 段、最多 24 个字符。
域前缀固定为 `sys_` / `ledger_` / `library_` / `ai_`，不新增无前缀的单词表。

- `sys_*` 沿用系统域的单数习惯；其他域用复数实体，例如 `ledger_items`、`library_versions`。
- 域内已经隐含的上下文不要重复，例如用 `library_versions`，不写 `library_document_versions`。
- ORM 类名用单数 PascalCase，域前缀不必搬进类名：`Item` / `Project` / `User`；
  同一域内需要消歧时才带前缀，例如 `LibraryDocument` / `LibraryVersion` / `LibraryImportTask`。
- Python 模块名用 snake_case。模型、schema、service 的文件名用单数实体名（`item.py` / `project.py`），
  API 路由文件用资源集合名（`items.py` / `users.py`）；聚合路由才用 `router.py`。
- schema 按 `<实体><动作>` 命名：`ItemCreate` / `ItemUpdate` / `ItemDetail` / `ItemBrief` / `ItemOut`；
  批量操作写 `ItemBatchUpdateRequest`，状态流转写 `ItemStatusChangeRequest`，不要用含义模糊的 `Request` / `Result`。
- 具有独立域语义的 schema 带域前缀，避免不同模块同名：AI 用 `Ai*`，
  资料导入用 `LibraryImport*`。
- 路由处理函数用 `<动词>_<资源>[_<限定>]`：集合、树、选项、统计都用 `list_*`
  （如 `list_menu_tree` / `list_role_menu_options`）；单资源或单例设置用 `get_*`；
  生成报表、预览清单等构造成果用 `build_*` / `render_*`；主动刷新上游数据用 `refresh_*`。
  不写 `board` / `overview` 这类裸名词。删除类接口统一 `delete_*`，即使业务上是移入回收站；
  回收站语义写在 summary 和 service 里。
- 变量和函数名用 snake_case；布尔值用 `is_` / `has_` / `can_` 开头；
  常量用 UPPER_SNAKE_CASE，跨模块共享时带域前缀（如 `ITEM_CLOSED_STATUSES`）。
- 不用无意义的缩写和单字母变量；`db` / `id` / `url` / `api` / `ai` 等项目内已通用的缩写除外。
  查询关键词统一写 `keyword`，不用 `q`。

## 2. 前端规范

### 2.1 SoybeanAdmin 底座

前端不是自建脚手架，而是直接使用 [SoybeanAdmin](https://github.com/soybeanjs/soybean-admin) v2.3.0
作为底座，只往上加 TraceHub 业务页面。

1. 目录结构、请求层、路由生成、主题体系和代码风格全部沿用底座规则，不另起平行结构。
2. `src/router/elegant/**` 是生成物，`imports.ts` / `transform.ts` / `typings/elegant-router.d.ts`
   一个字都不要手改。只有 `routes.ts` 例外：它由扫描结果 merge 现有文件，
   框架从目录推不出来的字段（`layout.blank` / `hideInMenu` / `keepAlive`）可以写在这里，
   每轮生成会保留。
3. 业务增量只落在这几处：`src/views/`、`src/components/custom/`、`src/hooks/business/`、
   `src/service/api/`、`src/typings/api/`、`src/store/modules/meta/`，以及
   `build/plugins/router.ts` 的菜单元信息。
4. 必须改底座文件时改在明面上，并在文件里留一句“为什么改”，方便同步上游时定位冲突。
5. 不裁剪底座能力。多标签页、主题抽屉、水印、菜单搜索和 i18n 保持可用，不要为了页面简单而注释掉。

底座内置登录页是唯一的结构例外：`views/_builtin/login/modules/` 保持 SoybeanAdmin 上游目录，
不按业务页面的 `components/` / `modules/` 规则重排，避免同步上游时产生无意义冲突。

### 2.2 请求与接口类型

请求只能走 `service/api`：

- 页面和组件不 import axios，`request(` 只允许出现在 `service/api/*`。
- 一个接口一个导出函数，按真实动作命名，不写 `fetchGetXxx` 这类双动词。
- 读取用 `fetchXxx`；下载用 `downloadXxx`；导出用 `exportXxx`；
  主动从上游刷新数据用 `refreshXxx`；新增、更新、删除、状态流转分别用
  `createXxx` / `updateXxx` / `deleteXxx` / `changeXxx`。
- 非 GET 的业务动作直接写动作：`login` / `logout` / `uploadXxx` / `retryXxx` /
  `commitXxx` / `resolveXxx` / `mergeXxx` / `splitXxx`，不要为了统一而套 `fetch`。
- 列表用 `fetchXxx`，按 id 取单条详情用 `fetchXxxDetail`；不要让一个函数名同时表示列表和详情。
- 类型按实体角色命名：单一实体的命名空间用列表项 `ListItem`、详情 `Detail`、
  下拉精简项 `Brief`、新建 / 更新入参 `CreatePayload` / `UpdatePayload`。
  同一命名空间有多个实体时保留实体名，避免 `ListItem` 指代不清，例如
  `Api.Library.Document`、`Api.Library.Version`。具名操作才用 `CommitPayload`、
  `ResolvePayload` 这类专用后缀。命名空间内不再重复实体名（写 `Api.User.Detail`，不写 `Api.User.User`）。
- 后端是标准 REST：HTTP 状态码即结果，响应体就是数据本身，没有 `{ code, data }` 信封。
- 请求实例是 `createFlatRequest`，每个调用返回 `{ data, error, response }`；
  用 `const { data, error } = await fetchXxx()` 解构，`error` 为 `null` 才算成功。
- 查询参数一律用 `toQueryParams()` 收口：空值丢弃，数组转重复参数。
- 下载接口显式声明 `request<Blob, 'blob'>({ ..., responseType: 'blob' })`，
  文件名从 `content-disposition` 取（`parseFilename`）。
- 401、FastAPI `detail` 文案和错误去重已经在 `service/request/index.ts` 的拦截器里处理，
  页面不要再包一层 try/catch 去弹提示。

```ts
// service/api/item.ts
export function fetchItemDetail(id: number) {
  return request<Api.Item.Detail>({ url: `/ledger/items/${id}`, method: 'get' });
}
```

接口类型只写在 `typings/api`：

- 新增类型补到 `typings/api/<域>.d.ts`，不在页面里重新定义。
- 这些文件是全局声明（`declare namespace Api { ... }`），页面直接用 `Api.Item.ListItem`，不写 import。
- 后端加字段只改 `typings/api/` 一处，不在页面里维护另一份同名结构。

```ts
// typings/api/tag.d.ts
declare namespace Api {
  namespace Tag {
    interface ListItem {
      id: number;
      name: string;
      color: string;
    }
  }
}
```

### 2.3 Store 与共享数据

- 用 `defineStore(SetupStoreId.Xxx, () => { ... })` 的 setup 写法，id 统一登记到
  `enum/index.ts` 的 `SetupStoreId`，不写散字符串。
- 每个 store 都暴露 `resetStore()`，登出或切换用户时按顺序重置。
- 项目、标签、成员这类全局字典放 `meta` store，页面不要各自请求。
  维护操作（新增标签、停用成员）完成后调用 `metaStore.load(true)`，让其他页面拿到新字典。
- `auth` store 只负责登录态、令牌、菜单路由键和按钮权限码。页面不解析 token，
  不把固定账号或固定角色名当作权限判断。

### 2.4 路由、菜单与 i18n

新增页面不是手写路由表，而是按目录和元信息生成：

| 目标 | 做法 |
| --- | --- |
| 一级页面 | 建 `src/views/<name>/index.vue` → 路由名 `<name>`，路径 `/<name>` |
| 二级页面 | 建 `src/views/<父>/<子>/index.vue`，或用 `views/<父>_<子>/index.vue` 命名 → 路径 `/父/子` |
| 详情页 | 建 `src/views/<名>/[id].vue` → 路径 `/<名>/:id` |
| 菜单图标 / 排序 / 是否进菜单 | 补 `build/plugins/router.ts` 的 `businessRouteMeta` |
| 菜单名、标签页名、浏览器标题 | 在 `locales/langs/zh-cn.ts` 与 `en-us.ts` 的 `route` 表补 `route.<路由名>` |

关键规则：

- 两级路由靠名字里的 `_` 分隔。`views/system/tag/` → `system_tag`，再转换成 `sys_tag`。
  带下划线的父路由没有页面时框架也会造节点，必须给它 `hideInMenu: true`。
- 详情页用单数资源目录，避免多词目录被 elegant-router 再拆一层：
  `views/ledger/item/[id].vue` 生成 `ledger_item`，再在 `routePathTransformer` 里映射到
  `/ledger/items/:id`；列表页则用复数目录 `views/ledger/items/index.vue`。
- 加页面必须同时补 i18n。缺 key 会在控制台报 `Not found 'route.xxx' key`，菜单也会显示成 key。
- 详情页不占菜单位置：配 `hideInMenu: true` 和 `activeMenu: '列表页路由名'`。
- 免登录、外链和异常页改 `router/routes/builtin.ts`，并在 `meta` 上标 `constant` / `hideInMenu`。
- 纯分组目录（`ledger` / `library` / `summary` / `system`）不放 `index.vue`，只当父菜单；
  分组本身也要在 `businessRouteMeta` 里给 `icon` / `order`。
- 菜单按工作流分层，目录即分组：`views/ledger/items/index.vue` → `ledger_items`。
- 一级菜单用 2–4 个字概括工作流，叶子页用“名词 + 用途”。
  同一分组内按主数据在前、业务数据在后；分组之间按入口 → 检索 → 台账 → 资料库 → 报表 → 系统管理。
- 改了 `businessRouteMeta` 的 `order` / `icon`，已存在的路由不会自动变化，
  还要同步改 `src/router/elegant/routes.ts` 对应条目。
- 改了分组或路由名，所有 `{ name: 'xxx' }` 跳转都要跟着改（`router.push`、`RouterLink`、
  `hooks/business/*`）。漏一处就是运行时报“找不到路由”。

### 2.5 组件与 hooks

组件按复用范围分三层：

- `components/common/`：与台账业务无关的通用件。
- `components/custom/`：与业务绑定、且会被多个页面使用的组件。
- `views/<页面>/components/`：只被一个页面使用的 Vue 组件，例如 `ledger/items/components/items-filter-bar.vue`。
- `views/<页面>/modules/`：只被一个页面使用的纯 TS 逻辑，例如
  `ledger/items/modules/table-columns.ts`；这里不放 `.vue` 文件。

组件约定：

- 不直接改 props。筛选面板这类“子组件改父状态”的场景统一抛 patch 事件，
  props 只读。
- 项目、成员、标签等全局字典和 `ITEM_*` 常量，从 `meta` store、`constants/item` 取，
  不让页面逐层传 `options`。页面只传当前屏独有的状态（如 `filters`、选中数）。
- 批量修改使用“本地草稿 + 一个 `submit` 入口”：控件 change 只更新草稿，
  用户提交后由页面确认并一次请求，不在 change 时自动发请求。
- 自定义事件声明写 camelCase，模板监听用 kebab-case：
  `defineEmits<{ switchView: ... }>()` 配 `@switch-view`。

逻辑按复用范围放 hooks：

- `hooks/common/`：跨页面的通用逻辑。底座已有 `useTable` / `useBoolean` / `useLoading`，缺什么补什么。
- `hooks/business/`：具体业务逻辑，文件名统一 `use-xxx.ts`，例如 `use-ledger` 管筛选、分页、导出和批量。
- 页面组件只负责界面和事件。同一个页面出现第二处 `try/finally` 时，考虑抽 hook。
- 列表“什么时候重新查库”只能有一个触发点。把所有条件合成序列化快照 `queryKey`，
  只留一个 watcher；不要既 watch 字段又随手 `await reload()`，否则一次操作会打两次接口。

### 2.6 交互反馈与页面骨架

消息和确认统一走 `window.$message` / `window.$dialog`：

```ts
window.$message?.success('已保存');
window.$dialog?.warning({
  title: '删除记录',
  content: `确认删除 ${item.code}？`,
  positiveText: '删除',
  negativeText: '取消',
  onPositiveClick: async () => { ... }
});
```

- 两个实例由 `components/common/app-provider.vue` 注入，非组件代码（拦截器、hook）也能用。
  页面里不要使用 `useMessage()` / `useDialog()`。
- 确认按钮文案是「确认」，和 Naive UI 中文 locale 一致，不写「确定」。
- 加载态用 `useLoading()` 的 `startLoading` / `endLoading`，布尔开关用 `useBoolean()`。
- 主页面用 `<PageHeader>`，标题可选；只把视图、范围、统计等上下文放 `#left`。
  标签页和面包屑已经说明位置，默认不重复写 `title`。
- 列表页的操作按钮统一和查询条件放在同一行并靠右，不放 `<PageHeader>` 或页面顶部。
  条件过多时允许自然换行；不要单独加表格标题行。
- 新建、编辑等偶发表单收进弹窗，例如 `system/tag/components/tag-form-dialog.vue`。

### 2.7 主题、UnoCSS 与桌面布局

主题令牌只有一份：`src/theme/settings.ts`（主色、圆角、布局尺寸）。
`src/theme/vars.ts` 从它推导 UnoCSS 主题变量；`src/styles/css/global.css` 定义语义色 CSS 变量
（`--th-panel` / `--th-ink` / `--th-line` / `--th-danger` …）。

- 只有全站一致的才进全局令牌表（`theme/settings.ts`、`global.css`、`uno.config.ts`）。
- 页面级样式放在 `src/styles/pages/<域>/<页面>.css`，由页面用 `<style src="@/styles/pages/...">` 引入；
  页面私有组件的成套样式可放在同目录的 `<页面>-<组件>.css`，由组件自己用 `<style src>` 引入；
  只有组件自身结构和状态使用的短样式才保留在组件 `<style scoped>` 里。
- 单页专属配色写在对应页面样式文件中，令牌挂在页面根节点上，只在页面内部继承。
  深浅色各写一套（`.dark .th-page { … }`），组件里只写 `var(--th-page-xxx)`，不写 `dark:` 分支。
- 页面不写死十六进制色值，用语义类（`text-ink` / `bg-panel` / `border-line` / `text-muted`）
  或 CSS 变量。
- 卡片统一用 `card` / `card-pad` shortcut，不自己拼圆角边框。

UnoCSS 约定：

- 语义色只走主题里登记过的名字（`text-ink`、`bg-sunken`、`border-danger`…）。
- 单位写全：`mb-16px`、`text-13px`、`rd-8px`、`gap-8px`，不用 Tailwind 的 `mb-4` 语义。
- 常用骨架用 shortcut：`card`、`card-pad`、`field-label`。
- 深色模式用 `dark:` 前缀或语义变量，不写 `.dark .xxx` 选择器。

桌面优先，不适配窄屏：

- 本项目只有桌面 Web；平板、手机和 390px 窄屏不是设计、实现或验收目标。
- 保留现有兜底：窗口缩窄时页面本身不出现横向滚动，宽表格只在表格容器内部横向滚动。
- 不再新增窄屏专属交互，不为窄屏补断点样式、移动分页、侧栏抽屉定制或小屏弹窗布局。
- 底座已有的响应式行为可以保留，但不作为验收项；新代码遇到冲突时按桌面体验取舍。

### 2.8 Vue 写法与自动导入

- 使用 Vue 3 `<script setup lang="ts">` + Composition API，不写 Options API，不用 `this`。
- props 用 `defineProps<{ item: Api.Item.ListItem }>()`；emits 用
  `defineEmits<{ saved: [id: number] }>()`；双向绑定用 `defineModel<boolean>({ required: true })`。
- 导入顺序：Vue / 第三方 → 空一行 → `@/` 绝对路径。
- 格式交给工具：`pnpm fmt`（oxfmt）+ `pnpm lint`（oxlint + eslint，带 `--fix`）。
  不手工对齐，不提交“只差格式”的整文件改动。

自动导入边界：

- `.vue` 模板里，Naive UI 组件、`src/components/**`、`src/hooks`、`src/utils` 由 unplugin 自动注册，
  不写 import。
- `.ts` 文件（列定义、hook、service）必须显式 import。
- 图标统一用 `<SvgIcon icon="mdi:xxx" />`；在 `.ts` 里使用图标要显式
  `import SvgIcon from '@/components/common/svg-icon.vue'` 再用 `h()` 渲染。
- 离线图标由 `frontend/scripts/generate-offline-icons.mjs` 在 dev/build 前生成：
  图标名必须先在源码里以 `prefix:name` 字面量出现，再执行 `pnpm icons:offline`。
  生成物包括 `public/iconify/*.json` 与 `src/constants/offline-icons.json`，两者随代码提交。
- `pnpm icons:check` 在 CI 校验生成物是否最新；源码出现未知图标名时构建直接失败，不静默跳过。
- 菜单图标来自后端配置，默认只允许离线包内图标；配置 `VITE_ICONIFY_URL` 时按远程图标源校验格式。
  路由应用菜单图标前也会校验，旧数据中的未知图标会退回静态路由图标，不能让它渲染成空白。

### 2.9 模板与单根节点

- HTML 属性写完整值。裸写 `<div draggable>` 会编译成 `draggable=""`，浏览器判定不可拖拽；
  必须写 `<div draggable="true">`。
- 外链的 `target="_blank"` 要配 `rel="noopener noreferrer"`。
- 页面必须只有一个根元素。多个并列根元素或根元素前后的模板注释都会让根节点变成 Fragment。
  `@vue/compiler-sfc` 默认保留注释，注释也会编译成真实节点。
- `layouts/modules/global-content` 的 `<Transition mode="out-in">` 从根节点取退出回调。
  根节点是 Fragment 时拿不到回调，`isLeaving` 不回位，切页后内容区整片空白且不报错。
- 弹窗、抽屉这类 teleport 节点写在根节点内部；模板注释也放进根节点内部。

### 2.10 页面默认标准

以下是所有业务页面的默认验收线，新增或修改页面时直接按这里做：

1. **页面骨架**：主页面用 `<PageHeader>`，标题可选；上下文放 `left`，不在页面顶部放操作按钮。
   列表页可以省略 `<PageHeader>`，把快捷视图、范围和计数放进卡片头部；操作按钮和查询条件同一行，
   偶发表单收进弹窗。
2. **列表页容器**：一页一张大卡片，卡片 `flex-1` 撑满内容区；内部依次是查询条（含操作按钮） /
   表格 / 分页器。不单独放表格标题行；表格外层留 `px-16px`、细描边和圆角，
   分页器与表格之间留 `12px` 左右间距。
3. **表格**：有列分隔线、跨页连续序号；需要排序且接口支持的字段用表头点击排序；
   表头和正文的对齐用列上的 `align` / `titleAlign` 控制，标题列表头居中、正文左对齐，其他列默认居中；
   操作列固定在右侧；
   宽表格只在表格容器内部横向滚动，页面本身不能被撑出横向滚动。
4. **查询条**：不显示字段标签，用 placeholder 说明每个条件，并补 `aria-label`；
   操作按钮靠右放在同一行，条件多时自然换行；下拉筛选有搜索、清空和正确的重置禁用态；
   筛选变化后自动查询，不额外放刷新按钮；
   排序只保留表头一种入口，不再额外摆排序下拉。
5. **长内容**：时间线、日志、附件、汇总列表、详情正文等不能无限向下增长，
   设固定 `max-height` 并在内部滚动；滚动区域同时处理长单词和长链接换行。
6. **弹窗**：默认单栏；宽度用 `min(目标宽度, calc(100vw - 32px))`，高度不超过视口；
   内容区独立滚动，底部“取消 / 保存”固定可见。字段布局按桌面设计，不为窄屏单独调整。
7. **确认**：编辑保存、结束 / 重新打开记录、批量修改、删除、停用账号、文档确认入库等
   会改变业务数据的动作要先确认；查看、复制、切换筛选不弹确认。
   批量操作必须先在本地组合成草稿，由用户一次提交，不能在每个控件 change 时自动发请求。
8. **入口**：数据表格只有明确入口（标题文字、详情按钮）进入详情，不能整行点击；
   危险操作和详情入口不能相互误触。
9. **桌面布局**：按常规桌面分辨率检查；页面不能被内容撑出横向滚动，宽表格只在表格内部滚动。
   不要求平板或窄屏布局。

### 2.11 Naive UI

- 组件默认 `width: 100%`，固定宽度用宽度类或 inline style：
  `<NSelect class="w-148px" />`；弹窗宽度、表格列宽用组件自带的 `width` / `minWidth`。
- 表格用底座封装的 hooks，不要裸用 `NDataTable` 的分页：
  `useNaivePaginatedTable({ api, transform, columns, ... })`。`transform` 的入参是
  整个 `{ data, error, response }`，列表映射写在 `hooks/common/table.ts`。
- 分页状态只有一份。表格的 `pagination.pageSize` 会被接口返回的 `pageSize` 回写，
  页面不要再维护第二份 page/pageSize，否则两边对不上会多打一次接口。
- 调整每页条数用 `paginationProps: { pageSizes: [...] }`，不另存第二份。
- 表格外观只用 `NDataTable` 的官方属性：`size`、`bordered`、`single-line`、`flex-height`、
  `pagination`、`scroll-x`，以及列上的 `align`、`titleAlign`、`width`、`minWidth`、`fixed`、
  `render`、`sorter` 等。不要在页面里写 `.n-data-table-th` / `.n-data-table-td` 这类内部结构 CSS。
- 不在页面里重复定义 `tableThemeOverrides`。全局表格边框色统一在
  `src/store/modules/theme/shared.ts` 的 `getNaiveTheme` 中通过 `DataTable.borderColor` 配置。
- `scroll-x` 按列宽计算，不写死魔法数字：
  `columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)`。

## 3. 后端规范

### 3.1 路由、权限与数据范围

- 依赖注入统一用 `Annotated`：`DbSession` / `CurrentUser`，以及 `require_menu_access()` /
  `require_permission()` 生成的权限依赖，定义在 `core/deps.py`。不在函数体里手写角色判断。
- 页面加载、直接 URL 和页面级接口按 `sys_user_role → sys_role_menu → sys_menu` 判断；
  按钮级接口按 `sys_menu.perms` 判断。没有管理员账号或内置角色直通，
  所有权限只来自用户角色与角色菜单关系。
- 权限码只在后端 `core/permissions.py` 定义；路由和 service 引用常量，不写字面量。
  前端镜像名放在 `constants/permissions.ts`，页面按钮判断同样引用常量。
- 角色权限分配树只返回操作者可授予的菜单及父链；保存时仍要在后端复核，不能只靠前端隐藏。
- 菜单“父子联动”开启时，勾选父节点会级联到全部子节点；已有独立勾选的授权必须按独立模式回显，
  避免打开弹窗后保存时扩大权限。
- 记录、工时、统计、提醒等业务查询统一通过 `core/data_scope.py` 应用角色数据范围，
  不能只做菜单鉴权而漏掉数据范围。
- 查询参数写成 `Annotated[int | None, Query(description="...")]`，中文说明会进 `/docs`。
- 筛选条件多的列表接口，把参数收成 `@dataclass` 再用 `Depends` 转换
  （见 `api/v1/ledger/items.py` 的 `ItemFilters`）。
- 分页统一用 `Page` 容器（`schemas/common.py`），每页上限 200。
- 路由不写业务逻辑；业务判断放 service，需要拒绝时抛
  `HTTPException(status_code=..., detail="中文可读文案")`。
- `tests/test_api_contract.py` 双向校验前端 service 与后端路由：前端不能调用不存在的接口，
  后端也不保留没有前端调用的业务接口（`/health` 除外）。删除路由时同时清理前端 service、
  schema、service 函数和测试，不留无人使用的接口与导出。

```python
@router.get("", response_model=Page[ItemBrief], summary="记录列表")
def list_items(db: DbSession, user: CurrentUser, filters: FiltersDep, page: PageParam = 1) -> Page[ItemBrief]:
    ...
```

### 3.2 Schema 与模型

- schema 命名见《命名》一节。约束写在 `Field(min_length=..., max_length=...)` 上，不靠业务代码兜。
- 出参模型用 `model_config = ConfigDict(from_attributes=True)`，从 ORM 直接转换。
- SQLAlchemy 用 2.0 风格：`Mapped[...] / mapped_column(...)`，不用 `Column` 定义 ORM 字段
  （多对多关联表除外）。
- 时间戳统一继承 `TimestampMixin`，不各表自己写 `created_at`。
- JSON 字段用 `sqlalchemy.dialects.postgresql.JSONB`，项目只有 PostgreSQL 一个方言。
- 外键删除行为显式声明（`ondelete="SET NULL"` / `"CASCADE"`）。

### 3.3 迁移

- 表结构只通过 Alembic 变更：`uv run alembic revision --autogenerate -m "..."`，禁止 `create_all`。
- `0001_initial_schema.py` 是唯一的初始化基线，包含完整表结构和默认数据；后续结构变更从 `0002` 开始追加。
- `alembic/versions` 不参与 ruff 检查，自动生成的文件不手改风格。

### 3.4 时间

- 数据库时间列统一 UTC 且不带时区（`db/base.py` 的 `utcnow`）。
- 页面说的“今天 / 本周”是本地日历日，由 `TIMEZONE`（默认 `Asia/Shanghai`）决定。
- 两者换算只能走 `core/time.py`（`local_today` / `local_day_bounds` / `to_local_date`）。
- 禁止业务代码直接使用 `date.today()`，否则东八区凌晨 0–8 点的记录会被算到前一天。

### 3.5 异常与返回

- 标准 REST：HTTP 状态码即结果，响应体直接是数据，不包 `{ code, data }` 信封。
- 异常用 `HTTPException(status_code=..., detail="中文可读文案")`。`detail` 会直接展示给用户，
  必须写成人话。
- 文案用中文、面向使用者（如“记录不存在”），不写英文内部错误。

### 3.6 文件存储

- 数据库只存相对对象键，不存绝对路径，也不把用户文件名拼进路径。
- 附件、资料正式文件、暂存和临时文件按 `app/core/storage.py` 的键生成器分域存放；
  永久数据与可清理数据不能混在同一目录。
- 业务层只调用 `get_storage()` 返回的存储接口，不直接读写 `settings.storage_dir`。
- 原文件和可重建的 `preview.*` / `searchable.pdf` 分开；删除派生文件不能影响原件。
- 新增存储结构要同时补下载/预览、清理和备份说明；新建阶段不保留旧对象键兼容。

### 3.7 风格、文档与测试

- ruff：`line-length = 120`、`target-version = py312`、规则 `E/F/I/UP/B`，提交前必须通过。
- 每个模块、每个函数写一句中文 docstring 说明用途。
- 改行为就要补或改 `tests/test_*.py`，接口行为用 TestClient 测。
- 列表服务新增关系字段时先确认加载策略，并在 `tests/test_query_budget.py` 补/收紧 SQL 查询预算；
  列表条数增长不能让查询次数跟着增长。

## 4. 注释

- 用中文，只写“为什么”，不写“做了什么”。
- 反直觉的取舍、绕开的坑、口径定义（如“未闭环 = 总数 - 已完成 - 不做”）必须留一句。
- 长列表、多分支前可以有一行导读，不逐行注释。
- 模板里同样按这个尺度：`class` 已经说明的排版和结构不注释；
  只有“为什么是这个结构/颜色”和口径才留。函数名说得清的事，不写 JSDoc。

## 5. 新增页面流程

1. **类型**：在 `typings/api/<域>.d.ts` 补 `Api.<域>.*`（全局命名空间，不写 import）。
2. **接口**：在 `service/api/<域>.ts` 加函数（一个接口一个函数），并从 `service/api/index.ts` 导出。
3. **页面**：建 `views/<页面>/index.vue`，私有组件放 `views/<页面>/components/`，
   纯 TS 模块放 `views/<页面>/modules/`；
   分组页面写到 `views/<分组>/<页面>/index.vue`，分组目录本身不放 `index.vue`。
4. **文案**：在 `locales/langs/zh-cn.ts` 与 `en-us.ts` 的 `route` 表补 `route.<路由名>`。
5. **菜单元信息**：在 `build/plugins/router.ts` 的 `businessRouteMeta` 补 `icon` / `order`；
   详情页补 `hideInMenu` 和 `activeMenu`。
6. **页面骨架**：用 `<PageHeader>` 只放上下文，默认不写 `title`；列表操作按钮放表格上方工具栏，
   新建 / 编辑表单写成 `components/xxx-form-dialog.vue` 弹窗。
7. **权限**：页面加载和直接 URL 访问由 `meta.menuKey`（或 `menuKeys`）对应菜单授权控制；
   按钮显隐和接口校验使用菜单表权限码（如 `system:user:add`）。不把路由写死成 `roles: ['admin']`。
8. **菜单和标签页**：`src/router/elegant/**` 由 dev/build 自动生成，标签页标题跟随路由。
   只有 `activeMenu` 这类字段会沿用旧值，改名后要手动改 `routes.ts`。
9. **验证**：执行 `pnpm typecheck && pnpm lint`，再按《交付前检查》跑浏览器清单。
10. **看控制台**：`route.xxx` 缺 key、重复请求、自动导入失败都会在这里暴露。

## 6. 已知的坑

### 前端

| 现象 | 原因 | 正确做法 |
| --- | --- | --- |
| 装完依赖类型报错，`vite.config.ts` 报 `not assignable to ViteUserConfigExport` | 用全局 pnpm 10 安装，把 `vite` 解析成真 `vite@8`，而不是底座要求的 `@voidzero-dev/vite-plus-core` | 用 `npx -y pnpm@12.10.1 install`（项目 `packageManager` 的版本）；`.npmrc` 已关闭自动切版本 |
| 菜单多出点不动的分组，点击报 `Missing required param "id"` | 目录名里的 `_` 被当成父子层级，父路由没有页面却进了菜单 | 父路由加 `hideInMenu: true`；详情页写成 `views/<名>/[id].vue` |
| 菜单冒出 `403 / 404 / 500 / 登录 / 外链` | 删除 `routes.ts` 重新生成，丢了 `layout.blank` 和 `hideInMenu` | 不删 `routes.ts`；这些内置路由直接改它，生成器会保留 |
| 分组目录改成叶子页面后报 `Cannot read properties of undefined (reading 'replace')` | 生成器 merge 时旧路由还是父路由形态，和扫描结果对不上 | 把 `routes.ts` 重置成空数组模板再生成，然后补回内置路由字段 |
| 控制台 `Not found 'route.xxx' key` | 新页面没补 i18n | 在 `locales/langs/{zh-cn,en-us}.ts` 的 `route` 表补 key |
| 一次操作打两次接口 | 既 watch 筛选字段又显式 `reload()`；或页面维护了第二份 page/pageSize | 条件合成 `queryKey` 只留一个 watcher；分页只用 `useNaivePaginatedTable` 的 `pagination` |
| 看板拖拽无效 | 模板裸写 `draggable`，编译成空字符串 | 写 `draggable="true"` |
| 切页后内容区整片空白，或没有过渡动画 | 根节点是 Fragment：多个根元素，或根元素前后有模板注释 | 页面保持单根节点；注释写在根节点内部，`<template>` 第一行不要写注释 |
| 列表点进详情后菜单高亮丢失 | 没配 `activeMenu` | 详情页 meta 写 `activeMenu: '列表路由名'` |
| 从列表打开编辑弹窗后描述 / 来源被清空 | 列表只给摘要，没有详情字段 | 打开时补拉详情再填充（见 `item-form-dialog`） |
| keep-alive 不生效 | 手写 `defineOptions({ name })` 与路由名不一致 | 让插件按文件名自动注入，不手写 name |
| 动态 import 报语法错误 | 漏了调用括号 | 写 `await import('@/store/modules/auth')` |
| Naive UI 组件设不上宽度 | 组件自带 `width: 100%` | 用 `class="w-148px"` 或 inline `style="width: 220px"` |
| UnoCSS 间距 / 字号无效 | 用了 Tailwind 的 `mb-4` 语义 | 写全单位：`mb-16px` / `text-13px` |
| 顶栏被固定宽度元素撑破 | 搜索框或按钮宽度写死 | 控制元素宽度，桌面布局下页面不出现整页横向滚动 |
| vue-tsc 报 `implicitly has type 'any' because it is referenced in its own initializer` | 在创建表格的同一个表达式里用了它返回的 `pagination` | 给函数显式写返回类型，如 `api: (): Promise<Res> => ...` |
| 子组件改 props 被 eslint 拦 | 传了 `filters` 这类对象并直接 `v-model` | 子组件只读 props，改动抛 patch 事件给页面 |
| 模板里 `Api.Item.ListItem` 报 not defined | 类型注解写在模板表达式里，规则看不到全局命名空间 | 把带类型的逻辑挪进 `<script setup>`（如 `rowKey(row)`） |

### 后端

| 现象 | 原因 | 正确做法 |
| --- | --- | --- |
| 东八区凌晨的记录被算到前一天 | 业务代码直接用了 `date.today()` | 走 `core/time.py` 的本地日历日函数 |
| JSON 字段查询报运算符错误 | 用了通用 `JSON` 类型 | 用 `postgresql.JSONB` |
| 接口文案没法直接用 | 抛了英文内部错误 | `detail` 写中文人话，它直接展示给用户 |
| 新增记录字段后 PATCH 返回 200 但值不变 | 字段只加进 `ItemUpdate` 和模型，没进 `services/ledger/item/command.py` 的 `TRACKED_FIELDS`；`update_item` 只回写白名单 | 模型列、`ItemUpdate`、`TRACKED_FIELDS` 三处一起加；时间线要显示中文名再补 `FIELD_LABELS`，并补“改了真的生效”的用例 |

## 7. 交付前检查

```bash
# 后端与结构（仓库根目录的 Makefile 里也有：make test && make lint）
python3 scripts/check_structure.py
cd backend && uv run pytest && uv run ruff check .

# 前端（依赖先按项目声明的 pnpm 版本装好）
cd frontend && pnpm typecheck && pnpm build:test && pnpm lint
cd frontend && pnpm test:e2e

# 页面模板顶层不能有注释（会编译成 Fragment，切页整片空白）
cd frontend && rg -U -n '<template>\s*\n\s*<!--' src/views && echo "↑ 顶层注释会让页面切换后白屏" || echo "OK：页面模板顶层没有注释"
```

再在浏览器里过一遍（前端 `pnpm dev` 起在 9527，后端 `uvicorn app.main:app --port 18080`）：

E2E 默认通过 `page.route` mock `/proxy-default/**`，不依赖后端或数据库；
真实后端冒烟单独运行 `pnpm test:e2e:real`，只做登录和台账打开，不修改业务数据。

1. 登录 → 今日行动 → 台账（筛选 / 批量 / 导出）→ 看板拖拽 → 问答 → 周报 → 项目 →
   资料库 / 导入任务 → 系统管理 → 详情 → 404。切页要从导航栏一路点过去，
   每一跳都必须有内容；空白属于《模板与单根节点》的问题。
2. 浏览器控制台 **0 error、0 warning**。
3. 换一次主题色，切一次深色模式，确认语义色跟着变。
4. 用常规桌面宽度检查页面没有横向滚动；宽表格只在表格内部滚动。不再做 390px 窄屏专项检查。
5. 一次操作只发一次接口（Network 面板确认没有重复请求）。
6. 所有列表页的卡片撑满内容区，分页器与表格、卡片边缘都有间距。
7. 所有表格都有列分隔线、连续序号、居中单元格、左对齐标题和右侧固定操作列；
   需要排序且接口支持时，表头可以点击排序。
8. 时间线、附件、汇总、详情正文等长内容都在固定高度内滚动，不会把页面无限拉长。
9. 所有编辑弹窗按桌面布局检查，宽度不超过视口，内容超高时只滚表单区，底部按钮始终可见。
10. 编辑保存、状态结束 / 重开、批量提交、删除、账号停用、文档入库都有二次确认。
11. 搜索、下拉、重置、空态和加载态逐项操作一次，筛选结果与标签显示一致。
12. 列表只有明确入口进入详情，点击行内其他位置不会误跳转。

## 8. 口径定义

以下口径不要在各页面重新计算：

| 词 | 定义 | 出处 |
| --- | --- | --- |
| 未闭环 | `pending` / `in_progress` / `on_hold` | 前端 `constants/item.ts` 的 `ITEM_OPEN_STATUSES`，后端 `models/enums.py` |
| 已结束 | `done` / `wont_do`，不再算超期 | 同上的 `ITEM_CLOSED_STATUSES` |
| 超期 | 有截止日期、尚未结束、且已过期 | 前端 `utils/item.ts` 的 `isOverdue`，后端同口径 |
| 停滞 | 超过 `STALE_DAYS`（默认 14 天）没有更新 | 后端 `services/ledger/item/query.py` 的 `STALE_DAYS_DEFAULT` |
| 未归类 | `project_id` 为空 | 项目页与台账的“未归类”分组 |
| 记录编号 | `TH-<id>`，对外引用统一写这个 | 提交信息里带 `TH-123` 会自动回写时间线 |

超期、停滞、未闭环这些判断必须复用上表的实现，页面上不允许再写一遍日期比较。
