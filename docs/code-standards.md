# TraceHub 开发规范

这份文档是 TraceHub 的**编码约定唯一来源**。以后新增功能、改页面、加接口，都按这里写；
和这里冲突的旧写法，改到哪、修到哪。

技术选型与理由见 [tech-stack.md](tech-stack.md)，产品与交互设计见 [design.md](design.md)。

---

## 0. 三条铁律

1. **只用官方支持的写法。** 不绕框架、不改依赖库源码、不用内部/私有 API 做"临时绕过"。
   拿不准就看官方文档确认，不凭印象写。
2. **不凭"别的项目这么写"做决定。** 技术方案和写法都从本项目需求推，不因为熟悉度或别处的习惯照搬。
3. **说了就要验证。** 改完跑第 9 节的检查清单再交付，不写"应该能跑"。

补充一条前端特有的：**底座规则优先于个人偏好**，见第 1 节。

---

## 1. 前端底座：SoybeanAdmin，自己不搭壳

前端**不是自己搭的脚手架**，而是直接使用 [SoybeanAdmin](https://github.com/soybeanjs/soybean-admin)
v2.3.0（MIT）作为底座，只往上加 TraceHub 的业务页面。定这条规则的原因是实践结论：
自己搭壳的结果是"布局只有一种、标签页关不掉、主题改不动"，而这些能力底座都是现成的、并且有人长期维护。

由此推出的硬约定：

1. **目录结构、请求层、路由生成、主题体系、代码风格全部沿用底座自身的规则**，不另起一套并行结构。
2. **`src/router/elegant/**` 是生成物**：`imports.ts` / `transform.ts` / `typings/elegant-router.d.ts`
   一个字都不要手改；只有 `routes.ts` 例外 —— 它的生成方式是"扫描结果 merge 现有文件"，
   框架从目录推不出来的字段（`layout.blank`、`hideInMenu`、`keepAlive`）只能写在文件里，
   写进去之后每轮生成都会保留。路由表由 `@elegant-router/vue` 扫描 `src/views/` 得到，见第 3.4 节。
3. **业务增量只落在这几处**：`src/views/`、`src/components/custom/`、`src/hooks/business/`、
   `src/service/api/`、`src/typings/api/`、`src/store/modules/meta/`，
   以及 `build/plugins/router.ts` 里的菜单元信息。
4. **底座文件要改就改在明面上**，并在文件里留一句"为什么改"，将来同步上游时冲突面就只在这些点。
   底座模板自带的无关文件（changelog、上游文档等）已经清掉。
5. **底座能力不要剪。** 多标签页、主题抽屉、水印、菜单搜索、i18n 保持可用，
   不要为了让页面"看起来简单"就把它们注释掉。

---

## 2. 前端目录结构

依赖只能从上往下：`views → components / hooks → store / service → typings / utils / enum / constants`。
反向依赖（utils 里 import 页面、service 里 import 组件）一律不允许。

```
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
│  └─ custom/               与台账业务绑定的组件（page-header、item-card、quick-capture…）
├─ hooks/
│  ├─ common/               底座内置通用 hooks（use-table、use-boolean…）与本地补充
│  └─ business/             业务逻辑，如 use-ledger 管筛选、分页、导出、批量
├─ views/                   页面；页面私有模块放 views/<页面>/modules/
├─ theme/                   设计令牌（settings.ts）、主题变量（vars.ts）与 Naive UI 覆盖
├─ locales/                 中英文文案（langs/zh-cn.ts、langs/en-us.ts）
├─ styles/                  UnoCSS 入口与全局 CSS 变量（css/global.css）
└─ enum/ constants/ utils/  枚举、常量表、纯函数工具
```

文件与目录命名**全部 kebab-case**（`quick-capture.vue`、`item-form-dialog.vue`）；
页面统一 `<目录>/index.vue`；composable 写 `use-xxx.ts`；store 写 `store/modules/<域>/index.ts`；
接口类型写 `typings/api/<域>.d.ts`；带参数的路由文件写 `[id].vue`。

---

## 3. 前端分层规则

### 3.1 请求只能走 service/api

- 页面和组件**不 import axios**，`request(` 只允许出现在 `service/api/*` 里。
- 一个接口一个导出函数，命名 `fetchXxx / createXxx / updateXxx / deleteXxx / changeXxx`。
- 后端是标准 REST：HTTP 状态码即结果，响应体就是数据本身（没有 `{code, data}` 信封）。
  请求实例是 `createFlatRequest`，所以每个调用都返回 `{ data, error, response }`，
  用 `const { data, error } = await fetchXxx()` 解构，`error` 为 null 才算成功。
- 查询参数一律用 `toQueryParams()` 收口（空值丢弃、数组转重复参数）。
- 下载类接口显式声明响应类型：`request<Blob, 'blob'>({ ..., responseType: 'blob' })`，
  文件名从 `content-disposition` 里取（`parseFilename`）。
- 401、错误文案（FastAPI 的 `detail`）、错误去重都在 `service/request/index.ts` 的拦截器里做完了，
  页面不要再包一层 try/catch 去弹提示。

```ts
// service/api/item.ts
export function fetchItemDetail(id: number) {
  return request<Api.Item.Detail>({ url: `/items/${id}`, method: 'get' });
}
```

### 3.2 接口类型写在 typings/api，用 Api.* 命名空间

- 新增接口类型就在 `typings/api/<域>.d.ts` 里补，**不在页面里重新定义**。
- 这些文件是**全局声明**（`declare namespace Api { ... }`），页面直接用 `Api.Item.ListItem`，
  不要写 import；也不许在页面里再写一份字段不一样的同名结构。
- 后端加了字段，只改 `typings/api/` 一处。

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

### 3.3 store 按业务域拆

- 用 `defineStore(SetupStoreId.Xxx, () => { ... })` 的 setup 写法，id 统一登记到
  `enum/index.ts` 的 `SetupStoreId`，不写散字符串。
- 每个 store 都要暴露 `resetStore()`（登出、切用户时按顺序重置）。
- 全局共享的字典数据（项目 / 标签 / 成员）放 `meta` store，页面不要各请求一次；
  维护类操作（新增标签、停用成员）之后要 `metaStore.load(true)`，让其他页面拿到新字典。
- `auth` store 只负责登录态、令牌、菜单路由键和按钮权限码；页面不要自己解析 token，
  也不要把固定账号或固定角色名当成权限判断。用户与角色、角色与菜单全部通过系统管理动态配置。

### 3.4 路由由目录生成，菜单元信息集中在一处

新增页面**不是去写路由表**，而是：

| 你要的效果 | 怎么做 |
| --- | --- |
| 加一个一级页面 | 建 `src/views/<name>/index.vue` → 路由名 `<name>`，路径 `/<name>` |
| 加一个二级页面 | 建 `src/views/<父>/<子>/index.vue`，或按 `views/<父>_<子>/index.vue` 命名 → 路径 `/父/子` |
| 加一个详情页 | 建 `src/views/<名>/[id].vue` → 路径 `/<名>/:id` |
| 菜单图标 / 排序 / 是否进菜单 | 补 `build/plugins/router.ts` 的 `businessRouteMeta` |
| 菜单名、标签页名、浏览器标题 | 在 `locales/langs/zh-cn.ts` 与 `en-us.ts` 的 `route` 表里加 `route.<路由名>` |

要点：

- **两级以上靠名字里的 `_` 分隔**（`views/system/tag/` → `system_tag`，再经路由名转换得到 `sys_tag`）。
  带下划线的名字会被解析成"父路由 + 子路由"，父路由没有页面时框架照样会造一个出来，
  所以必须给它 `hideInMenu: true`，否则菜单里会多出一个点不动的分组。
- **详情页不要塞进多词目录**。`views/item_detail/[id].vue` 会被拆成"父 `item` + 子 `item_detail`"，
  路径变成 `/item/detail/:id`；正确写法是 `views/item/[id].vue` → 路由名 `item`、路径 `/item/:id`。
- **i18n 缺 key 会在控制台报 warning**（`Not found 'route.xxx' key`），菜单也会显示成 key，
  所以加页面和加文案是同一个动作，不能只做一半。
- **详情页不占菜单位置**：`hideInMenu: true` 配 `activeMenu: '列表页的路由名'`，
  这样从列表点进详情后左侧菜单仍然停在列表项上。
- **需要特殊路由**（免登录、外链、异常页）改 `router/routes/builtin.ts`，并在 `meta` 上标
  `constant` / `hideInMenu`。
- **菜单按工作流分层，目录即分组**：`views/records/ledger/index.vue` → 路由名 `records_ledger`。
  纯分组目录（`records` / `summary` / `system`）**不放 `index.vue`**，它只当父菜单；
  分组本身也要在 `businessRouteMeta` 里给 `icon` / `order`，否则排序会飘。
- 菜单命名：一级用 2–4 个字概括一段工作流（今日行动 / 记录管理 / 报表中心 / 系统管理），
  叶子页用"名词 + 用途"（记录台账 / 记录看板 / 周报汇总），别混用"中心 / 台账 / 看板 / 汇总"四个后缀。
- 同一个分组内的顺序按**主数据在前、业务数据在后**（项目管理 → 记录台账 → 记录看板 → 资料库），
  分组之间按使用流程（入口 → 检索 → 记录 → 报表 → 系统管理）；跨记录的检索入口可以独立成一级菜单。
- 改了 `businessRouteMeta` 的 `order` / `icon`，**已存在的路由不会跟着变**（生成器只认新条目），
  要同步改 `src/router/elegant/routes.ts` 里那一条。
- 改了分组或路由名，**凡是 `{ name: 'xxx' }` 跳转的地方都要跟着改**（`router.push`、`RouterLink`、
  `hooks/business/*`），漏一处就是运行时报"找不到路由"。
- **页面骨架用 `<PageHeader>`，标题可选**：标签页 + 面包屑已经说明在哪一页，默认不写 `title`；
  上下文（当前视图 / 条数 / 时间范围）放 `#left` 插槽，操作按钮放 `#actions`。
  新建 / 编辑这类偶发表单收进弹窗，不要摊在页面上（见 `system/tag/modules/tag-form-dialog.vue`）。

### 3.5 组件分两层

- `components/common/`：与台账业务无关。
- `components/custom/`：与业务绑定、且会被多个页面用。
- 只被一个页面用 → 放 `views/<页面>/modules/`。表格列定义这类"占篇幅但不含状态"的东西也放这里
  （如 `ledger/modules/table-columns.ts`）。
- 组件内**不要直接改 props**。筛选面板这类"子组件改父状态"的场景统一抛 patch 事件
  （`@patch="patch => Object.assign(ledger.filters, patch)"`），props 只读。
- 项目 / 成员 / 标签这类全局字典和 `ITEM_*` 常量，组件自己从 `meta` store、`constants/business` 取，
  不要让页面一层层往下传 `options`；页面只传这一屏独有的状态（如 `filters`、选中数）。
- 批量修改用「本地草稿 + 一个 `submit` 入口」：控件 change 只更新草稿，用户提交后由页面确认并一次请求，
  不要一个动作一个事件，也不要在 change 时直接发请求。
- 自定义事件的**声明写 camelCase**，模板里监听用 kebab-case
  （`defineEmits<{ switchView: ... }>()` 配 `@switch-view`），这是 Vue 官方风格指南的要求，eslint 会拦。

### 3.6 逻辑收进 hooks

- `hooks/common/`：跨页面复用的通用逻辑（底座已提供 `useTable` / `useBoolean` / `useLoading` 等，缺什么补什么）。
- `hooks/business/`：具体业务逻辑（`use-ledger` 管筛选、分页、导出、批量）。
- 页面组件只负责画界面和接事件；同一个页面出现第二处 `try/finally` 时，考虑抽 hook。
- **列表"什么时候重新查库"必须有唯一触发点。** 台账的做法是把所有条件合成一个序列化快照
  `queryKey`，只留一个 watcher 去查；不要既 watch 字段又随手 `await reload()`，
  否则一次操作会打两次接口（见第 8 节）。

### 3.7 主题与语义色

- 设计令牌只有一份：`src/theme/settings.ts`（主色、圆角、布局尺寸）；
  `src/theme/vars.ts` 从它推导 UnoCSS 主题变量；`src/styles/css/global.css` 定义语义色的 CSS 变量
  （`--th-panel` / `--th-ink` / `--th-line` / `--th-danger` …）。
- **只有全站一致的才进全局令牌表**（`theme/settings.ts`、`global.css`、`uno.config.ts`）。
  单个页面自己的配色（特殊的块面色、阴影、胶囊）写在页面目录里，令牌挂在页面根节点上，
  只在页面内部继承生效，例如 `views/records/projects/modules/project-theme.css` 的 `.th-page`。
  深浅色各写一套（`.dark .th-page { … }`），页面组件里只写 `var(--th-page-xxx)`，
  不写 `dark:` 分支——这样改一页的观感不会牵动别的页面，也不给全局留垃圾令牌。
- 页面里**不写死十六进制色值**，用语义类（`text-ink` / `bg-panel` / `border-line` / `text-muted`）
  或 CSS 变量；深色模式由 `.dark` 下的同名变量覆盖，不需要页面各写一遍。
- 卡片统一用 `card` / `card-pad` 这类 shortcut（定义在 `uno.config.ts`），不要每页自己拼圆角边框。

---

## 4. 前端编码细则

### 4.1 基本写法与格式

- Vue 3 `<script setup lang="ts">` + Composition API，不写 Options API，不用 `this`。
- props 用 `defineProps<{ item: Api.Item.ListItem }>()`，emits 用
  `defineEmits<{ saved: [id: number] }>()`，双向绑定用 `defineModel<boolean>({ required: true })`。
- 导入顺序：Vue / 第三方 → 空一行 → `@/` 绝对路径。
- 格式由工具管，不要手工对齐：`pnpm fmt`（oxfmt）+ `pnpm lint`（oxlint + eslint，带 `--fix`）。
  底座既有代码已经格式化过，**不要提交"只差格式"的整文件改动**。

### 4.2 交互反馈统一走 window.$message / window.$dialog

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

- 两个实例由 `components/common/app-provider.vue` 注入，非组件代码（拦截器、hook）也能用，
  所以**页面里不要 `useMessage()` / `useDialog()`**。
- 确认按钮文案是「确认」（和 Naive UI 中文 locale 一致），不是「确定」。
- 加载态用 `useLoading()` 的 `startLoading` / `endLoading`，布尔开关用 `useBoolean()`，不各写一套。

### 4.3 Naive UI 用法

- 组件默认 `width: 100%`，**固定宽度用宽度类或 inline style**：
  `<NSelect class="w-148px" />`；弹窗宽度、表格列宽用组件自带的 `width` / `minWidth`。
- 表格用底座封装的 hooks，不要裸用 `NDataTable` 的分页：
  `useNaivePaginatedTable({ api, transform, columns, ... })`，`transform` 的入参是
  **整个 `{ data, error, response }`**（扁平请求），列表映射写在 `hooks/common/table.ts`。
- **分页状态只有一份。** 表格的 `pagination.pageSize` 会被接口返回的 `pageSize` 回写；
  页面若再维护一份自己的 page/pageSize，两边对不上就会多打一次接口。
  调整每页条数用 `paginationProps: { pageSizes: [...] }`，不要再存第二份。

### 4.4 UnoCSS 用法

- 语义色只走主题里登记过的名字（`text-ink`、`bg-sunken`、`border-danger`…）。
- **单位要写全**：`mb-16px`、`text-13px`、`rd-8px`、`gap-8px`，不要用 Tailwind 的 `mb-4` 语义。
- 常用骨架用 shortcut：`card`、`card-pad`、`field-label`。
- 深色模式用 `dark:` 前缀或语义变量，不要写 `.dark .xxx` 选择器。

### 4.5 自动导入的边界

- `.vue` 模板里，Naive UI 组件、`src/components/**` 下的组件、`src/hooks`、`src/utils` 由
  unplugin 自动注册，**不用写 import**。
- `.ts` 文件（列定义、hook、service）里**必须显式 import**。
- 图标统一用 `<SvgIcon icon="mdi:xxx" />`（iconify 名称）；在 `.ts` 里要用图标需显式
  `import SvgIcon from '@/components/custom/svg-icon.vue'` 再用 `h()` 渲染。

### 4.6 响应式是默认要求

- 桌面和窄屏都要能用，断点用 UnoCSS 的 `sm:` / `lt-sm:` / `lg:` / `lt-lg:`。
- 窄屏（< 1024px）：侧栏由底座收成抽屉（`app` store 的 `isMobile` 驱动），左右两栏改上下堆叠。
- 页面不允许出现横向滚动条；顶栏在窄屏要收掉搜索框、主色按钮、用户名这类次要元素。

### 4.7 HTML 属性写完整值

Vue 模板里裸写属性会编译成空字符串：`<div draggable>` 得到的是 `draggable=""`，
浏览器判定**不可拖拽**。必须写 `<div draggable="true">`。外链的 `target="_blank"` 要配
`rel="noopener noreferrer"`。

### 4.8 一个页面一个根节点

页面被底座的 `<Transition mode="out-in">`（`layouts/modules/global-content`）包着做切换动画，
它要求页面渲染出来的**根节点是一个元素**。根节点变成 Fragment 的两种情况：

- 模板里有多个并列根元素；
- **根元素前后写了模板注释**——`<template>` 后面第一行写注释也算，
  因为 `@vue/compiler-sfc` 的 `comments` 默认是 `true`，注释会被编译成一个真实节点。

根节点是 Fragment 时，过渡的"退出"回调拿不到，`isLeaving` 永远不回位，
于是**页面切换后内容区整片空白，只有刷新才恢复**——不报错、不告警，是最难查的一类问题。
（开发模式保留注释，打包产物里注释会被剥掉，所以这个坑在 `pnpm dev` 上必现、
打包后反而不一定复现，很容易被当成"偶发的空白"放过去。）

弹窗、抽屉这类不占位的节点写在根节点内部（它们走 teleport，放哪儿不影响显示），注释同理。

### 4.9 注释

- 用中文，**只写"为什么"**，不写"做了什么"（代码自己会说话）。
- 反直觉的取舍、绕开的坑、口径定义（如"未闭环 = 总数 - 已完成 - 不做"）必须留一句。
- 长列表 / 多分支前可以有一行导读，不要逐行注释。
- 模板里同样按这个尺度：`class` 已经说明的排版、结构（"卡片头左边是口径右边是操作"这种）
  不要注释；只有"为什么是这个结构/颜色"和口径才留。函数名说得清的事，不要写 JSDoc。

### 4.10 全页面 UI 细节标准

这些不是某个页面的偏好，而是所有业务页面的默认验收线。新增或改页面时直接按这里做，
不要等用户逐项指出。

1. **页面骨架**：主页面用 `<PageHeader>`，标题可选；上下文放 `left`，操作按钮放 `actions`。
   偶发的表单收进弹窗，不摊在列表上方。
2. **列表页容器**：一页一张大卡片，卡片 `flex-1` 撑满内容区；内部依次是工具条 / 查询条 /
   表格 / 分页器。表格外层留 `px-16px`、细描边和圆角，分页器与表格之间留 `12px` 左右间距。
3. **表格**：有列分隔线、跨页连续序号；需要排序且接口支持的字段用表头点击排序；
   表头和正文居中，标题列靠左；操作列固定在右侧；
   窄屏只允许表格内部横向滚动，页面本身不能被撑出横向滚动。
4. **查询条**：每个条件有清晰标签；下拉筛选有搜索、清空和正确的重置禁用态；
   排序只保留表头一种入口，不再额外摆排序下拉。
5. **长内容**：时间线、日志、附件、汇总列表、详情正文等不能无限向下增长，
   设固定 `max-height` 并在内部滚动；滚动区域同时处理长单词 / 长链接换行。
6. **弹窗**：默认单栏；宽度用 `min(目标宽度, calc(100vw - 32px))`，高度不超过视口；
   内容区独立滚动，底部“取消 / 保存”固定可见。小屏下双栏字段改为单栏。
7. **确认**：编辑保存、结束 / 重新打开记录、批量修改、删除、停用账号、文档确认入库等
   会改变业务数据的动作，要先给出明确确认；单纯查看、复制、切换筛选不弹确认。
   批量操作必须先在本地组合成草稿，由用户一次提交，不能在每个控件 change 时自动发请求。
8. **入口**：数据表格只有明确入口（标题文字、详情按钮）进入详情，不能整行点击；
   危险操作和详情入口不能相互误触。
9. **响应式**：桌面、平板、390px 窄屏都要检查。侧栏收抽屉，工具条换行，
   弹窗不超出视口，所有页面无横向滚动。

---

## 5. 新增一个页面：按这个顺序做

1. **类型**：`typings/api/<域>.d.ts` 补 `Api.<域>.*`（全局命名空间，不写 import）。
2. **接口**：`service/api/<域>.ts` 加函数（一个接口一个函数），在 `service/api/index.ts` 导出。
3. **页面**：`views/<页面>/index.vue`，私有组件放 `views/<页面>/modules/`；
   属于某个分组的写到 `views/<分组>/<页面>/index.vue`（分组目录本身不放 `index.vue`）。
4. **文案**：`locales/langs/zh-cn.ts` 与 `en-us.ts` 的 `route` 表补 `route.<路由名>`（四字菜单名）。
5. **菜单元信息**：`build/plugins/router.ts` 的 `businessRouteMeta` 补 `icon` / `order`（分组和叶子都要）；
   详情页补 `hideInMenu` 配 `activeMenu`。
6. **页面骨架**：用 `<PageHeader>` 开一行工具条（`#left` 放上下文、`#actions` 放按钮），
   默认不写 `title`；偶发的新建 / 编辑表单写成 `modules/xxx-form-dialog.vue` 弹窗。
7. **权限**：页面的加载与直接 URL 访问由 `meta.menuKey`（或 `menuKeys`）对应菜单授权控制；
   按钮显隐和接口校验使用菜单表里的权限码（如 `system:user:add`）。不要把路由写死成 `roles: ['admin']`，
   账号、角色和菜单关系由基线迁移初始化，之后全部在系统管理中动态维护。
8. **菜单和标签页**：不用管，`src/router/elegant/**` 由 dev/build 自动生成，标签页标题跟着路由走。
   （只有 `activeMenu` 这种字段生成器会沿用旧值，改名后要手动改 `routes.ts`。）
9. **验证**：`pnpm typecheck && pnpm lint`，再跑第 9 节的浏览器清单。
10. **顺手看一眼控制台**：`route.xxx` 缺 key、重复请求、自动导入失败都会在这里露出来。

---

## 6. 后端目录与分层

```
backend/app/
├─ api/v1/      路由层：唯一出现 HTTP 概念的地方（路径、Query/Depends、状态码）
├─ schemas/     Pydantic 入参出参，与 api/ 同名分文件（item.py / project.py …）
├─ services/    业务逻辑，可按域再分子包（services/ai/）
├─ models/      SQLAlchemy 2.0 模型与枚举
├─ core/        config / deps（依赖与权限）/ security / time
├─ db/          base（Base、TimestampMixin、utcnow）/ session
├─ workers/     后台任务
└─ main.py      FastAPI 入口；另有 weekly_report.py 可执行模块
```

调用方向：`api → service → model`，`schemas` 双向用。
路由里**不写业务逻辑**；业务判断放 service，需要拒绝时抛
`HTTPException(status_code=..., detail="中文可读文案")`（项目现状，`detail` 直接面向用户），
service 里不返回 `Response`、不自己拼路径。

---

## 7. 后端编码细则

### 7.1 路由

- 依赖注入统一用 `Annotated`：`DbSession` / `CurrentUser`，以及 `require_menu_access()` /
  `require_permission()` 生成的权限依赖，定义在 `core/deps.py`。**不要在函数体里手写角色判断**。
- 页面加载、直接 URL 和页面级接口都按 `sys_user_role → sys_role_menu → sys_menu` 判断；
  按钮级接口按 `sys_menu.perms` 判断。没有管理员账号或内置角色直通，全部权限只来自用户角色与角色菜单关系。
- 记录、工时、统计、提醒等业务数据统一通过 `core/data_scope.py` 应用角色数据范围，
  新增业务查询不能只做菜单鉴权而漏掉数据范围。
- 查询参数写成 `Annotated[int | None, Query(description="...")]`，description 会进 `/docs`，必须写中文说明。
- 筛选条件多的列表接口，把参数收成一个 `@dataclass` 再用 `Depends` 转换（见 `api/v1/items.py` 的 `ItemFilters`）。
- 分页统一用 `Page` 容器（`schemas/common.py`），每页上限 200。

```python
@router.get("", response_model=Page[ItemBrief], summary="记录列表")
def list_items(db: DbSession, user: CurrentUser, filters: FiltersDep, page: PageParam = 1) -> Page[ItemBrief]:
    ...
```

### 7.2 schema

- 命名成对出现：`ItemCreate` / `ItemUpdate` / `ItemDetail` / `ItemBrief` / `ItemOut`。
- 约束写在 `Field(min_length=..., max_length=...)` 上，不靠业务代码兜。
- 出参模型 `model_config = ConfigDict(from_attributes=True)`，从 ORM 直接转换。

### 7.3 模型

- SQLAlchemy 2.0 风格：`Mapped[...] / mapped_column(...)`，不用 `Column` 定义 ORM 字段（多对多关联表除外）。
- 时间戳统一继承 `TimestampMixin`，不要各表自己写 `created_at`。
- JSON 字段用 `sqlalchemy.dialects.postgresql.JSONB`（项目只有 PostgreSQL 一个方言）。
- 外键删除行为显式声明（`ondelete="SET NULL"` / `"CASCADE"`）。
- **表名统一用 `<域前缀>_<实体>[_<限定词>]`**，2–3 段、最多 24 个字符；域前缀固定为
  `sys_` / `ledger_` / `library_` / `ai_`，不要新增无前缀的单词表。
- `sys_*` 沿用系统域的单数习惯；其他域用复数实体，例如 `ledger_items`、`library_versions`。
  域内已经隐含的上下文不要重复，例如资料库用 `library_versions`，不写 `library_document_versions`。
- ORM 类名用**单数 PascalCase**，域前缀不必搬进类名：核心实体保持 `Item` / `Project` / `User`；
  同一域内需要消歧时才带域前缀，例如 `LibraryDocument` / `LibraryVersion` / `LibraryImportTask`。

### 7.4 迁移

- 表结构只通过 Alembic 变更：`uv run alembic revision --autogenerate -m "..."`，**禁止 `create_all`**。
- `0001_initial_schema.py` 是合并后的一次性表结构和初始化数据，**不要修改**；
  所有结构变更从 `0002` 开始追加新版本。
- `alembic/versions` 不参与 ruff 检查（自动生成的文件不手改风格）。

### 7.5 时间

- 数据库里的时间列**统一 UTC 且不带时区**（`db/base.py` 的 `utcnow`）。
- 页面说的"今天 / 本周"是**本地日历日**，由 `TIMEZONE`（默认 `Asia/Shanghai`）决定。
- 两者换算只能走 `core/time.py`（`local_today` / `local_day_bounds` / `to_local_date`）。
  **禁止在业务代码里直接 `date.today()`**，否则东八区凌晨 0–8 点的记录会被算到前一天。

### 7.6 异常与返回

- 标准 REST：**HTTP 状态码即结果**，响应体直接是数据，不包 `{code, data}` 信封。
- 异常用 `HTTPException(status_code=..., detail="中文可读文案")`，`detail` 会直接展示给用户，所以要写成人话。
- 文案用中文、面向使用者（"记录不存在"），不写英文内部错误。

### 7.7 风格与测试

- ruff：`line-length = 120`、`target-version = py312`、规则 `E/F/I/UP/B`，提交前必须过。
- 每个模块、每个函数一句中文 docstring 说明用途。
- 改行为就要补 / 改 `tests/test_*.py`，接口行为用 TestClient 测。

### 7.8 文件存储

- 数据库只存相对对象键，不存绝对路径，也不把用户文件名拼进路径。
- 附件、资料正式文件、暂存和临时文件按 `app/core/storage.py` 的键生成器分域存放；
  永久数据与可清理数据不能混在同一目录。
- 业务层只调用 `get_storage()` 返回的存储接口，不直接读写 `settings.storage_dir`。
- 原文件与可重建的 `preview.*` / `searchable.pdf` 分开；删除派生文件不能影响原件。
- 新增存储结构要同时补下载/预览、清理和备份说明；新建阶段不保留旧对象键兼容。

---

## 8. 已知的坑（踩过的，别再踩）

### 前端

| 现象 | 原因 | 正确做法 |
| --- | --- | --- |
| 装完依赖一堆类型错误，`vite.config.ts` 报 `not assignable to ViteUserConfigExport` | 用本机全局 pnpm 10 装依赖，它把 `vite` 解析成真 `vite@8`，而不是底座要求的 `@voidzero-dev/vite-plus-core`，两套 `ProxyOptions` 不是同一个类型 | 用 `npx -y pnpm@12.10.1 install`（项目 `packageManager` 声明的版本）；`.npmrc` 已关掉 pnpm 自动切版本，避免命令直接不可用 |
| 菜单里多出一个点不动、点了报 `Missing required param "id"` 的分组 | 目录名里的 `_` 被当成父子层级，父路由没有页面却进了菜单 | 父路由加 `hideInMenu: true`；详情页写成 `views/<名>/[id].vue`，让路由名和目录名对齐，不要多出中间层 |
| 菜单里冒出 `403 / 404 / 500 / 登录 / 外链页面` | 删掉 `routes.ts` 重新生成，丢掉了现有文件里的 `layout.blank` 与 `hideInMenu`（扫描结果只会给默认布局 `base`） | 不要删 `routes.ts`。要调这些字段就直接改它：`403/404/500/login` 用 `layout.blank` 且带 `hideInMenu`，`iframe-page` 还要 `keepAlive`；生成器会保留 |
| 把一个分组目录改成叶子页面后，运行时构建报 `Cannot read properties of undefined (reading 'replace')` | 生成器把"扫描结果"和"现有 routes.ts"做 merge 时，旧文件里那条路由还是父路由形态（`component: 'layout.base'`，没有 `$view.` 段），两边对不上 | 这种形态切换是一次性的：把 `routes.ts` 重置成空数组模板再生成一次，然后按上一行把内置路由的字段补回来 |
| 控制台 `Not found 'route.xxx' key` | 新页面没补 i18n | `locales/langs/{zh-cn,en-us}.ts` 的 `route` 表补 key |
| 一次操作打两次接口 | 既 watch 了筛选字段又显式调了 `reload()`；或页面自己存了一份 page/pageSize，与接口回写的值对不上触发了分页 watcher | 条件合成一个 `queryKey` 快照只留一个 watcher；分页只用 `useNaivePaginatedTable` 里的 `pagination` |
| 看板拖拽无效 | 模板裸写 `draggable`，编译成 `draggable=""` | 写 `draggable="true"` |
| **点导航切页后内容区整片空白，只有刷新才恢复**（不报错、不告警） | 该页根节点是 Fragment：多个并列根元素，或**根元素前后写了模板注释**（`comments` 默认 `true`，注释会编译成真实节点）。`<Transition mode="out-in">` 的退出回调挂在根节点上，Fragment 收不到，过渡永远停在"退出中"，此后每次切页都空白 | 页面合成单根节点；注释写在根元素内部，`<template>` 后第一行不要写注释 |
| 页面切换没有动画、控制台告警 | 同上，根节点是 Fragment | 同上 |
| 列表页点进详情后菜单高亮丢了 | 没配 `activeMenu` | 详情页 meta 上写 `activeMenu: '列表路由名'` |
| 从列表打开编辑弹窗后，描述 / 来源被清空 | 列表给的是摘要，没有详情字段 | 打开时补拉详情再填充（见 `item-form-dialog`） |
| keep-alive 不生效 | 手写了 `defineOptions({ name })` 与路由名不一致 | 让插件按文件名自动注入，不手写 name |
| 动态 import 报语法错误 | 漏了调用括号 | 写 `await import('@/store/modules/auth')` |
| Naive UI 组件设不上宽度 | 组件自带 `width: 100%` | 用 `class="w-148px"` 或 inline `style="width: 220px"` |
| UnoCSS 间距/字号无效 | 用了 Tailwind 的 `mb-4` 语义 | 写全单位：`mb-16px` / `text-13px` |
| 顶栏在窄屏被撑破 | 搜索框固定 260px | 窄屏隐藏次要元素，宽度用响应式类 |
| vue-tsc 报 `implicitly has type 'any' because it is referenced in its own initializer` | 在创建表格的同一个表达式里用到了它自己返回的 `pagination` | 给函数显式写返回类型（如 `api: (): Promise<Res> => ...`） |
| 子组件改 props 被 eslint 拦 | 传了 `filters` 这类对象并直接 `v-model` 它 | 子组件只读 props，改动抛 patch 事件给页面 |
| 模板里 `Api.Item.ListItem` 被 eslint 报 not defined | 类型注解写在模板表达式里，规则看不到全局命名空间 | 把带类型的逻辑挪进 `<script setup>`（如 `rowKey(row)`） |

### 后端

| 现象 | 原因 | 正确做法 |
| --- | --- | --- |
| 东八区凌晨的记录被算到前一天 | 业务代码里直接用了 `date.today()` | 走 `core/time.py` 的本地日历日函数 |
| JSON 字段查询报运算符错误 | 用了通用 `JSON` 类型 | 用 `postgresql.JSONB` |
| 接口文案没法直接用 | 抛了英文内部错误 | `detail` 写中文人话，它直接展示给用户 |
| 新增记录字段后 PATCH 改了没反应，接口返回 200 但值不变 | 字段只加进了 `ItemUpdate` 和模型，没进 `item_service.TRACKED_FIELDS`；`update_item` 只回写白名单里的字段，其余的静默丢掉 | 新字段三处一起加：模型列、`ItemUpdate`、`TRACKED_FIELDS`（要在时间线上显示中文名再补 `FIELD_LABELS`），并补一条「改了真的生效」的用例 |

---

## 9. 交付前的检查清单

```bash
# 后端（仓库根目录的 Makefile 里也有：make test && make lint）
cd backend && uv run pytest && uv run ruff check .

# 前端（依赖先按项目声明的 pnpm 版本装好）
cd frontend && pnpm typecheck && pnpm build:test && pnpm lint

# 页面模板顶层不能有注释（会编译成 Fragment，切页整片空白），这一条 grep 能先兜住
cd frontend && rg -U -n '<template>\s*\n\s*<!--' src/views && echo "↑ 顶层注释会让页面切换后白屏" || echo "OK：页面模板顶层没有注释"
```

再在浏览器里过一遍（前端 `pnpm dev` 起在 9527，后端 `uvicorn app.main:app --port 18080`）：

1. 登录 → 今日行动 → 台账（筛选 / 批量 / 导出）→ 看板拖拽 → 问答 → 周报 → 项目 → 设置三段 → 详情 → 404。
   切页要**用导航栏一路点过去**（尤其从台账、问答切出去），每一跳都得有内容——空白属于 §4.8 的根节点问题。
2. 浏览器控制台 **0 error、0 warning**。
3. 换一次主题色 / 切一次深色模式，确认语义色跟着变。
4. 缩到 390px 宽，确认没有横向滚动、侧栏变抽屉。
5. 一次操作只发一次接口（Network 面板确认没有重复请求）。
6. 所有列表页的卡片撑满内容区，分页器与表格、卡片边缘都有间距。
7. 所有表格都有列分隔线、连续序号、居中单元格、左对齐标题和右侧固定操作列；
   需要排序且接口支持时，表头可以点击排序。
8. 时间线、附件、汇总、详情正文等长内容都在固定高度内滚动，不会把页面无限拉长。
9. 所有编辑弹窗单栏、窄屏不溢出、内容超高时只滚表单区，底部按钮始终可见。
10. 编辑保存、状态结束 / 重开、批量提交、删除、账号停用、文档入库都有二次确认。
11. 搜索、下拉、重置、空态和加载态逐项操作一次，筛选结果与标签显示一致。
12. 列表只有明确入口进入详情，点击行内其他位置不会误跳转。

---

## 10. 几个口径定义（别自己重算）

| 词 | 定义 | 出处 |
| --- | --- | --- |
| 未闭环 | `pending` / `in_progress` / `on_hold` | 前端 `constants/business.ts` 的 `OPEN_STATUSES`，后端 `models/enums.py` |
| 已结束 | `done` / `wont_do`，不再算超期 | 同上的 `CLOSED_STATUSES` |
| 超期 | 有截止日期、尚未结束、且已过期 | 前端 `utils/item.ts` 的 `isOverdue`，后端同口径 |
| 停滞 | 超过 `STALE_DAYS`（默认 14 天）没有更新 | 后端 `services/item_service.py` 的 `STALE_DAYS_DEFAULT` |
| 未归类 | `project_id` 为空 | 项目页与台账的"未归类"分组 |
| 记录编号 | `TH-<id>`，对外引用统一写这个 | 提交信息里带 `TH-123` 会自动回写时间线 |

超期、停滞、未闭环这些判断必须复用上表的实现，页面上不允许再写一遍日期比较。
