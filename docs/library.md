# 资料库设计

资料库是台账的证据底座，不是第二个资料导入入口。原始文件先归档成逻辑资料和不可变版本，
再生成可检索文本、定位分块和预览产物；台账记录固定引用具体 `version_id`。

产品定位和总体数据关系见 [design.md](design.md)，运行参数见 [README.md](../README.md)。

## 1. 核心约束

- 一份逻辑资料对应多个不可变版本，版本号按 `V1 / V2 ...` 递增。
- 已归档的版本文件不可修改；可修改的是资料标题、说明、项目、类型和当前版本指针。
- 处理失败的上传不分配正式版本号。
- 台账引用固定到 `version_id`，不引用可变的当前版本指针。
- 文件存对象存储卷，数据库只保存相对 `storage_key`，不用大字段存二进制。

## 2. 处理架构

```text
浏览器
  │ 上传 / 预览 / 检索
  ▼
FastAPI ─────────────── PostgreSQL
  │ 原文件                  ├─ 资料、版本、关联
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

API 和 Worker 共享文件卷，但运行环境分开。LibreOffice、OCR 和中文字体只安装在 Worker，
避免 API 镜像变重，也避免不可信 Office 文档在 Web 进程里转换。

## 3. 数据关系

```text
library_documents 1 ── N library_versions
library_versions  1 ── N library_chunks
library_item_links ──→ 固定引用 library_versions.version_id
library_import_tasks ──→ 来源版本快照 ──→ library_import_items
library_jobs           处理任务与租约
library_drafts         上传暂存与归并确认
library_events         归并、拆分、删除、恢复和重新处理审计
```

`library_documents` 保存当前版本指针；`library_versions` 保存原文件、SHA-256 和处理状态；
`library_chunks` 保存正文、页码 / 工作表行 / 章节、OCR 标记与向量。

## 4. 上传与版本

### 4.1 状态机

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

### 4.2 相似文件判断

候选只在同一部门内召回；同一个项目、同一资料类型才有自动归并资格。综合分由四部分组成：

| 维度 | 权重 |
| --- | --- |
| 正文相似度 | 55% |
| 文件名相似度（去掉“最终版 / 修订 / 日期 / v2”等噪声后） | 20% |
| 章节结构相似度 | 15% |
| 同项目、同类型等元数据 | 10% |

自动归并需要同时满足：

- 综合分不低于 `0.88`。
- 正文相似度不低于 `0.80`。
- 文件名相似度不低于 `0.60`。
- 同部门、同项目、同资料类型。
- 第一名比第二名至少高 `0.04`，避免多个候选难分时猜错。

不满足自动归并但综合分达到 `0.72` 时，只进入人工确认。
文件名去掉日期等噪点后相似度不低于 `0.90`、综合分不低于 `0.60` 且正文仍有基本相关性时，
也进入人工确认，但不会自动归并，避免把同名但不同需求的资料合并。

归并必须人工确认，并整体迁移版本、台账依据、关联记录和审计事件；台账引用仍固定到原版本。
算法升级前误拆的历史资料不会自动合并，只能在旧资料详情页重新扫描后人工确认。

## 5. 证据链

`library_item_links.version_id` 是固定版本外键，关系类型为：

- `source`：从这份资料导入生成的记录。
- `evidence`：记录依据。
- `related`：相关资料。

分块定位按格式提供：PDF 用页码，Excel 用工作表和行号，Markdown / Word 用章节，
内嵌图片用文件名和所在位置。

智能检索命中资料时返回版本、片段、定位信息和 OCR 标记；前端预览跳到对应版本和页码。

## 6. 资料导入台账

### 6.1 流程

```text
资料库上传并处理完成
  ↓
在「导入任务」选择一个或多个具体 version_id
  ↓
每份资料一条独立任务，进入 PostgreSQL 队列
  ↓
解析 → awaiting_confirmation，草稿、提示和来源快照落库
  ↓
人工逐条核对、修改和勾选
  ↓
提交 → 生成记录、附件、可选工时，并固定来源 version_id
```

导入必须从已经处理完成的资料版本发起，不能从文件直传入口创建记录。同一批资料共享 `batch_id`，
但每份资料独立入队、独立失败，可以单独重新解析。
资料库列表按当前版本展示导入状态：`可导入`、`导入中`、`已导入`、`处理中` 或 `暂不可导入`。
导入任务弹窗提供「上传并导入」入口：文件仍先进入资料库处理队列，处理完成后自动创建解析任务；
这只是减少一次页面往返，解析草稿仍必须人工核对后才会生成台账。
确认入库时，记录、资料关联、任务明细和任务完成状态在同一个数据库事务中提交；
任一步失败都会整体回滚，并清理本次新增的附件文件。

任务状态为 `queued / parsing / awaiting_confirmation / committing / completed / failed`。
草稿持久化，关闭页面或刷新后可以继续核对；任务完成后历史保留，生成记录被彻底删除后仍保留快照。
来源资料或版本后续被归并、回收或删除时，任务中的标题、版本号和文件名快照仍然可读。
解析 Worker 崩溃后由租约机制重新排队；任务在运行态超过 30 分钟仍无结果时自动标记失败，
可以直接重新解析，不需要人工改数据库。

### 6.2 解析模式

解析分两层：

| 层 | 负责什么 | 主要输入 |
| --- | --- | --- |
| 内置规则 | 提取日期、人天、来源、勾选状态、表格值和图片位置等可验证线索 | Markdown 清单、Excel 表头、Word 段落和 OOXML 图片关系 |
| 大模型 | 判断“一件事”的边界，生成标题并保留补充描述 | Word、散乱文本、会议纪要、聊天记录和版式不固定的文档 |

`mode` 有三个取值：

- `auto`（默认）：有模型时，Markdown / Word 优先整篇调用模型按语义拆条并整理正文；整篇失败或
  文档过长时自动分块重试，仍失败再回退规则；规则同时提供事实线索并补齐模型漏掉的条目。
  标准 Excel 表继续走规则。
- `rule`：只用规则，完全不调用模型。
- `ai`：直接让大模型按语义结构化。

没有配置默认或备用模型时，`llm_available=false`，只有规则可用，导入功能不能因此不可用。
模型结果都带「由大模型结构化，请逐条核对后再入库」提示。

### 6.3 解析约束

大模型的硬约束是**只允许依据原文，不许编造项目名、人名、日期或工作量**。

| 问题 | 处理 |
| --- | --- |
| 文档里的日期 | 回填成记录创建 / 完成时间，不能用导入当天 |
| 人天写在分组标题上 | 机器无法确定归属和分摊，在预览中标「需要确认」，由人决定 |
| 标题与正文几乎相同 | 标题只保留核心语义，记录内容去掉元信息和重复标题，完整原文仍保存 |
| Word / Excel 内嵌图片 | 按段落或表格行生成位置占位，确认后写成对应记录的附件并清理临时文件 |
| `.doc` / `.xls` 老格式 | 先由 Worker 通过 LibreOffice 转成可解析格式，再从版本导入 |
| Markdown 图片 | `data:` 内嵌图片转成附件；本机路径和外链无法随单文件上传，预览时提示手工补附件 |
| 损坏 / 加密文档 | 返回可读提示，不能 500 |

规则层在段落式文档上会把一件事切得偏碎。`auto` 会让模型重新判断语义边界，规则候选只参与事实回填；
所有模型结果仍进入预览，由人确认。

提交时可以按解析出的人天顺手写报工。是否生成报工是任务级选项，生成后仍关联对应记录和项目。

## 7. 预览与 OCR

| 格式 | 预览方式 | 文本来源 |
| --- | --- | --- |
| `.doc/.docx` | LibreOffice 转 PDF，PDF.js 分页预览 | DOCX OOXML 正文；DOC 先转 DOCX |
| `.xls/.xlsx` | 工作表网格，保留行号和大表截断提示 | openpyxl；XLS 由 Worker 转成 `preview.xlsx` 缓存 |
| `.txt` | 原始文本 | UTF-8 / GB18030 解码 |
| `.md/.markdown` | Markdown 渲染，经 DOMPurify 过滤 | 原文 |
| `.pdf` | PDF.js；有 OCR 时优先使用可检索 PDF | pypdf，必要时 OCRmyPDF |

OCR 通过适配层调用，当前实现是 OCRmyPDF + Tesseract，默认语言 `chi_sim+eng`。
未知引擎或二进制缺失时，资料仍会归档，`ocr_status` 和警告记录失败原因，不阻断关键词检索和原文件下载。

Word / Excel 内嵌图片单独送 Tesseract，识别文本按图片位置写入分块，并标记 `ocr_used=true`。
复杂表格、手写和低质量拍照件是当前 OCR 的已知边界；如果真实资料验收集不达标，
应在适配层接入 PaddleOCR，而不是改上传和版本主流程。

旧版 `.xls` 的 XLSX 中间文件由 Worker 在处理阶段写入版本目录。API 的网格预览和台账导入只读该缓存，
不在 Web 进程临时调用 LibreOffice。

## 8. 检索

资料检索同时跑两条召回：

1. `pg_trgm` / `ILIKE`：标题、文件名和正文分块，适合编号、错误码、专有名词。
2. pgvector：`bge-small-zh-v1.5` 语义召回，补同义表达和自然语言问法。

语义召回先按固定下限 `0.55` 过滤，低于下限的最近邻不参与融合；两路结果再使用 RRF 融合。
默认只搜索当前版本；开启 `include_history=true` 后按“资料 ID + 版本 ID”合并，
历史版本不会被当前版本覆盖。

智能检索和 AI 问答复用同一套资料命中，返回记录、资料版本和引用片段，不允许模型引入库外资料。
只有在分块接近百万、P95 明显超时或真实查询集语义命中率不足时，才评估中文全文引擎或 reranker。

## 9. 任务队列与恢复

Worker 用 PostgreSQL `SKIP LOCKED` 领取任务：

- 领取后写 `locked_by`、`lease_until`。
- 后台线程按心跳续租。
- 处理完成写 `done`。
- 异常写 `last_error`，未超过最大次数则指数退避重排。
- Worker 崩溃后，租约过期任务回到 `queued`。

当前规模不引入 Redis / Celery。跨多台 Worker、复杂优先级或大量定时任务出现后，再评估独立队列。

## 10. 权限、安全与存储

- 资料查询统一应用角色数据范围；相似候选额外限制同部门。
- 页面加载与接口权限来自菜单授权；仅内置的 `admin` 账号和 `admin` 角色是受保护例外。
- API 读取上传文件时限制大小，超过 `MAX_UPLOAD_MB` 返回 413。
- 文件名只保留 basename，落盘路径再做根目录校验，防止路径穿越。
- Office 只在 Worker 中转换；Worker 清空 capabilities、禁止提权，并限制 CPU、内存、PID 和 `/tmp`。
- Markdown 预览经 DOMPurify 过滤；PDF 在浏览器端渲染，不执行文档里的脚本。
- 当前未内置 ClamAV，不可信文件应在入口网关或 Worker 前置病毒扫描。

存储目录：

```text
data/uploads/
├─ ledger/attachments/
├─ library/documents/
├─ library/staging/
└─ tmp/document-imports/
```

`library/documents` 存正式版本和派生预览文件；`library/staging` 与 `tmp/document-imports` 是可清理工作区。
上传成功或解析确认后，暂存和临时目录会被清理。接入 S3 / MinIO / OSS 只增加存储适配器，不改业务。

备份必须同时覆盖 PostgreSQL 和 `tracehub-uploads` 下的 `ledger/attachments` 与 `library/documents`。
只备份数据库会留下“资料存在但原文件丢失”；只备份文件则无法恢复版本和证据链。

## 11. 运行配置

格式白名单、相似度阈值、OCR 语言、转换超时和向量模型属于固定处理策略，
统一维护在 `backend/app/core/library_policy.py`。运行模式、模型缓存目录和 Worker 资源限制见
[README.md](../README.md) 的运行时配置。
