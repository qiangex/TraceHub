import { h } from 'vue';
import { NButton, NTag } from 'naive-ui';
import { LIBRARY_IMPORT_STATUS_META, libraryCategoryColor, libraryCategoryLabel } from '@/constants/library';
import { formatDateTime } from '@/utils/common';
import SvgIcon from '@/components/common/svg-icon.vue';

interface ColumnActions {
  deleted: boolean;
  rowNumberOf: (rowIndex: number) => number;
  onOpen: (document: Api.Library.Document) => void;
  onOpenLinks: (document: Api.Library.Document) => void;
  onPreview: (document: Api.Library.Document) => void;
  onRecycle: (document: Api.Library.Document) => void;
  onRestore: (document: Api.Library.Document) => void;
  canRecycle: boolean;
  canRestore: boolean;
  canSelect: boolean;
}

/** 资料库表格：先展示资料身份和当前版本，再补充版本、依据和归属信息。 */
export function createDocumentColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Library.Document>[] {
  const selectionColumn: NaiveUI.TableColumn<Api.Library.Document>[] =
    actions.canSelect ? [{ type: 'selection', width: 44, fixed: 'left' }] : [];

  return [
    ...selectionColumn,
    {
      title: '序号',
      key: 'index',
      width: 64,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) => h('span', { class: 'text-12px tabular-nums text-muted' }, actions.rowNumberOf(index))
    },
    {
      title: '资料名称',
      key: 'title',
      minWidth: 250,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h(
          'button',
          {
            type: 'button',
            class:
              'block w-full min-w-0 cursor-pointer truncate bg-transparent p-0 text-left text-12px font-400 text-ink hover:text-primary',
            title: '查看资料详情',
            onClick: () => actions.onOpen(row)
          },
          row.title
        )
    },
    {
      title: '当前版本',
      key: 'current_version',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        const version = row.current_version;

        if (!version) return h('span', { class: 'text-12px text-muted' }, '-');

        return h(
          NTag,
          { size: 'tiny', type: 'info', bordered: false },
          {
            default: () => `V${version.version_no}`
          }
        );
      }
    },
    {
      title: '类型',
      key: 'category',
      width: 106,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: 'inline-flex items-center gap-5px text-12px',
            style: { color: libraryCategoryColor(row.category) }
          },
          [
            h('i', {
              class: 'h-6px w-6px rd-full',
              style: { background: libraryCategoryColor(row.category) }
            }),
            libraryCategoryLabel(row.category)
          ]
        )
    },
    {
      title: '导入状态',
      key: 'import_status',
      width: 104,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        const meta = LIBRARY_IMPORT_STATUS_META[row.import_status] ?? LIBRARY_IMPORT_STATUS_META.unavailable;
        return h(
          NTag,
          { size: 'tiny', type: meta.type, bordered: false, title: meta.hint },
          {
            default: () => meta.label
          }
        );
      }
    },
    {
      title: '项目',
      key: 'project',
      width: 120,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-12px text-muted' }, row.project?.name ?? '未归类')
    },
    {
      title: '版本数',
      key: 'version_count',
      width: 80,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-12px tabular-nums text-ink-soft' }, row.version_count)
    },
    {
      title: '台账关联',
      key: 'link_count',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        row.link_count
          ? h(
              NButton,
              {
                size: 'tiny',
                type: 'primary',
                secondary: true,
                title: `查看 ${row.link_count} 条关联记录`,
                onClick: (event: MouseEvent) => {
                  event.stopPropagation();
                  actions.onOpenLinks(row);
                }
              },
              { default: () => `${row.link_count} 条` }
            )
          : h('span', { class: 'text-12px text-muted' }, '未关联')
    },
    {
      title: '上传人',
      key: 'uploader',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-12px text-muted' }, row.uploader?.display_name ?? '-')
    },
    {
      title: '更新时间',
      key: 'updated_at',
      width: 142,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-11px tabular-nums text-muted' }, formatDateTime(row.updated_at))
    },
    {
      title: '操作',
      key: 'actions',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row => {
        const canOperate = actions.deleted ? actions.canRestore : actions.canRecycle;

        return h('div', { class: 'flex items-center justify-center gap-4px' }, [
          h(
            NButton,
            {
              size: 'small',
              quaternary: true,
              title: '预览当前版本',
              disabled: !row.current_version,
              onClick: (event: MouseEvent) => {
                event.stopPropagation();
                actions.onPreview(row);
              }
            },
            { icon: () => h(SvgIcon, { icon: 'mdi:eye-outline' }) }
          ),
          canOperate
            ? h(
                NButton,
                {
                  size: 'small',
                  quaternary: true,
                  type: actions.deleted ? 'success' : 'error',
                  title: actions.deleted ? '恢复资料' : '移入回收站',
                  onClick: (event: MouseEvent) => {
                    event.stopPropagation();
                    if (actions.deleted) actions.onRestore(row);
                    else actions.onRecycle(row);
                  }
                },
                {
                  icon: () =>
                    h(SvgIcon, {
                      icon: actions.deleted ? 'mdi:restore' : 'mdi:trash-can-outline'
                    })
                }
              )
            : null
        ]);
      }
    }
  ];
}
