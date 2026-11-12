import { h } from 'vue';
import { RouterLink } from 'vue-router';
import { NButton, NTag } from 'naive-ui';
import { formatDateTimeSeconds, formatWorklogTime } from '@/utils/common';
import SvgIcon from '@/components/common/svg-icon.vue';

export interface WorklogGroupRow {
  key: string;
  user?: Api.User.Brief | null;
  item_id?: number | null;
  code: string;
  title: string;
  project_name?: string | null;
  days: number;
  worklog_count: number;
  last_work_date: string;
  worklogs: Api.Worklog.ListItem[];
}

interface ColumnActions {
  onEdit: (row: Api.Worklog.ListItem) => void;
  onRemove: (row: Api.Worklog.ListItem) => void;
}

function dateRange(row: WorklogGroupRow) {
  const dates = row.worklogs.map(worklog => worklog.work_date).sort();

  if (!dates.length) return [row.last_work_date];

  const first = dates[0];
  const last = dates[dates.length - 1];
  return first === last ? [first] : [first, last];
}

function latestCreatedAt(row: WorklogGroupRow) {
  return row.worklogs.reduce((latest, worklog) => (worklog.created_at > latest ? worklog.created_at : latest), '');
}

function kindSummary(row: WorklogGroupRow) {
  const kinds = new Set(row.worklogs.map(worklog => worklog.kind));

  if (kinds.size > 1) return { label: '含调整', type: 'warning' as const };
  if (kinds.has('adjust')) return { label: '事后调整', type: 'warning' as const };
  return { label: '实际报工', type: 'success' as const };
}

/** 按记录汇总的列定义；展开行保留每一笔报工，避免汇总后无法修改或删除。 */
export function createWorklogGroupColumns(actions: ColumnActions): NaiveUI.TableColumn<WorklogGroupRow>[] {
  return [
    {
      type: 'expand',
      width: 34,
      renderExpand: row =>
        h('div', { class: 'worklog-group-expand' }, [
          h('div', { class: 'worklog-group-expand__head' }, `共 ${row.worklog_count} 笔报工，合计 ${row.days} 人天`),
          h(
            'div',
            { class: 'worklog-group-expand__list' },
            row.worklogs.map(worklog =>
              h('div', { key: worklog.id, class: 'worklog-group-entry' }, [
                h('div', { class: 'worklog-group-entry__main' }, [
                  h(
                    'span',
                    { class: 'worklog-group-entry__date' },
                    formatWorklogTime(worklog.work_date, worklog.created_at)
                  ),
                  h('span', { class: 'worklog-group-entry__days' }, `${worklog.days} 人天`),
                  h(
                    NTag,
                    {
                      size: 'tiny',
                      bordered: false,
                      type: worklog.kind === 'adjust' ? 'warning' : 'success'
                    },
                    { default: () => (worklog.kind === 'adjust' ? '事后调整' : '实际报工') }
                  ),
                  worklog.note
                    ? h('span', { class: 'worklog-group-entry__note', title: worklog.note }, worklog.note)
                    : null
                ]),
                h('div', { class: 'worklog-group-entry__actions' }, [
                  h(
                    NButton,
                    {
                      size: 'tiny',
                      quaternary: true,
                      type: 'primary',
                      title: '修改这笔报工',
                      onClick: () => actions.onEdit(worklog)
                    },
                    { icon: () => h(SvgIcon, { icon: 'mdi:pencil-outline' }) }
                  ),
                  h(
                    NButton,
                    {
                      size: 'tiny',
                      quaternary: true,
                      type: 'error',
                      title: '删除这笔报工',
                      onClick: () => actions.onRemove(worklog)
                    },
                    { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
                  )
                ])
              ])
            )
          )
        ])
    },
    {
      title: '日期',
      key: 'last_work_date',
      width: 156,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        const dates = dateRange(row);
        const createdAt = latestCreatedAt(row);
        const display = dates.length === 1 ? formatWorklogTime(dates[0], createdAt) : dates.join(' ~ ');
        return h(
          'span',
          {
            class: 'worklog-group__dates',
            title: createdAt ? `最近录入 ${formatDateTimeSeconds(createdAt)}` : undefined
          },
          display
        );
      }
    },
    {
      title: '工作事项',
      key: 'title',
      minWidth: 360,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'worklog-group__item' }, [
          h('div', { class: 'worklog-group__item-line' }, [
            row.item_id
              ? h(
                  RouterLink,
                  {
                    to: { name: 'ledger_item', params: { id: row.item_id } },
                    class: 'worklog-group__title worklog-group__title--link'
                  },
                  () => row.title
                )
              : h('span', { class: 'worklog-group__title' }, row.title),
            h(
              NTag,
              { size: 'tiny', bordered: false, type: row.item_id ? 'success' : 'default' },
              { default: () => (row.item_id ? '已关联' : '独立工时') }
            ),
            row.worklog_count > 1
              ? h(NTag, { size: 'tiny', bordered: false, type: 'info' }, { default: () => `${row.worklog_count} 笔` })
              : null
          ]),
          row.code ? h('div', { class: 'worklog-group__code' }, row.code) : null
        ])
    },
    {
      title: '报工人',
      key: 'user_name',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      render: row => row.user?.display_name ?? '未指派'
    },
    {
      title: '项目',
      key: 'project_name',
      width: 124,
      align: 'center',
      titleAlign: 'center',
      render: row => row.project_name || h('span', { class: 'text-muted' }, '未归类')
    },
    {
      title: '人天',
      key: 'days',
      width: 72,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: [
              'inline-flex h-24px min-w-36px items-center justify-center rd-full px-8px text-12px font-600 tabular-nums',
              'bg-primary-50 text-primary'
            ]
          },
          String(row.days)
        )
    },
    {
      title: '类别',
      key: 'kind',
      width: 88,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        const summary = kindSummary(row);
        return h(NTag, { size: 'tiny', type: summary.type, bordered: false }, { default: () => summary.label });
      }
    }
  ];
}
