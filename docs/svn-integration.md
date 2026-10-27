# SVN 手动拉取

TraceHub 不安装 SVN 钩子。提交数据由用户在前端主动触发拉取，后端通过官方 `svn` 客户端
按 revision 顺序异步读取到当前 HEAD。SVN 密码使用应用密钥加密保存，后续拉取无需重复输入。
TraceHub 只保存提交元数据和变更路径，不保存源代码。

## 1. 配置仓库

进入「代码仓库 → 仓库接入」，新建仓库并填写：

- 仓库名称
- SVN 地址
- SVN 账号（匿名访问可留空）
- SVN 密码（加密保存；匿名访问或 `svn+ssh` 密钥认证时可留空）
- 关联项目
- 只统计路径 / 排除路径，每行一个前缀

SVN 地址必须是 **TraceHub 后端能够访问** 的地址，支持 `svn://`、`svn+ssh://`、`http://`、
`https://` 和 `file://`。前端浏览器不需要直接连接 SVN。

## 2. 手动拉取

在「仓库接入」或「同步状态」表格点击手动拉取按钮：

1. 页面显示仓库当前进度 `last_synced_revision`。
2. 后端读取当前 HEAD，从上次 revision 的下一条开始，一次任务连续拉取到当前 HEAD。
3. 接口立即返回任务状态，拉取在后台执行；弹窗每秒轮询并显示进度、已处理 revision 和导入统计。
4. 关闭弹窗不会中断任务，重新打开可以继续查看进度。
5. 成功后「提交记录」出现本次 revision，「同步状态」更新最后 revision、最后同步时间和错误信息。
6. 「提交记录」点击“查看”可按需读取该 revision 的代码差异；diff 不入库，并受展示大小上限保护。

首次拉取从 `r1` 开始。后端内部按 `SVN_SYNC_BATCH_SIZE` 分批查询以减少单次日志体积，
但同一个后台任务会连续循环到 HEAD，不需要重复点击，也不会只拉取固定数量的 revision。

## 3. 认证与网络

后端使用官方 `svn` 命令行：

- Docker 镜像已安装 `subversion`；直接运行后端时宿主机也需要有 `svn` 命令。
- 生产环境请让 TraceHub 使用 HTTPS，避免密码在传输链路上泄露。
- SVN 密码使用 `SVN_PASSWORD_ENCRYPTION_KEY`（留空时由 `SECRET_KEY` 派生）加密后保存，
  不返回浏览器，也不写日志。
- 使用只读 SVN 账号即可，不需要仓库写权限。
- `svn+ssh` 的密钥认证由运行 TraceHub 后端的系统账号负责。

可用配置：

| 配置 | 默认值 | 作用 |
| --- | --- | --- |
| `SVN_PASSWORD_ENCRYPTION_KEY` | 空 | SVN 密码加密密钥；留空时从 `SECRET_KEY` 派生 |
| `SVN_BINARY` | `svn` | SVN 客户端命令路径 |
| `SVN_TIMEOUT_SECONDS` | `20` | 单次 SVN 命令超时 |
| `SVN_SYNC_BATCH_SIZE` | `10` | 后台任务内部每个小批次的 revision 数；任务仍会连续拉到 HEAD |
| `SVN_COLLECT_DIFF` | `true` | 是否逐 revision 统计增删行数；关闭后只采集文件变更 |
| `SVN_DIFF_MAX_PATHS` | `1000` | 单个 revision 超过该路径数时跳过逐行统计；`0` 表示不限制 |
| `SVN_DIFF_VIEW_MAX_CHARS` | `500000` | 提交详情按需读取 diff 时的最大字符数，超出后截断展示 |
| `SVN_DIFF_VIEW_MAX_LINES` | `6000` | 提交详情按需读取 diff 时的最大行数，超出后截断展示 |

## 4. 提交说明关联台账

提交说明里写：

```text
feat: 完成客户导入校验 TH-128
```

拉取后 TraceHub 会：

1. 保存 revision、作者、时间、提交说明和变更路径；
2. 找到 `TH-128` 对应记录；
3. 在记录时间线追加一条“SVN 提交 r…”事件；
4. 在周报中计入代码活动统计。

提交人使用 SVN revision 中的原始作者名，不做成员映射。

## 5. 路径与行数口径

- 路径规则按前缀匹配，例如 `/trunk/src`。
- 排除规则优先于包含规则。
- 增删行数通过 `svn diff -c <revision>` 尽力统计；二进制文件不计行数。
- 单个 revision 的变更路径超过 `SVN_DIFF_MAX_PATHS`（默认 1000）时，跳过逐行统计，避免超大 diff 拖慢同步或占用大量内存。
- 如果行数无法完整读取，`stats_complete` 为 false，但文件数和提交次数仍然保留。
- 建议排除 `/trunk/vendor`、`/trunk/dist`、`/trunk/build` 和生成文件目录。

## 6. 失败处理

拉取失败不会影响 SVN 上已有的提交。失败原因会：

- 直接返回给操作人；
- 写入该仓库的 `last_error`；
- 显示在「代码仓库 → 同步状态」页的“同步异常”计数和“最近错误”列。

下一次拉取成功后会清空 `last_error`。常见原因包括地址无法访问、账号密码错误、
SSL 证书不受信任、后端没有安装 `svn`，以及请求超时。

## 7. 安全

- SVN 密码只保存 Fernet 密文，接口只返回 `has_svn_password`，不会返回密码本身。
- 只授予 SVN 只读权限。
- 周报默认不发送源码内容，只发送提交说明和统计数据。
- 如果提交说明包含敏感信息，请使用内网模型或关闭大模型，保留内置规则周报。
