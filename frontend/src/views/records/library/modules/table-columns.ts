import { h } from 'vue';
import { NButton, NTag } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { formatFileSize, libraryCategoryColor, libraryCategoryLabel } from '@/constants/library';
import { formatDateTime } from '@/utils/common';

interface ColumnActions {
  deleted: boolean;
  rowNumberOf: (rowIndex: number) => number;
  onOpen: (document: Api.Library.Document) => void;
  onPreview: (document: Api.Library.Document) => void;
  onRecycle: (document: Api.Library.Document) => void;
  onRestore: (document: Api.Library.Document) => void;
}

/** 资料库表格：先展示资料身份和当前版本，再补充版本、依据和归属信息。 */
export function createLibraryColumns(
  actions: ColumnActions
): NaiveUI.TableColumn<Api.Library.Document>[] {
  return [
    { type: 'selection', width: 44, fixed: 'left' },
    {
      title: '序号',
      key: 'index',
      width: 64,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) =>
        h('span', { class: 'text-12px tabular-nums text-muted' }, actions.rowNumberOf(index))
    },
    {
      title: '资料',
      key: 'title',
      minWidth: 250,
      align: 'left',
      titleAlign: 'left',
      render: row =>
        h('div', { class: 'flex min-w-0 flex-col gap-2px' }, [
          h(
            'button',
            {
              type: 'button',
              class:
                'block max-w-full cursor-pointer truncate bg-transparent p-0 text-left text-14px font-550 text-ink hover:text-primary',
              title: '查看资料详情',
              onClick: () => actions.onOpen(row)
            },
            row.title
          ),
          h(
            'span',
            { class: 'truncate text-11px text-muted', title: row.current_version?.original_filename ?? '' },
            row.current_version?.original_filename ?? '尚无当前版本'
          )
        ])
    },
    {
      title: '当前版本',
      key: 'current_version',
      width: 126,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        const version = row.current_version;

        if (!version) return h('span', { class: 'text-12px text-muted' }, '-');

        return h('div', { class: 'flex flex-col items-center gap-3px' }, [
          h(NTag, { size: 'tiny', type: 'info', bordered: false }, { default: () => `V${version.version_no}` }),
          h(
            'span',
            { class: 'text-10px tabular-nums text-muted' },
            `${version.extension.replace('.', '').toUpperCase()} · ${formatFileSize(version.size)}`
          )
        ]);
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
      title: '依据数',
      key: 'link_count',
      width: 80,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: ['text-12px tabular-nums', row.link_count ? 'font-600 text-primary' : 'text-muted'] },
          row.link_count
        )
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
      render: row =>
        h('span', { class: 'text-11px tabular-nums text-muted' }, formatDateTime(row.updated_at))
    },
    {
      title: '操作',
      key: 'actions',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        h('div', { class: 'flex items-center justify-center gap-4px' }, [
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
          h(
            NButton,
            {
              size: 'small',
              quaternary: true,
              type: actions.deleted ? 'primary' : 'error',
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
        ])
    }
  ];
}
