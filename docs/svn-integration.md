# SVN 接入

TraceHub 只采集提交元数据，不保存源代码。每条 revision 以“仓库 + revision”唯一，重复上报不会重复入库。

## 1. 在 TraceHub 配置仓库

进入“代码仓库 → 仓库接入”，新建仓库并填写：

- 仓库名称
- 仓库标识 `repository_key`，post-commit 脚本要用它
- SVN 地址（仅用于展示和运维核对）
- SVN 账号（一个仓库只维护一个账号名；系统不保存 SVN 密码）
- 关联项目
- 只统计路径 / 排除路径，每行一个前缀

提交人直接使用 SVN revision 中的原始作者名，不再维护 TraceHub 成员映射。

## 2. 安装 post-commit

将 `scripts/svn-post-commit.py` 复制到 SVN Server 可执行的位置，再在仓库的 `hooks/post-commit` 中调用，或者直接把它作为 `hooks/post-commit`。

直接使用时，脚本需要以下环境变量：

```bash
TRACEHUB_URL=http://tracehub.example.com:18080
TRACEHUB_TOKEN=<与后端 INGEST_TOKEN 相同>
TRACEHUB_REPOSITORY_KEY=customer-platform
```

如果 SVN 服务进程无法读取当前 shell 的环境变量，请把变量写进服务账号可读的启动配置，而不是写入仓库。

如已有 `post-commit`，不要覆盖原逻辑，在末尾追加对 TraceHub 脚本的调用。

## 3. 提交说明关联台账

提交说明里写：

```text
feat: 完成客户导入校验 TH-128
```

TraceHub 会：

1. 保存 revision、作者、时间、提交说明和变更路径；
2. 找到 `TH-128` 对应记录；
3. 在记录时间线追加一条“SVN 提交 r… ”事件；
4. 在周报中计入代码活动统计。

## 4. 路径和行数口径

- 路径规则按前缀匹配，例如 `/trunk/src`。
- 排除规则优先于包含规则。
- 行数是 `svnlook diff` 的尽力统计；二进制文件不计行数。
- 超大提交或钩子无法完整读取 diff 时，`stats_complete` 会标为 false，但文件数和提交次数仍然保留。
- 建议排除 `/trunk/vendor`、`/trunk/dist`、`/trunk/build` 和生成文件目录。

## 5. 失败处理

`post-commit` 执行失败不会影响 SVN 提交成功。脚本只记录错误并以 0 退出，避免阻塞开发人员。

失败原因会回执给 TraceHub（`POST /api/v1/integrations/svn/sync-failures`，同样用 `TRACEHUB_TOKEN`），
写到该仓库的 `last_error` 上，「代码仓库 → 同步状态」页的“同步异常”计数和“最近错误”列就是从这里来的。
回执本身失败也不影响 SVN 提交。

## 6. 补扫

TraceHub 不保存 SVN 密码，因此服务端无法自己 `svn log` 拉取历史；补扫靠 SVN 服务器上
**对每个 revision 重跑同一个钩子脚本**：

```bash
for rev in $(seq 100 200); do
    TRACEHUB_URL=http://tracehub.example.com:18080 \
    TRACEHUB_TOKEN=<与后端 INGEST_TOKEN 相同> \
    TRACEHUB_REPOSITORY_KEY=customer-platform \
    /opt/tracehub/scripts/svn-post-commit.py /path/to/repo "$rev"
done
```

上报按“仓库 + revision”幂等，重复补扫不会产生重复数据。

## 7. 安全

- 使用只读 SVN 账号或服务端 `svnlook`，不需要把 SVN 密码写入 TraceHub。
- `TRACEHUB_TOKEN` 只授予 SVN 服务账号读取权限。
- 周报默认不发送源码内容，只发送提交说明和统计数据。
- 如果提交说明包含敏感信息，请使用内网模型或关闭大模型，保留内置规则周报。
