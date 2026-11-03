# 资料库设计

## 一、定位

资料库是台账的证据底座，不是第二个“资料导入”入口。

原始文件先归档成逻辑资料和不可变版本，再生成可检索文本、定位分块和预览产物。台账记录引用的是具体
`version_id`，所以资料后续上传 V2、V3 不会偷偷改变旧记录的依据。

当前范围：

- 多文件上传、回收站恢复、原文件下载
- 列表筛选和回收站视图写入 URL，返回或分享链接时保留当前口径
- 处理队列在处理中自动刷新，并保留用户正在填写的归并标题
- `.doc/.docx/.xls/.xlsx/.txt/.md/.markdown/.pdf` 在线预览
- LibreOffice 转换、扫描 PDF OCR、Word / Excel 内嵌图片 OCR
- 中文关键词 + 语义混合检索
- 相似文件识别、V1/V2 版本管理、人工确认和拆分
- 从资料库批量导入台账：每份资料独立任务，进度、草稿、失败原因和生成记录留档，并固定绑定来源版本
- 记录详情反向展示引用资料，资料详情反向展示引用记录

## 二、架构

```text
浏览器
  │ 上传 / 预览 / 检索
  ▼
FastAPI ─────────────── PostgreSQL
  │  原文件                  ├─ 资料、版本、关联
  ▼                         ├─ 文本分块、pgvector 向量
tracehub-uploads            └─ SKIP LOCKED 任务队列
  ▲
  │ 转换、OCR、索引、版本识别
library-worker
  ├─ LibreOffice headless
  ├─ OCRmyPDF + Tesseract
  ├─ pypdf / openpyxl / python-docx
  └─ fastembed + BAAI/bge-small-zh-v1.5
```

API 和 Worker 共享同一份文件卷，但使用不同的运行环境。LibreOffice、OCR 和中文字体只安装在 Worker，
避免 API 镜像变重，也避免不可信 Office 文档在 Web 进程里转换。

## 三、数据模型

| 模型 | 作用 |
| --- | --- |
| `library_documents` | 逻辑资料：标题、项目、类型、上传人、当前版本、回收站状态 |
| `library_document_versions` | 不可变文件版本：V1/V2、原文件、SHA-256、预览/OCR/索引状态 |
| `library_document_chunks` | 可检索分块：正文、页码/工作表行/章节、OCR 标记、向量 |
| `library_upload_drafts` | 上传暂存：处理中、待确认、重复、已归档、失败 |
| `library_processing_jobs` | PostgreSQL 任务队列：租约、心跳、重试、错误 |
| `library_document_item_links` | 台账依据：固定 `version_id`、关系类型、定位和引用 |
| `library_document_events` | 资料审计流水：归并、拆分、删除、恢复、重新处理 |
| `document_import_tasks` | 导入任务：批次、来源资料/版本快照、状态、持久化草稿、失败原因和生成数量 |
| `document_import_task_items` | 任务生成的记录快照：记录编号、标题和关联记录 ID |

文件本身存 `STORAGE_DIR/library/<document_id>/v<version>/...`，数据库保存元数据和路径，不用大字段存二进制。

## 四、上传与版本状态机

```text
上传
  ↓
processing
  ├─ 处理失败 → failed
  ├─ 完全相同 → duplicate → 用户忽略 / 新建独立资料
  ├─ 高置信度同版本 → resolved，自动生成 Vn
  ├─ 中置信度候选 → needs_confirmation → 用户归并 / 拆为新资料 / 忽略
  └─ 没有候选 → resolved，新建资料 V1
```

版本文件一旦归档不可修改。允许修改的是资料标题、说明、项目、类型，以及“当前版本指针”。
失败的上传不分配正式版本号。

### 相似文件判断

候选只在同一部门内召回；同一个项目、同一资料类型才有自动归并资格。综合分由四部分组成：

| 维度 | 权重 |
| --- | --- |
| 正文相似度 | 55% |
| 文件名相似度（去掉“最终版 / 修订 / 日期 / v2”等噪声后） | 20% |
| 章节结构相似度 | 15% |
| 同项目、同类型等元数据 | 10% |

自动归并需要同时满足：

- 综合分不低于 `LIBRARY_AUTO_MERGE_SCORE`，默认 `0.88`
- 正文相似度不低于 `LIBRARY_AUTO_MERGE_CONTENT_SCORE`，默认 `0.80`
- 文件名相似度不低于 `0.60`
- 同部门、同项目、同资料类型
- 第一名比第二名至少高 `0.04`，避免多个候选难分时猜错

不满足自动归并但达到 `LIBRARY_CONFIRM_MERGE_SCORE`（默认 `0.72`）时，只进入人工确认。
真实需求常在文件名里只改日期、正文却改动较多，因此文件名噪点清理后相似度不低于
`LIBRARY_CONFIRM_NAME_SCORE`（默认 `0.90`）、综合分不低于 `LIBRARY_CONFIRM_NEAR_SCORE`
（默认 `0.60`）且正文仍有基本相关性时，也会进入人工确认。它不会自动归并，避免把“同名但不同需求”
悄悄合进同一资料。错误归并可以通过“拆分为独立资料”撤销。

新上传会按当前规则自动识别并进入人工确认。算法升级前已经误拆的历史资料不会在迁移中自动合并；
可在旧资料详情页点击“版本归并”重新扫描疑似资料。归并操作必须人工确认，并会整体迁移版本、
台账依据、关联记录和审计事件；台账引用仍固定到原版本，不会改成目标资料的当前版本。

## 五、证据链

`library_document_item_links.version_id` 是固定的版本外键，不使用可变的当前版本指针。

关系类型：

- `source`：从这份资料导入生成的记录
- `evidence`：记录依据
- `related`：相关资料

分块定位按格式提供：

- PDF：页码
- Excel：工作表、行号
- Markdown / Word：章节
- 内嵌图片：图片文件名和所在位置

台账检索返回资料命中时，会带版本、片段、定位信息和 OCR 标记；前端打开预览时跳到对应版本和页码。

导入台账时，用户在「记录管理 → 导入任务」选择一个或多个已处理完成的 `version_id`。
每份资料创建一条独立任务并进入同一个 PostgreSQL 队列；解析完成后草稿保存在任务表里，
关闭页面、刷新或稍后回来都能继续核对。确认入库后生成记录、附件和可选工时，并写入
`library_document_item_links.relation_type=source`；任务历史不会被删除，生成记录被彻底删除后仍保留快照。

## 六、预览与 OCR

| 格式 | 预览方式 | 文本来源 |
| --- | --- | --- |
| `.doc/.docx` | LibreOffice 转 PDF，PDF.js 分页预览 | DOCX OOXML 正文；DOC 先转 DOCX |
| `.xls/.xlsx` | 工作表网格，保留行号和大表截断提示 | openpyxl；XLS 由 Worker 转成 `preview.xlsx` 缓存 |
| `.txt` | 原始文本 | UTF-8 / GB18030 解码 |
| `.md/.markdown` | Markdown 渲染，经 DOMPurify 过滤 | 原文 |
| `.pdf` | PDF.js；有 OCR 时优先使用可检索 PDF | pypdf，必要时 OCRmyPDF |

OCR 通过 `services/library_ocr.py` 适配层调用。当前实现是 OCRmyPDF + Tesseract，语言默认
`chi_sim+eng`。未知引擎或二进制缺失时，资料仍会归档，但 `ocr_status` 和警告会明确记录失败原因，
不会阻断关键词检索和原文件下载。

Word / Excel 内嵌图片单独送 Tesseract，识别文本按图片位置写入分块，并标记 `ocr_used=true`。
复杂表格、手写和低质量拍照件是当前 OCR 的已知边界；若真实资料验收集不达标，应在适配层接入
PaddleOCR，而不是改上传和版本主流程。

旧版 `.xls` 的 XLSX 中间文件由 Worker 在处理阶段写入版本目录，API 的网格预览和台账导入只读该缓存，
不在 Web 进程临时调用 LibreOffice。这样即使 API 镜像没有 Office 工具，同一个版本也能稳定预览和导入。

## 七、检索

资料检索同时跑两条召回：

1. `pg_trgm` / `ILIKE`：标题、文件名、正文分块，适合编号、错误码、专有名词。
2. pgvector：`bge-small-zh-v1.5` 语义召回，补同义表达和自然语言问法。

语义召回会先按 `LIBRARY_SEARCH_SEMANTIC_MIN_SCORE`（默认 `0.55`）过滤，低于下限的最近邻不参与融合；
避免无关问题因为“总有一个最接近的向量”而返回资料。两路结果再使用 RRF 融合。默认只搜索当前版本；开启 `include_history=true` 后按
“资料 ID + 版本 ID”合并，历史版本不会被当前版本覆盖。

台账检索和 AI 问答也复用同一套资料命中，返回记录、资料版本和引用片段，不允许模型引入库外资料。

后续量上来再考虑中文全文引擎或 reranker。触发条件不是“感觉慢”，而是真实指标：分块接近百万、
P95 检索明显超时，或真实查询集的语义命中率不足。

## 八、任务队列与恢复

Worker 用 PostgreSQL `SKIP LOCKED` 领取任务：

- 领取后写 `locked_by`、`lease_until`
- 后台线程按心跳续租
- 处理完成写 `done`
- 异常写 `last_error`，未超过最大次数则指数退避重排
- Worker 崩溃后，租约过期任务回到 `queued`

当前规模不引入 Redis / Celery。跨多台 Worker、复杂优先级或大量定时任务出现后，再评估独立队列。

## 九、权限与安全

- 资料查询统一应用角色数据范围；相似候选额外限制同部门。
- 页面加载权限和接口权限都来自菜单表，不写死管理员角色。
- API 在读取上传文件时就限制大小，超过 `MAX_UPLOAD_MB` 直接返回 413。
- 文件名只保留 basename，落盘路径再做根目录校验，防止路径穿越。
- Office 只在 Worker 中转换；Worker 容器清空 capabilities、禁止提权，并限制 CPU、内存、PID 和 `/tmp`。
- Markdown 预览经 DOMPurify 过滤；PDF 在浏览器端渲染，不执行文档里的脚本。
- 当前未内置 ClamAV。上传不可信文件的部署环境建议在入口网关或 Worker 前置病毒扫描。

## 十、存储与备份

开发环境文件在 `data/uploads/library`；Docker 生产环境在具名卷 `tracehub-uploads`。

备份必须同时覆盖：

1. PostgreSQL：资料元数据、版本关系、分块、任务和台账关联。
2. `tracehub-uploads`：原文件、转换 PDF、OCR PDF。

只备份数据库会留下“资料存在但原文件丢失”；只备份文件则无法恢复版本和证据链。
建议先备份数据库，再对文件卷做一致性快照；恢复后用资料详情的下载/预览逐项抽查。

## 十一、运维与验收

关键配置：

| 配置 | 默认值 | 说明 |
| --- | --- | --- |
| `LIBRARY_INLINE_PROCESSING` | 开发 `true` / Docker `false` | 是否在 API 请求内处理 |
| `LIBRARY_SUPPORTED_EXTENSIONS` | 八种格式 | 上传白名单 |
| `MAX_UPLOAD_MB` | `20` | 单文件大小上限 |
| `LIBRARY_AUTO_MERGE_SCORE` | `0.88` | 自动归并综合分 |
| `LIBRARY_AUTO_MERGE_CONTENT_SCORE` | `0.80` | 自动归并正文分 |
| `LIBRARY_CONFIRM_MERGE_SCORE` | `0.72` | 人工确认阈值 |
| `LIBRARY_CONFIRM_NEAR_SCORE` | `0.60` | 高相似文件名的人工确认综合分下限 |
| `LIBRARY_CONFIRM_NAME_SCORE` | `0.90` | 高相似文件名的人工确认文件名分下限 |
| `LIBRARY_OCR_ENGINE` | `tesseract` | OCR 适配器 |
| `LIBRARY_OCR_LANGUAGES` | `chi_sim+eng` | Tesseract 语言包 |
| `LIBRARY_EMBEDDING_MODEL` | `BAAI/bge-small-zh-v1.5` | 512 维本地向量模型 |
| `LIBRARY_SEARCH_SEMANTIC_MIN_SCORE` | `0.55` | 语义检索最低余弦相似度 |
| `LIBRARY_WORKER_CPUS` | `2` | Worker CPU 上限 |
| `LIBRARY_WORKER_MEMORY_LIMIT` | `2g` | Worker 内存上限 |

验收至少覆盖：

- 八种文件都能上传；Office 生成 PDF，Excel 网格、Markdown、TXT 可预览
- 扫描 PDF 和内嵌图片产生 OCR 文本
- 相同文件进入重复确认；相似版本自动 V2；中等相似度需人工确认；可拆分撤销
- 历史误拆资料可重新扫描疑似版本，并经人工确认归并；台账引用仍固定到原版本
- 记录详情打开固定 V1，资料上传 V2 后旧关联仍是 V1
- 台账检索默认不返回历史版本，开启后可分别命中 V1/V2
- 回收站删除与恢复、原文件下载、关联解除
- 390px 无页面横向滚动，控制台 0 error / 0 warning
