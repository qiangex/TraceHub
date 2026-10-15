# TraceHub 开发规范

这份文档是 TraceHub 的**编码约定唯一来源**。以后新增功能、改页面、加接口，都按这里写；
和这里冲突的旧写法，改到哪、修到哪。

技术选型与理由见 [tech-stack.md](tech-stack.md)，产品与交互设计见 [design.md](design.md)。

---

## 0. 三条铁律

1. **只用官方支持的写法。** 不绕框架、不改依赖库源码、不用内部/私有 API 做"临时绕过"。
   拿不准就看官方文档确认，不凭印象写。
2. **不凭"别的项目这么写"做决定。** 技术方案和写法都从本项目需求推，不因为熟悉度或别处的习惯照搬。
3. **说了就要验证。** 改完跑第 8 节的检查清单再交付，不写"应该能跑"。

---

## 1. 前端目录结构与依赖方向

依赖只能从上往下：`views → hooks / components → store / service → typings / utils / enum / constants`。
反向依赖（utils 里 import 页面、service 里 import 组件）一律不允许。

```
frontend/src/
├─ main.ts / App.vue        入口与根组件，只做装配，不写业务
├─ service/
│  ├─ request/              唯一的 axios 实例、拦截器、查询参数与错误文案工具
│  └─ api/                  按业务域拆的接口函数，一个接口一个函数
├─ typings/
│  ├─ api/                  与接口一一对应的类型，按域拆文件
│  └─ router.d.ts           路由 meta 的类型扩展
├─ store/modules/           按业务域拆的 Pinia store：app / auth / meta / route / tab / theme
├─ router/
│  ├─ routes/               路由表，同时是菜单、标签页标题、页面标题、面包屑的唯一来源
│  └─ guard/                登录校验、权限、页面标题、标签登记，集中一处
├─ layouts/
│  ├─ base-layout/          把各模块拼成整页
│  └─ modules/              global-header / sider / menu / tab / breadcrumb / content / theme-drawer
├─ components/
│  ├─ common/               与业务无关的通用件（page-header、markdown-block、global-api-binder）
│  └─ custom/               与台账业务绑定的组件（item-row、item-card、item-form-dialog…）
├─ hooks/
│  ├─ common/               use-boolean / use-loading / use-table
│  └─ business/             use-ledger：台账的全部业务逻辑
├─ views/                   页面；页面私有模块放 views/<页面>/modules/
├─ theme/                   设计令牌与 Naive UI 主题覆盖
├─ enum/ constants/ utils/  枚举、常量表、纯函数工具
└─ styles/                  Tailwind 入口与全局样式
```

文件与目录命名**全部 kebab-case**。组件统一写成 `<同名目录>/index.vue`，
composable 写成 `use-xxx.ts`，store 写成 `store/modules/<域>/index.ts`，接口类型写成 `typings/api/<域>.ts`。

---

## 2. 前端分层规则

### 2.1 请求只能走 service/api

- 页面和组件**不 import axios**，`request(` 只允许出现在 `service/api/*` 里。
- 一个接口一个导出函数，命名 `fetchXxx / createXxx / updateXxx / deleteXxx / changeXxx`。
- 返回体直接是数据（后端没有 `{code, data}` 信封），所以用 `request<T>({...})` 并标注返回类型。
- 查询参数一律用 `toQueryParams()` 收口（空值丢弃、数组转重复参数、`false` 丢弃）。
- 下载类接口用 `requestBlob()`，它同时返回后端给的文件名。
- 401、错误文案、错误去重都在拦截器里做完了，页面不要再包一层 try/catch 去弹提示。

```ts
// service/api/item.ts
export function fetchItemDetail(id: number) {
  return request<ItemDetail>({ url: `/items/${id}`, method: 'get' })
}
```

### 2.2 接口类型只写在 typings/api

- 页面用到接口结构就 `import type { Item } from '@/typings/api'`，**不在页面里重新定义**。
- 用具名导入，不用 `Api` / `App` 这类全局命名空间——`App` 会和 Vue 内置类型打架。
- 后端加了字段，只改 `typings/api/` 一处。

### 2.3 store 按业务域拆

- 用 `defineStore(SetupStoreId.Xxx, () => { ... })` 的 setup 写法，id 统一到 `enum/index.ts` 的 `SetupStoreId` 登记，不写散字符串。
- 每个 store 都要暴露 `resetStore()`（登出、切用户时按顺序重置）。
- 全局共享的字典数据（项目 / 标签 / 成员）放 `meta` store，页面不要各请求一次。

### 2.4 路由即菜单，只有一个地方要改

新增页面**只改 `router/routes`**，侧边栏菜单、标签页标题、浏览器标题、面包屑会自动跟着变。

| meta 字段 | 用途 |
| --- | --- |
| `title` | 菜单名、标签页名、页面标题。**统一四个字**，不要出现两字菜单 |
| `icon` | 图标名，到 `layouts/modules/global-menu/icon-map.ts` 登记，路由配置不直接依赖图标库 |
| `order` | 同级排序 |
| `hideInMenu` | 详情页这类不进菜单的路由；配合 `activeMenu` 让父菜单保持高亮 |
| `keepAlive` | 是否缓存页面，组件 `defineOptions.name` 必须等于路由 `name` |
| `roles` | 按角色隐藏，如成员管理只给 `admin` |
| `constant` | 免登录路由（登录页、404） |

只做分组的父路由**不写 `component`**（vue-router 官方支持的用法）；子路由直接渲染进布局的 `router-view`。

### 2.5 组件分两层

- `components/common/`：与台账业务无关。
- `components/custom/`：与业务绑定、且会被多个页面用。
- 只被一个页面用 → 放 `views/<页面>/modules/`。表格列定义这类"占篇幅但不含状态"的东西也放这里（如 `ledger/modules/table-columns.ts`）。

### 2.6 逻辑收进 hooks

- `hooks/common/`：跨页面复用的通用逻辑（`use-boolean` / `use-loading` / `use-table`）。
- `hooks/business/`：具体业务逻辑（`use-ledger` 管筛选、分页、导出、批量、日历订阅）。
- 页面组件只负责画界面和接事件；同一个页面出现第二处 `try/finally` 时，考虑抽 hook。

### 2.7 主题只有一个来源

- 色值只在 `theme/settings.ts` 定义一份；`theme/index.ts` 由它推导 Naive UI `themeOverrides` 并同步 CSS 变量，`styles/main.css` 的 Tailwind `@theme` 与它同值。
- 页面里**不写死十六进制色值**，用语义类（`text-ink` / `bg-panel` / `border-line` / `text-muted` / `bg-accent-soft`）或 CSS 变量（`var(--radius-card)`）。
- 卡片圆角统一 `var(--radius-card)`，组件圆角走 Naive UI 的 `borderRadius`。

---

## 3. 前端编码细则

### 3.1 基本写法

- Vue 3 `<script setup lang="ts">` + Composition API，不写 Options API，不用 `this`。
- props 用 `defineProps<{ item: Item }>()`，emits 用 `defineEmits<{ saved: [Item] }>()`，双向绑定用 `defineModel<boolean>({ required: true })`。
- 导入顺序：Vue / 第三方 → 空一行 → `@/` 绝对路径（见任意现有文件）。
- 格式：2 空格缩进、单引号、**不写分号**、约 120 列（Tailwind 长 class 串允许超）。
  项目目前没装 ESLint/Prettier，靠约定 + 自查；真引入了要整库跑一遍，不许只格式化自己改的文件。

### 3.2 交互反馈统一走 utils/feedback

```ts
import { confirmDialog, message } from '@/utils/feedback'

message()?.success('已保存')
const ok = await confirmDialog({ content: '确定删除这条记录？', positiveText: '删除', danger: true })
```

- 页面里**不要** `useMessage()` / `useDialog()`，实例由 `GlobalApiBinder` 统一绑定，非组件代码（拦截器）也能用。
- 确认按钮文案是「确认」（和 Naive UI 中文 locale 一致），不是「确定」。
- 加载态用 `useLoading()` 的 `withLoading()`，布尔开关用 `useBoolean()`，不各写一套。

### 3.3 Naive UI 用法

- 组件默认 `width: 100%`，**固定宽度必须用 inline style**：`<NSelect style="width: 220px" />`，写 class 无效。
- `NSpin` 要让内容撑满时加 `content-class="h-full"`。
- 按需 import 具体组件，不整包注册。

### 3.4 Tailwind 用法

- 语义色只走 `@theme` 里的 `--color-*`（`text-ink`、`bg-sunken`、`border-danger`…）。
- 不写 `mb-4.5` 这类小数间距（v4 下不可靠），用整数或任意值语法。
- 页面对外容器统一用 `.page`（左右留白、上下间距只有这一份定义），分区用 `.card` / `.card-pad`。

### 3.5 响应式是默认要求

- 桌面和窄屏都要能用，断点用 Tailwind 的 `sm` / `lg`。
- 窄屏（< 1024px）：侧栏收成抽屉（由 `app` store 的 `isMobile` 驱动），左右两栏改上下堆叠。
- 页面不允许出现横向滚动条；顶栏在窄屏要收掉搜索框、主色按钮、用户名这类次要元素。

### 3.6 HTML 属性写完整值

Vue 模板里裸写属性会编译成空字符串：`<div draggable>` 得到的是 `draggable=""`，
浏览器判定**不可拖拽**。必须写 `<div draggable="true">`。

### 3.7 一个页面一个根节点

页面被 `<Transition>` 包着做切换动画，根节点是多个并列元素时动画不生效（Vue 会告警）。
弹窗、抽屉这类不占位的节点也写在根节点内部——它们走 teleport，放哪儿不影响显示。

### 3.8 注释

- 用中文，**只写"为什么"**，不写"做了什么"（代码自己会说话）。
- 反直觉的取舍、绕开的坑、口径定义（如"未闭环 = 总数 - 已完成 - 不做"）必须留一句。
- 长列表 / 多分支前可以有一行导读，不要逐行注释。

---

## 4. 新增一个页面：按这个顺序做

1. **类型**：`typings/api/<域>.ts` 补类型，`typings/api/index.ts` 导出。
2. **接口**：`service/api/<域>.ts` 加函数（一个接口一个函数），`service/api/index.ts` 导出。
3. **页面**：`views/<页面>/index.vue`，私有组件放 `views/<页面>/modules/`。
   `defineOptions({ name: '<路由 name>' })` 必须和路由 name 一致，否则 keep-alive 失效。
4. **路由**：`router/routes/index.ts` 加路由 + meta。四字菜单名、`icon` 到 `icon-map.ts` 登记、定 `order`、需要缓存加 `keepAlive`。
5. **权限**：需要限制角色就加 `meta.roles`；只读角色靠 `auth.canWrite` 控制按钮显隐。
6. **菜单**：不用管，菜单 / 标签 / 标题 / 面包屑已经跟着路由走。
7. **验证**：跑第 8 节清单，并在浏览器里真的点一遍。

---

## 5. 后端目录与分层

```
backend/app/
├─ api/v1/      路由层：唯一出现 HTTP 概念的地方（路径、Query/Depends、状态码）
├─ schemas/     Pydantic 入参出参，与 api/ 同名分文件（item.py / project.py …）
├─ services/    业务逻辑，可按域再分子包（services/ai/）
├─ models/      SQLAlchemy 2.0 模型与枚举
├─ core/        config / deps（依赖与权限）/ security / time
├─ db/          base（Base、TimestampMixin、utcnow）/ session
├─ workers/     后台任务
└─ main.py      FastAPI 入口；另含 seed.py、weekly_report.py 两个可执行模块
```

调用方向：`api → service → model`，`schemas` 双向用。
路由里**不写业务逻辑**；业务判断放 service，需要拒绝时抛
`HTTPException(status_code=..., detail="中文可读文案")`（项目现状，`detail` 直接面向用户），
service 里不返回 `Response`、不自己拼路径。

---

## 6. 后端编码细则

### 6.1 路由

- 依赖注入统一用 `Annotated`：`DbSession` / `CurrentUser` / `WriterUser` / `AdminUser`，定义在 `core/deps.py`。**不要在函数体里手写角色判断**。
- 写操作一律用 `WriterUser`（只读角色被拒），管理操作用 `AdminUser`。
- 查询参数写成 `Annotated[int | None, Query(description="...")]`，description 会进 `/docs`，必须写中文说明。
- 筛选条件多的列表接口，把参数收成一个 `@dataclass` 再用 `Depends` 转换（见 `api/v1/items.py` 的 `ItemFilters`）。
- 分页统一用 `Page` 容器（`schemas/common.py`），每页上限 200。

```python
@router.get("", response_model=Page[ItemBrief], summary="记录列表")
def list_items(db: DbSession, user: CurrentUser, filters: FiltersDep, page: PageParam = 1) -> Page[ItemBrief]:
    ...
```

### 6.2 schema

- 命名成对出现：`ItemCreate` / `ItemUpdate` / `ItemDetail` / `ItemBrief` / `ItemOut`。
- 约束写在 `Field(min_length=..., max_length=...)` 上，不靠业务代码兜。
- 出参模型 `model_config = ConfigDict(from_attributes=True)`，从 ORM 直接转换。

### 6.3 模型

- SQLAlchemy 2.0 风格：`Mapped[...] / mapped_column(...)`，不用 `Column` 定义 ORM 字段（多对多关联表除外）。
- 时间戳统一继承 `TimestampMixin`，不要各表自己写 `created_at`。
- JSON 字段用 `db/base.py` 的 `JSONType`（PostgreSQL 上自动用 JSONB），不写死 `JSON`。
- 外键删除行为显式声明（`ondelete="SET NULL"` / `"CASCADE"`）。

### 6.4 迁移

- 表结构只通过 Alembic 变更：`uv run alembic revision --autogenerate -m "..."`，**禁止 `create_all`**。
- `alembic/versions` 不参与 ruff 检查（自动生成的文件不手改风格）。

### 6.5 时间

- 数据库里的时间列**统一 UTC 且不带时区**（`db/base.py` 的 `utcnow`）。
- 页面说的"今天 / 本周"是**本地日历日**，由 `TIMEZONE`（默认 `Asia/Shanghai`）决定。
- 两者换算只能走 `core/time.py`（`local_today` / `local_day_bounds` / `to_local_date`）。
  **禁止在业务代码里直接 `date.today()`**，否则东八区凌晨 0–8 点的记录会被算到前一天。

### 6.6 异常与返回

- 标准 REST：**HTTP 状态码即结果**，响应体直接是数据，不包 `{code, data}` 信封。
- 异常用 `HTTPException(status_code=..., detail="中文可读文案")`，`detail` 会直接展示给用户，所以要写成人话。
- 文案用中文、面向使用者（"未配置 CALENDAR_TOKEN，日历订阅未开启"），不写英文内部错误。

### 6.7 风格与测试

- ruff：`line-length = 120`、`target-version = py312`、规则 `E/F/I/UP/B`，提交前必须过。
- 每个模块、每个函数一句中文 docstring 说明用途。
- 改行为就要补 / 改 `tests/test_*.py`，接口行为用 TestClient 测。

---

## 7. 已知的坑（踩过的，别再踩）

| 现象 | 原因 | 正确做法 |
| --- | --- | --- |
| 看板拖拽无效 | 模板裸写 `draggable`，编译成 `draggable=""` | 写 `draggable="true"` |
| 页面切换没有动画、控制台告警 | 页面根节点是多个并列元素 | 合成单根节点，弹窗写进根节点内 |
| keep-alive 不生效 | `defineOptions.name` 与路由 `name` 不一致 | 两者保持同名 |
| 一个组件服务多条路由时数据不刷新 | 组件被复用，`onMounted` 不再触发 | 用 `route.name` 判断 + `watch(route.name)` 重新加载 |
| 从列表打开编辑弹窗后，描述 / 来源 / 外部编号被清空 | 列表给的是摘要，没有详情字段 | 打开时补拉详情再填充（见 `item-form-dialog`） |
| 动态 import 报语法错误 | 漏了调用括号 | 写 `await import('@/store/modules/auth')` |
| Naive UI 组件设不上宽度 | 组件自带 `width: 100%` | 用 inline `style="width: 220px"` |
| Tailwind 间距无效 | 用了 `mb-4.5` 这类小数 | 用整数或任意值语法 |
| 顶栏在窄屏被撑破 | 搜索框固定 260px | 窄屏隐藏次要元素，宽度用响应式类 |
| 同一屏出现两个一样的标题 | 面包屑和页面标题都显示单层页面的名字 | 面包屑只在"分组 + 页面"两级时显示 |

---

## 8. 交付前的检查清单

```bash
cd backend  && uv run pytest && uv run ruff check .
cd frontend && pnpm typecheck && pnpm build
```

再在浏览器里过一遍（前端 `pnpm dev`，后端 `uvicorn app.main:app --port 18080`）：

1. 登录 → 待办中心 → 台账（筛选 / 批量 / 导出 / 日历订阅）→ 看板拖拽 → 问答 → 周报 → 项目 → 设置三段 → 详情 → 404。
2. 浏览器控制台 **0 error、0 warning**。
3. 换一次主题色，确认 CSS 变量与 Naive UI 主色同步。
4. 缩到 390px 宽，确认没有横向滚动、侧栏变抽屉。

---

## 9. 几个口径定义（别自己重算）

| 词 | 定义 | 出处 |
| --- | --- | --- |
| 未闭环 | `pending` / `in_progress` / `on_hold` | 前端 `constants` 的 `OPEN_STATUSES`，后端 `models/enums.py` |
| 已结束 | `done` / `wont_do`，不再算超期 | 同上的 `CLOSED_STATUSES` |
| 超期 | 有截止日期、尚未结束、且已过期 | 前端 `utils/item.ts` 的 `isOverdue`，后端同口径 |
| 停滞 | 超过 `STALE_DAYS`（默认 14 天）没有更新 | 后端 `services/item_service.py` 的 `STALE_DAYS_DEFAULT` |
| 未归类 | `project_id` 为空 | 项目页与台账的"未归类"分组 |
| 记录编号 | `TH-<id>`，对外引用统一写这个 | 提交信息里带 `TH-123` 会自动回写时间线 |

超期、停滞、未闭环这些判断必须复用上表的实现，页面上不允许再写一遍日期比较。
