# TraceHub 开发规范

这份文档是 TraceHub 的编码约定唯一来源。新增或修改功能都按这里写；
碰到不合规的旧代码，改到哪就修到哪。

本地开发、命令和排障见 [development.md](development.md)，部署和运维见
[operations.md](operations.md)。本文维护编码、评审和口径规则，不重复完整命令、
环境步骤和部署流程。

## 1. 通用原则

1. 只用框架和依赖的官方支持写法，不绕框架、不改依赖源码、不用私有 API。
2. 技术方案从本项目需求推导，不照搬其他项目或历史习惯。
3. 按既有分层写，不新增平行结构、别名文件或兼容入口。
4. 新建项目直接维护当前契约和 `0001` 初始化迁移。已确认无现行用途的历史兼容代码随改动移除。
5. 改行为就要补测试并执行对应检查，不写“应该能跑”。
6. 前端以 SoybeanAdmin 为准；本文没写到的细节先看底座实现。

## 2. 项目结构

### 2.1 前端

依赖只能从上往下：

```text
views → components / hooks → store / service → typings / utils / enum / constants
```

反向依赖不允许，例如 `utils` import 页面、`service` import 组件。

```text
frontend/src/
├─ main.ts / App.vue       入口与根组件
├─ service/request/        唯一请求实例、拦截器和查询参数工具
├─ service/api/            按业务域拆分的接口函数
├─ typings/api/            Api.* 接口类型
├─ store/modules/          Pinia store
├─ router/                 自动路由、内置路由和守卫
├─ layouts/                base / blank 布局与公共模块
├─ components/common/      与业务无关的通用组件
├─ components/custom/      跨页面复用的业务组件
├─ hooks/common/           通用 hooks
├─ hooks/business/         业务 hooks
├─ views/                  页面、页面私有组件和模块
├─ theme/ locales/ styles/ 主题、文案和样式
├─ shims/                  第三方库探测 Node 内置模块时的浏览器侧空实现
└─ enum/ constants/ utils/ 枚举、常量和纯函数
```

- 页面写 `views/<页面>/index.vue`，私有组件放 `views/<页面>/components/`，
  私有 TS 放 `views/<页面>/modules/`。
- 页面样式放 `styles/pages/<域>/<页面>.css`，`views/` 下不能有 `.css`。
- 页面里不能直接发请求，也不能重新定义接口类型。

### 2.2 后端

```text
backend/app/
├─ api/v1/     路由：HTTP、依赖、权限、状态码
├─ schemas/    Pydantic 入参出参
├─ services/   业务规则和事务编排
├─ models/     SQLAlchemy 2.0 模型
├─ core/       配置、权限、时间、存储
├─ db/         Base、TimestampMixin、会话
├─ workers/    后台任务
└─ main.py     FastAPI 入口
```

调用方向为 `api → services → models`，`schemas` 双向使用：

- 路由不写业务逻辑，不拼存储路径。普通业务/JSON 接口直接返回 schema，不返回 `Response`。
- 文件下载、预览和导出是 HTTP 传输例外：文件校验、存储读取和响应头构造放 service；
  路由可以用 service 的结果返回 `Response` / `StreamingResponse`。
- 业务判断放 service；需要拒绝时抛 `HTTPException`。
- 同一实体在 model、schema、service、route 和前端类型中使用同一词根。

### 2.3 拆分

拆分按职责，不按行数。

- 默认一个实体一个 model / schema / service 文件，一个资源一个路由文件。
- 只有同一实体存在多个独立职责时，才把 service 改成同名包，按
  `query.py` / `command.py` / `board.py` 等真实职责拆分。
- 解析器、OCR、嵌入等可独立测试的能力可以建子目录。
- 只被一个函数用一次的几行辅助逻辑留在原文件。
- `__init__.py` 和 `index.ts` 只做导出装配，不放业务逻辑。
- 删除文件后同步删除空目录、无人引用的导出和旧别名。

`python3 scripts/check_structure.py` 会检查目录、命名、表名、路由、组件名、
页面样式位置和 service 动作词；`make lint` 已包含该检查。

## 3. 命名

一个实体只能有一个词根。改名时，模型、表名、schema、service、路由、前端类型、
页面和文案一起改。

### 3.1 前端

| 对象 | 规则 | 示例 |
| --- | --- | --- |
| 目录 / 文件 | kebab-case | `item-form-dialog.vue`、`use-ledger.ts` |
| 页面入口 | `<页面>/index.vue` | `ledger/items/index.vue` |
| 详情页 | `<资源单数>/[id].vue` | `ledger/item/[id].vue` |
| 页面私有组件 | 页面前缀 + kebab-case，并登记到 `PAGE_COMPONENT_PREFIXES` | `items-filter-bar.vue` |
| 组件名 | `defineOptions({ name })` 用 PascalCase，且等于文件名 | `ItemsFilterBar` |
| 页面入口组件 | `index.vue` / `[id].vue` 不手写组件名，由路由插件注入 | — |
| 自动导入组件 | `components/**` 下不得重名 | — |
| 页面私有 TS | kebab-case；composable 用 `use-*` | `use-project-view.ts` |
| service 函数 | 动作前缀 + 资源 | `fetchItemDetail`、`batchDeleteItems` |
| 接口类型 | `typings/api/<域>.d.ts` 中的 `Api.<域>.*` | `Api.Item.Detail` |
| store | `store/modules/<域>/index.ts`，id 取 `SetupStoreId` | — |
| 页面样式 | `styles/pages/<域>/<页面>.css` | `styles/pages/ledger/items.css` |
| TS 变量 / 函数 | camelCase | `currentProjectId` |
| TS 类型 / 枚举 / 组件 | PascalCase | `ItemStatus` |
| 与后端 JSON 对齐的字段 | snake_case | `project_id` |
| 常量 | UPPER_SNAKE_CASE | `ITEM_CLOSED_STATUSES` |

`views/system/tag/` 生成路由名 `system_tag`，再由插件转换为 `sys_tag`。
页面私有组件前缀要同步登记到 `scripts/check_structure.py`。

### 3.2 后端

| 对象 | 规则 | 示例 |
| --- | --- | --- |
| Python 模块 | snake_case | `import_task.py` |
| 模型 / schema / service 文件 | 实体单数 | `item.py`、`import_task.py` |
| 路由文件 | 资源复数，单例能力除外 | `items.py`、`auth.py`、`settings.py` |
| ORM 类 | 单数 PascalCase，与模型文件同词根 | `LibraryImportTask` |
| 数据表 | `<域前缀>_<实体>[_<限定词>]`，2–3 段、最多 24 字符 | `library_import_tasks` |
| schema | `<实体><角色>` | `LibraryImportTaskCreate` |
| URL | `/api/v1/<域>/<资源复数>[/{id}][/<动作>]` | `/ledger/import-tasks/{task_id}` |
| 路由 / service 函数 | `<动词>_<资源>[_<限定>]` | `list_import_tasks`、`change_status` |
| Python 变量 / 函数 | snake_case | `current_project_id` |
| 布尔值 | `is_ / has_ / can_` | `is_archived` |
| 单字母变量 | 禁止，脚本仅保留 `_ / i / e / x / y` | — |

表名域前缀固定为 `sys_` / `ledger_` / `library_` / `ai_` / `ops_`。
系统表沿用单数 `sys_user`，其他域用复数 `ledger_items`、`library_versions`。

索引与约束名保持完整业务语义，使用 `ix_<表名>_<索引目的>`、
`uq_<表名>_<唯一约束语义>`、`fk_<表名>_<关联含义>`。名称建议不超过 40 字符；
63 字节是 PostgreSQL 的硬上限，不是命名目标。真实表名不使用缩写；只有索引名超过
40 字符且无法通过调整索引设计解决时，才考虑缩写索引名中的表名段，不要为了缩短而
引入难懂的列名缩写。

schema 后缀使用：

```text
Base / Create / Update / Out / Detail / Brief / Node / Option / Options /
Request / Response / Result / Row / Entry / Group / Hit / Image / Column /
Delete / Stats / Summary / Page / Message
```

独立域语义的 schema 带域前缀，例如 `Ai*`、`LibraryImport*`。
新增角色后缀时，先更新本文和结构脚本。

路由动词约定：

- 集合、树、选项、统计用 `list_*`。
- 单资源或单例设置用 `get_*`。
- 构造成果用 `build_*` / `render_*`；刷新上游用 `refresh_*`。
- 删除统一用 `delete_*`，移入回收站也写在 summary 和 service 里。
- 实体自己的 service 内可以省略资源名；跨实体调用时写完整名。

### 3.3 标识符长度与缩写

生产代码中的类、函数、方法和变量名以 30 字符为评审上限。超过时按以下顺序处理：

1. 先删除重复上下文和填充词，例如实体所在模块已经表达 `library`，函数名内不再重复。
2. 再使用下表登记的固定缩写。
3. 仍然超长时重新拆分职责或调整名称，不机械截断，不造只靠记忆才能看懂的缩写。

| 全称 | 缩写 | 示例 |
| --- | --- | --- |
| `library` | `lib` | `LIB_IMPORT_STATUS_LABELS` |
| `document` | `doc` | `DOC_CHUNK_MAX_TOKENS` |
| `production` | `prod` | `MIN_PROD_SECRET_KEY_LENGTH` |
| `department` | `dept` | `SCOPE_DEPT_CHILDREN_OR_SELF` |
| `seconds` | `sec` | `DOC_REQUEST_INTERVAL_SEC` |
| `database` | `db` | `MIN_PROD_DB_PASSWORD_LENGTH` |

缩写只用于确实超长的标识符，不为了追求统一而改短所有名称。核心业务词不能省略到
难以辨认，也不新增表外缩写；确需新增时先补入本表。改名时同步修改定义、调用、导出、
测试、文档和前端类型，**不保留兼容别名或旧名称包装**。

测试用例名使用独立上限 60 字符，结构为 `test_<场景>_<条件>_<结果>`。超过上限时
优先删除填充词和重复上下文，保留被测行为、边界条件和预期结果。测试名称不套用
生产代码的 30 字符限制；同一测试模块内不得重名。

示例：

```text
LibraryImportTaskBatchCreateResult → LibraryImportBatchResult
DOCUMENT_REQUEST_INTERVAL_SECONDS → DOC_REQUEST_INTERVAL_SEC
test_self_data_scope_filters_records_worklogs_project_summary_and_reminders
→ test_self_scope_filters_all_read_views
```

底座代码和生成代码不适用上述长度阈值；修改底座文件仍按 4.7 的边界处理。

## 4. 前端规范

### 4.1 底座与路由

- 使用 SoybeanAdmin v2.3.0，只增加 TraceHub 业务页面。
- `src/router/elegant/**` 是生成物，不手改。菜单图标、排序和可见性补到
  `build/plugins/router.ts` 的 `businessRouteMeta`。
- elegant-router 只补生成文件中缺失的 meta。已有路由的 `order` 变更以后端菜单
  `order_num` 为运行态来源；不要为同步静态兜底手改生成物，生成器限制另行处理。
- 新增页面至少补：`views` 页面、`businessRouteMeta`、`locales` 的
  `route.<路由名>`；详情页再加 `hideInMenu` 和 `activeMenu`。
- 纯分组目录不放 `index.vue`；分组本身要有 `icon` / `order`，不可见父路由加
  `hideInMenu`，避免菜单出现点不动的分组。
- 免登录、异常页和外部页改 `router/routes/builtin.ts`，不要删除生成路由后重建。
- 必须修改底座文件时在明面上改，并写一句修改原因，方便同步上游。
  底座页面与核心壳层的边界见 4.7。
- 多标签页、主题、水印、菜单搜索和 i18n 等底座能力不能裁剪。
- 内置登录页 `views/_builtin/login/modules/` 是唯一目录结构例外。

### 4.2 请求与类型

- 页面、组件和 store 不能直接使用 axios；`request(` 只出现在 `service/api/*`。
- 一个接口一个函数，GET 用 `fetch / download / export / refresh`，
  写操作直接使用动作词：`create / update / delete / change / login / upload / retry /
  commit / resolve / merge / split`。
- 列表用 `fetchXxx`，详情用 `fetchXxxDetail`，不要在 `fetch` 后再叠加双动词。
- 类型写在 `typings/api/<域>.d.ts`，页面直接使用 `Api.<域>.*`，不写 import。
- 同一实体命名空间内用 `ListItem / Detail / Brief / CreatePayload / UpdatePayload`；
  专用操作才用 `CommitPayload`、`ResolvePayload`。
- API 是标准 REST：HTTP 状态码即结果，响应体就是数据，不包 `{ code, data }`。
- `createFlatRequest` 返回 `{ data, error, response }`，必须判断 `error === null`。
- 查询参数统一用 `toQueryParams()`；空值会被丢弃，数组会转成重复参数。
- 下载请求声明 `request<Blob, 'blob'>({ ..., responseType: 'blob' })`，
  文件名用 `parseFilename` 从 `content-disposition` 读取。
- 401、FastAPI `detail` 和错误去重由拦截器处理，页面不重复 try/catch 弹提示。

### 4.3 Store、hooks 与组件

- store 用 `defineStore(SetupStoreId.Xxx, () => { ... })`，id 不写字符串。
- 每个 store 暴露 `resetStore()`；登出或切换用户时按顺序重置。
- 项目、标签、成员等全局字典放 `meta` store，页面不重复请求；
  维护完成后调用 `metaStore.load(true)`。
- `auth` store 只负责登录态、令牌、菜单路由键和按钮权限码。
- `hooks/common/` 放跨页面逻辑，`hooks/business/` 放业务逻辑，文件名统一 `use-xxx.ts`。
- 列表查询把所有条件合成一个 `queryKey`，只留一个 watcher；不要在字段 watch 之外再手动 `reload()`。
- 组件分 `components/common/`、`components/custom/`、`views/<页面>/components/` 三层。
- 组件不直接改 props；子组件需要改父状态时抛 patch 事件。
- 批量修改用“本地草稿 + 一次 submit”，控件 change 不自动发请求。
- emits 用 camelCase 声明，模板监听用 kebab-case。

### 4.4 页面与交互

- 主页面使用 `<PageHeader>` 时只放上下文，默认不写 `title`，不在顶部放操作按钮。
- 列表页一页一张卡片，内部依次是查询条（含操作按钮）、表格、分页器。
- 表格有列分隔线、跨页连续序号、固定右侧操作列；需要排序的字段用表头排序。
  标题列表头居中、正文左对齐，其他列默认居中。
- 操作列统一使用 `tiny` 次级按钮，图标在前、文案在后，居中紧凑排列；
  按钮较多时按内容调整列宽，不换行。
- 查询条件用 placeholder 和 `aria-label` 说明，不显示字段标签；筛选变化后自动查询。
- 长内容（时间线、附件、正文、汇总）设置固定 `max-height` 并在内部滚动。
- 弹窗默认单栏，宽度不超过视口；内容区滚动，底部“取消 / 保存”固定可见。
- 编辑保存、状态流转、批量修改、删除、停用账号、导入入库等写操作必须先确认。
- 表格只能通过标题或详情按钮进入详情，不能整行点击。
- 消息和确认统一用 `window.$message` / `window.$dialog`，不使用 `useMessage()` / `useDialog()`。
  确认按钮文案统一为「确认」。
- 加载态用 `useLoading()`，布尔开关用 `useBoolean()`。
- 表格用 `useNaivePaginatedTable()`；`api` 接收 `({ page, pageSize })`，
  分页状态只有一份，每页条数通过 `paginationProps.pageSizes` 配置。
- 业务页和系统管理页统一 `v-bind="pagination"`；分页边界按 4.7。
- 打开编辑弹窗前补拉详情，不能用列表摘要填表单。
- Naive UI 组件宽度用 `class` 或 inline style 设置，不依赖内部结构样式。
- 表格外观只使用 `NDataTable` 官方属性和列属性，不写内部结构 CSS，
  不在页面里重复定义 `tableThemeOverrides`。
- `scroll-x` 按列宽求和计算，不写魔法数字。

### 4.5 主题与 UnoCSS

- 全局令牌只在 `theme/settings.ts`、`theme/vars.ts`、`global.css` 和 `uno.config.ts` 维护。
- 页面样式放 `styles/pages/<域>/<页面>.css`，由页面用 `<style src>` 引入。
- 页面级颜色和阴影先定义为页面根节点变量，再在规则里使用 `var()`；
  不在选择器中重复散落十六进制、`rgb()` 或 `hsl()` 色值。
- 卡片统一用 `card` / `card-pad`，不重复拼圆角、边框和背景。
- UnoCSS 单位写全：`mb-16px`、`text-13px`、`rd-8px`，不使用 Tailwind 的 `mb-4` 语义。
- 深色模式优先使用全局语义变量。页面级深色变量成组时，与浅色变量放在同一页面
  CSS：浅色挂页面根类，深色用 `.dark .<页面根类>` 只覆盖根节点变量，不把成组变量
  写成模板里的 `dark:([...])`；单个零散变量才用 `dark:[--变量]`。不写
  `.dark .<页面根类> .组件` 的深层颜色覆盖。
- 阴影也视为颜色令牌：单页阴影放页面根节点变量，组件阴影放组件根变量，
  不直接写固定色值。
- PDF 画布白色、文件缩略图底色等功能性固定色可以作为例外，但必须在代码中
  说明为什么不能跟随主题。
- 只做桌面 Web，布局、断点和分页边界按 4.7。

### 4.6 Vue、模板与自动导入

- 使用 `<script setup lang="ts">` 和 Composition API，不写 Options API，不用 `this`。
- props / emits 用类型声明，双向绑定用 `defineModel`。
- import 顺序为 Vue / 第三方 → 空行 → `@/` 绝对路径。
- `.vue` 模板中的 Naive UI、`src/components`、`hooks`、`utils` 自动导入；
  `.ts` 文件必须显式 import。
- 图标统一用 `<SvgIcon icon="mdi:xxx" />`；`.ts` 中要显式 import 后用 `h()` 渲染。
- 新增图标先以 `prefix:name` 出现在源码中，再执行 `pnpm icons:offline`；
  `public/iconify/` 和 `src/constants/offline-icons.json` 随代码提交。
- HTML 属性写完整值，例如 `draggable="true"`；外链补
  `rel="noopener noreferrer"`。
- 页面必须只有一个根元素。模板注释和 teleport 节点都放在根节点内部，
  避免根节点变成 Fragment。
- 格式交给 `pnpm fmt` 和 `pnpm lint`，不提交只改格式的整文件改动。

### 4.7 底座边界与桌面例外

- 业务页面和系统管理页面只做桌面布局：不新增或保留 `sm:`、`md:`、`lg:`、
  `xl:`、`max-sm:`、`lt-sm:` 等窄屏类名，不接 `isMobile`，不使用
  `mobilePagination`，不新增小屏专属弹窗布局。
- 系统管理页面属于可清理的底座页面；页面内的筛选条、表格、弹窗和分页统一按
  桌面单布局维护。
- 核心壳层例外仅包括：登录页、全局搜索、侧栏/头部布局、主题抽屉和分页 hook。
  这些位置保留底座的既有响应式实现，只做 TraceHub 接口适配，不把例外扩散到
  业务页面或系统管理页面。
- 修改核心壳层文件必须写清修改原因、影响范围和上游同步点；不得顺手重写、
  裁剪或扩大底座能力。
- 主题或桌面样式变化按 [development.md](development.md#浏览器检查) 执行浏览器
  检查；不新增移动端 E2E、平板断点或小屏专属交互。

## 5. 后端规范

### 5.1 路由、权限与数据范围

- 依赖统一用 `Annotated`：`DbSession`、`CurrentUser`、
  `require_menu_access()`、`require_menu_permission()`。
- 页面接口校验菜单授权，按钮接口校验 `sys_menu.perms`；权限只来自用户角色和菜单关系。
- 权限码只在 `core/permissions.py` 定义，前端镜像放 `constants/permissions.ts`。
- 角色授权树只返回操作者可授予的菜单和父链，保存时后端必须再次复核。
- 父子联动授权要区分“级联选择”和“已有独立勾选”的回显，避免保存时扩大权限。
- 记录、工时、统计、提醒等查询必须经过 `core/data_scope.py`，不能只做菜单鉴权。
- 报工按发生时的项目归属核算。台账换项目时保留已有报工归属，详情逐笔展示项目。
- 查询参数写成 `Annotated[..., Query(description="...")]`；条件多的列表用 dataclass
  配合 `Depends`。
- 分页统一用 `Page`，每页上限 200。
- `tests/test_api_contract.py` 双向校验前后端接口，删除路由时同步清理前端 service、
  schema、service 函数和测试。

```python
@router.get("", response_model=Page[ItemBrief], summary="记录列表")
def list_items(
    db: DbSession,
    user: CurrentUser,
    filters: FiltersDep,
    page: PageParam = 1,
) -> Page[ItemBrief]:
    ...
```

### 5.2 Schema 与模型

- 约束写在 Pydantic `Field` 上，不靠业务代码兜底。
- 出参模型用 `ConfigDict(from_attributes=True)`，直接从 ORM 转换。
- SQLAlchemy 用 2.0 风格 `Mapped[...] / mapped_column(...)`，多对多关联表除外。
- 时间戳继承 `TimestampMixin`，JSON 字段用 PostgreSQL `JSONB`。
- 外键删除行为显式声明 `ondelete="SET NULL"` / `"CASCADE"`。
- PATCH 字段必须同步模型、Update schema 和 service 的跟踪字段（例如
  `services/ledger/item/command.py` 的 `TRACKED_FIELDS`），避免返回 200 但字段
  没有变化。

### 5.3 迁移、时间与存储

- 表结构只通过 Alembic 变更，禁止 `create_all`。
- 可重建阶段优先直接修改 `0001_initial_schema.py`，然后重建数据库验证；
  进入不可重建阶段后，从 `0002` 起追加迁移。
- 数据库时间统一存 UTC 且不带时区。
- 页面上的“今天 / 本周”按 `TIMEZONE` 计算，只使用
  `core/time.py` 的 `local_today` / `local_day_bounds` / `to_local_date`。
- 业务代码禁止直接使用 `date.today()`。
- 数据库只存相对对象键，不存绝对路径，也不把用户文件名拼进路径。
- 业务层只调用 `get_storage()`，不直接读写 `settings.storage_dir`。
- 永久文件和可清理暂存、原文件和派生预览必须分开存放。
- 对象键按业务域直接归属，不再额外包一层 `attachments` / `documents`：
  `ledger/<记录ID>/`、`ops/<单位ID>/`、`docs/<资料ID>/v<N>/`、
  `stage/<批次摘要>/`、`imports/<导入批次>/`。

### 5.4 异常、注释与测试

- 标准 REST：HTTP 状态码即结果；错误用
  `HTTPException(detail="中文可读文案")`，不写英文内部错误。
- 模块写一句中文 docstring；公开类和公开函数说明用途，私有小函数不写空话。
- 注释只写“为什么”，不写代码已经说明的“做了什么”。
- 反直觉取舍、绕坑和口径定义必须留一句注释。
- 改行为要补或改测试；列表新增关系字段时检查加载策略，并更新查询预算测试。
- Python lint 以 `backend/pyproject.toml` 为准，不通过改配置或绕过规则来消除告警。

## 6. 新增模块

顺序固定为：**后端契约 → 前端类型 / service → 页面 → 路由与文案 → 验证**。

### 6.1 后端

1. 确认实体单数名、所属域、表名和权限码；命名按 3.2。
2. 新增 `models/<域>/<实体单数>.py`，定义 ORM 类并导出。
3. 新增 `schemas/<域>/<实体单数>.py`，按角色后缀命名并导出；角色后缀按 3.2。
4. 新增 `services/<域>/<实体单数>.py`，业务规则只写在这里。
5. 新增 `api/v1/<域>/<资源复数>.py`，在域 `router.py` 聚合。
6. 同步权限、菜单种子、迁移和测试；直接维护
   `0001_initial_schema.py`。

### 6.2 前端

1. 在 `typings/api/<域>.d.ts` 补类型。
2. 在 `service/api/<域>.ts` 加接口函数，并从 `service/api/index.ts` 导出。
3. 新建 `views/<页面>/index.vue`，按需添加 `components/` 和 `modules/`。
4. 页面私有组件前缀按 3.1 登记；页面样式放 `styles/pages/<域>/`。
5. 补 `businessRouteMeta` 和 `route.<路由名>` 中英文文案。
6. 配置详情页的 `hideInMenu` / `activeMenu`，检查菜单高亮和跳转。

交付前按第 7 节和 [development.md](development.md#验证门禁) 自检。

## 7. 交付评审

自动化命令、浏览器检查和 E2E 运行方式见
[development.md](development.md#验证门禁)，本文不重复维护命令。

提交前从代码层面确认：

- 行为变化已补测试，失败路径和权限路径都有覆盖。
- 模型、表名、schema、service、路由、前端类型和文案使用同一实体词根。
- 没有平行目录、别名文件、空目录、无人引用的导出或旧接口。
- 新增关系字段已检查加载策略，并更新查询预算测试。
- 前后端接口变化已同步 `service`、`typings` 和接口契约测试。
- 模型、初始化迁移和种子数据同步更新。

### 7.1 提交信息

沿用底座的 Conventional Commits 约定：`<type>(<scope>): <subject>`。
scope 使用实际模块名，例如 `views` / `components` / `hooks` / `service` / `store` /
`locales` / `deps`；类型与 scope 的权威列表在 `frontend/packages/scripts/src/locales/index.ts`。
使用 `pnpm commit` 交互式生成提交信息，`pnpm sa git-commit-verify` 校验。

## 8. 口径定义

| 词 | 定义 | 出处 |
| --- | --- | --- |
| 未闭环 | `pending` / `in_progress` / `on_hold` | `constants/item.ts`、`models/enums.py` |
| 已结束 | `done` / `wont_do`，不再算超期 | 同上 |
| 超期 | 有截止日期、尚未结束且已经过期 | `utils/item.ts`、后端同口径 |
| 停滞 | 超过 `STALE_DAYS`（默认 14 天）没有更新 | `services/ledger/item/query.py` |
| 未归类 | `project_id` 为空 | 项目页和台账 |
| 记录编号 | `TH-<id>` | 记录模型和提交信息 |

这些判断必须复用现有实现，页面和 service 不能各写一套日期比较。
