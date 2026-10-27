import { h } from "vue";
import { RouterLink } from "vue-router";
import { NButton, NTag } from "naive-ui";
import SvgIcon from "@/components/custom/svg-icon.vue";
import { formatDateTime } from "@/utils/common";

interface RepositoryActions {
  rowNumberOf: (rowIndex: number) => number;
  hasSelection: boolean;
  canSync: boolean;
  canEdit: boolean;
  canRemove: boolean;
  onSync: (row: Api.CodeRepository.Repository) => void;
  onEdit: (row: Api.CodeRepository.Repository) => void;
  onRemove: (row: Api.CodeRepository.Repository) => void;
}

interface StatusActions {
  rowNumberOf: (rowIndex: number) => number;
  canSync: boolean;
  onSync: (row: Api.CodeRepository.Repository) => void;
}

/** 仓库列表列定义。 */
export function createRepositoryColumns(
  actions: RepositoryActions,
): NaiveUI.TableColumn<Api.CodeRepository.Repository>[] {
  return [
    ...(actions.hasSelection
      ? [
          {
            type: "selection" as const,
            width: 44,
            align: "center" as const,
            fixed: "left" as const,
          },
        ]
      : []),
    {
      title: "序号",
      key: "index",
      width: 64,
      align: "center",
      titleAlign: "center",
      fixed: "left",
      render: (_row, index) =>
        h("span", { class: "text-12px tabular-nums text-muted" }, actions.rowNumberOf(index)),
    },
    {
      title: "仓库",
      key: "name",
      minWidth: 200,
      align: "left",
      titleAlign: "center",
      render: (row) =>
        h("div", { class: "flex min-w-0 flex-col" }, [
          h("span", { class: "truncate font-500 text-ink" }, row.name),
          h(
            "span",
            { class: "mt-2px truncate font-mono text-11px text-muted" },
            row.svn_url || "未配置 SVN 地址",
          ),
        ]),
    },
    {
      title: "项目",
      key: "project_name",
      minWidth: 130,
      align: "center",
      titleAlign: "center",
      render: (row) => row.project_name || h("span", { class: "text-muted" }, "未绑定"),
    },
    {
      title: "SVN 账号",
      key: "svn_username",
      width: 130,
      align: "center",
      titleAlign: "center",
      render: (row) =>
        row.svn_username
          ? h("span", { class: "font-mono text-12px text-ink" }, row.svn_username)
          : h("span", { class: "text-muted" }, "-"),
    },
    {
      title: "路径规则",
      key: "paths",
      minWidth: 160,
      align: "center",
      titleAlign: "center",
      ellipsis: { tooltip: true },
      render: (row) => h("span", { class: "text-12px text-muted" }, pathRuleLabel(row)),
    },
    {
      title: "最后 revision",
      key: "last_synced_revision",
      width: 120,
      align: "center",
      titleAlign: "center",
      render: (row) => h("span", { class: "tabular-nums" }, `r${row.last_synced_revision}`),
    },
    {
      title: "最后同步",
      key: "last_synced_at",
      width: 150,
      align: "center",
      titleAlign: "center",
      render: (row) =>
        h("span", { class: "tabular-nums text-12px" }, formatDateTime(row.last_synced_at)),
    },
    {
      title: "状态",
      key: "is_active",
      width: 90,
      align: "center",
      titleAlign: "center",
      render: (row) =>
        h(
          NTag,
          { size: "small", type: row.is_active ? "success" : "default", bordered: false },
          { default: () => (row.is_active ? "启用" : "停用") },
        ),
    },
    {
      title: "操作",
      key: "actions",
      width: 150,
      align: "center",
      titleAlign: "center",
      fixed: "right",
      render: (row) =>
        h("div", { class: "flex justify-center gap-4px" }, [
          actions.canEdit
            ? h(
                NButton,
                {
                  size: "small",
                  quaternary: true,
                  title: "修改",
                  onClick: () => actions.onEdit(row),
                },
                { icon: () => h(SvgIcon, { icon: "mdi:pencil-outline" }) },
              )
            : null,
          actions.canRemove
            ? h(
                NButton,
                {
                  size: "small",
                  quaternary: true,
                  type: "error",
                  title: "删除",
                  onClick: () => actions.onRemove(row),
                },
                { icon: () => h(SvgIcon, { icon: "mdi:trash-can-outline" }) },
              )
            : null,
          actions.canSync
            ? h(
                NButton,
                {
                  size: "small",
                  quaternary: true,
                  title: "同步",
                  onClick: () => actions.onSync(row),
                },
                { icon: () => h(SvgIcon, { icon: "mdi:cloud-download-outline" }) },
              )
            : null,
        ]),
    },
  ];
}

/** 提交记录列定义。 */
export function createCommitColumns(
  rowNumberOf: (rowIndex: number) => number,
): NaiveUI.TableColumn<Api.CodeRepository.Commit>[] {
  return [
    {
      title: "序号",
      key: "index",
      width: 64,
      align: "center",
      titleAlign: "center",
      fixed: "left",
      render: (_row, index) =>
        h("span", { class: "text-12px tabular-nums text-muted" }, rowNumberOf(index)),
    },
    {
      title: "Revision",
      key: "revision_label",
      width: 100,
      align: "center",
      titleAlign: "center",
      render: (row) => h("span", { class: "font-mono text-12px font-600" }, row.revision_label),
    },
    {
      title: "提交说明",
      key: "message",
      minWidth: 300,
      align: "left",
      titleAlign: "center",
      render: (row) =>
        h("div", { class: "min-w-0" }, [
          h(
            "span",
            { class: "block truncate text-13px text-ink", title: row.message },
            row.message || "无提交说明",
          ),
          row.items.length
            ? h(
                "div",
                { class: "mt-4px flex flex-wrap gap-4px" },
                row.items.map((item) =>
                  h(
                    RouterLink,
                    {
                      key: item.id,
                      to: { name: "item", params: { id: item.id } },
                      class: "rd-4px bg-primary-50 px-5px py-1px text-11px text-primary",
                    },
                    () => item.code,
                  ),
                ),
              )
            : null,
        ]),
    },
    {
      title: "提交人",
      key: "author_name",
      width: 120,
      align: "center",
      titleAlign: "center",
      render: (row) => h("span", { class: "font-mono text-12px text-ink" }, row.author_name),
    },
    {
      title: "仓库",
      key: "repository_name",
      width: 130,
      align: "center",
      titleAlign: "center",
      render: (row) => row.repository_name,
    },
    {
      title: "变更",
      key: "changed_files",
      width: 130,
      align: "center",
      titleAlign: "center",
      render: (row) =>
        h("div", { class: "flex flex-col text-11px tabular-nums" }, [
          h("span", { class: "text-ink-soft" }, `${row.changed_files} 个文件`),
          h(
            "span",
            { class: row.stats_complete ? "text-muted" : "text-warning" },
            row.stats_complete ? `+${row.added_lines} / -${row.deleted_lines}` : "行数未完整统计",
          ),
        ]),
    },
    {
      title: "提交时间",
      key: "committed_at",
      width: 150,
      align: "center",
      titleAlign: "center",
      render: (row) =>
        h("span", { class: "tabular-nums text-12px" }, formatDateTime(row.committed_at)),
    },
  ];
}

/** 同步状态页的仓库状态列。 */
export function createStatusColumns(
  actions: StatusActions,
): NaiveUI.TableColumn<Api.CodeRepository.Repository>[] {
  return [
    {
      title: "序号",
      key: "index",
      width: 64,
      align: "center",
      titleAlign: "center",
      fixed: "left",
      render: (_row, index) =>
        h("span", { class: "text-12px tabular-nums text-muted" }, actions.rowNumberOf(index)),
    },
    {
      title: "仓库",
      key: "name",
      minWidth: 200,
      align: "left",
      titleAlign: "center",
      render: (row) =>
        h("div", { class: "flex min-w-0 flex-col" }, [
          h("span", { class: "truncate font-500 text-ink" }, row.name),
          h(
            "span",
            { class: "mt-2px truncate font-mono text-11px text-muted" },
            row.svn_url || "未配置 SVN 地址",
          ),
        ]),
    },
    {
      title: "项目",
      key: "project_name",
      minWidth: 130,
      align: "center",
      titleAlign: "center",
      render: (row) => row.project_name || h("span", { class: "text-muted" }, "未绑定"),
    },
    {
      title: "状态",
      key: "is_active",
      width: 90,
      align: "center",
      titleAlign: "center",
      render: (row) =>
        h(
          NTag,
          {
            size: "small",
            type:
              row.sync_status === "running"
                ? "info"
                : row.last_error
                  ? "error"
                  : row.is_active
                    ? "success"
                    : "default",
            bordered: false,
          },
          {
            default: () =>
              row.sync_status === "running"
                ? "拉取中"
                : row.last_error
                  ? "异常"
                  : row.is_active
                    ? "正常"
                    : "停用",
          },
        ),
    },
    {
      title: "最后 revision",
      key: "last_synced_revision",
      width: 120,
      align: "center",
      titleAlign: "center",
      render: (row) => h("span", { class: "tabular-nums" }, `r${row.last_synced_revision}`),
    },
    {
      title: "最后同步",
      key: "last_synced_at",
      width: 160,
      align: "center",
      titleAlign: "center",
      render: (row) =>
        h("span", { class: "tabular-nums text-12px" }, formatDateTime(row.last_synced_at)),
    },
    {
      title: "最近错误",
      key: "last_error",
      minWidth: 260,
      align: "left",
      titleAlign: "center",
      ellipsis: { tooltip: true },
      render: (row) => row.last_error || h("span", { class: "text-muted" }, "无"),
    },
    {
      title: "操作",
      key: "actions",
      width: 90,
      align: "center",
      titleAlign: "center",
      fixed: "right",
      render: (row) =>
        actions.canSync
          ? h(
              NButton,
              {
                size: "small",
                quaternary: true,
                title: "手动拉取",
                onClick: () => actions.onSync(row),
              },
              { icon: () => h(SvgIcon, { icon: "mdi:cloud-download-outline" }) },
            )
          : null,
    },
  ];
}

/** 用最短文案概括路径过滤规则，完整值仍可从行数据追溯。 */
function pathRuleLabel(repository: Api.CodeRepository.Repository) {
  const includeCount = repository.include_paths.length;
  const excludeCount = repository.exclude_paths.length;
  if (!includeCount && !excludeCount) return "全部路径";
  if (includeCount && !excludeCount) return `包含 ${includeCount} 条规则`;
  if (!includeCount && excludeCount) return `排除 ${excludeCount} 条规则`;
  return `包含 ${includeCount} 条 · 排除 ${excludeCount} 条`;
}
