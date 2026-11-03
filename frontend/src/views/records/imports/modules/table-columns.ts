import { h } from 'vue';
import { NDatePicker, NInput, NInputNumber, NSelect, NTag } from 'naive-ui';
import { ITEM_STATUSES, ITEM_TYPES, PRIORITIES } from '@/constants/business';
import { formatDate } from '@/utils/common';
import type { EditableDocumentEntry, EditableDocumentEntryPatch } from './types';

const typeOptions = ITEM_TYPES.map(entry => ({ label: entry.label, value: entry.value }));
const statusOptions = ITEM_STATUSES.map(entry => ({ label: entry.label, value: entry.value }));
const priorityOptions = PRIORITIES.map(entry => ({ label: entry.label, value: entry.value }));

interface ColumnActions {
  onPatch: (row: EditableDocumentEntry, patch: EditableDocumentEntryPatch) => void;
}

/** 文档解析预览的可编辑列。 */
export function createDocumentColumns(actions: ColumnActions): NaiveUI.TableColumn<EditableDocumentEntry>[] {
  return [
    { type: 'selection', width: 42, fixed: 'left' },
    {
      title: '序号',
      key: 'index',
      width: 48,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) => h('span', { class: 'text-12px tabular-nums text-muted' }, index + 1)
    },
    {
      type: 'expand',
      width: 32,
      renderExpand: row =>
        h('div', { class: 'grid gap-12px px-12px py-11px text-12px text-ink-soft' }, [
          h('div', { class: 'flex flex-wrap items-center gap-x-14px gap-y-4px text-11px text-muted' }, [
            h('span', `匹配信号：${row.matched.length ? row.matched.join(' / ') : '—'}`),
            h('span', `置信度：${Math.round(row.confidence * 100)}%`),
            row.group ? h('span', `文档分组：${row.group}`) : null
          ]),
          h('div', { class: 'grid gap-4px' }, [
            h('span', { class: 'text-11px text-muted' }, '记录内容'),
            h(
              'div',
              { class: 'max-h-140px overflow-y-auto whitespace-pre-wrap break-words leading-relaxed' },
              row.description || '—'
            )
          ]),
          h('div', { class: 'grid gap-4px' }, [
            h('span', { class: 'text-11px text-muted' }, '录入原文'),
            h(
              'pre',
              {
                class:
                  'm-0 max-h-180px overflow-y-auto whitespace-pre-wrap break-words rd-6px bg-sunken px-10px py-8px font-sans text-11px leading-relaxed text-muted'
              },
              row.raw_text || '—'
            )
          ]),
          row.images?.length
            ? h('div', { class: 'grid gap-4px' }, [
                h('span', { class: 'text-11px text-muted' }, `内嵌图片（${row.images.length}）`),
                h(
                  'div',
                  { class: 'flex flex-wrap gap-6px' },
                  row.images.map(image =>
                    h(
                      NTag,
                      { key: image.key, size: 'small', bordered: false, type: 'info' },
                      { default: () => image.filename }
                    )
                  )
                )
              ])
            : null
        ])
    },
    {
      title: '标题',
      key: 'title',
      minWidth: 252,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex min-w-0 flex-col gap-3px' }, [
          h(NInput, {
            value: row.title,
            size: 'small',
            maxlength: 255,
            placeholder: '标题不能为空',
            'onUpdate:value': (value: string) => actions.onPatch(row, { title: value })
          }),
          row.group ? h('span', { class: 'truncate text-11px text-muted' }, `分组：${row.group}`) : null,
          row.images?.length
            ? h('span', { class: 'text-11px text-info' }, `附带 ${row.images.length} 张图片`)
            : null
        ])
    },
    {
      title: '类型',
      key: 'type',
      width: 112,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(NSelect, {
          value: row.type,
          size: 'small',
          options: typeOptions,
          'onUpdate:value': (value: Api.Item.Type) => actions.onPatch(row, { type: value })
        })
    },
    {
      title: '状态',
      key: 'status',
      width: 104,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(NSelect, {
          value: row.status,
          size: 'small',
          options: statusOptions,
          'onUpdate:value': (value: Api.Item.Status) => actions.onPatch(row, { status: value })
        })
    },
    {
      title: '优先级',
      key: 'priority',
      width: 80,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(NSelect, {
          value: row.priority,
          size: 'small',
          options: priorityOptions,
          'onUpdate:value': (value: Api.Item.Priority) => actions.onPatch(row, { priority: value })
        })
    },
    {
      title: '估点',
      key: 'estimated_days',
      width: 82,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(NInputNumber, {
          value: row.estimated_days ?? null,
          size: 'small',
          min: 0,
          step: 0.5,
          precision: 1,
          showButton: false,
          placeholder: '未估',
          'onUpdate:value': (value: number | null) => actions.onPatch(row, { estimated_days: value })
        })
    },
    {
      title: '顺带报工',
      key: 'work_days',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(NInputNumber, {
          value: row.work_days,
          size: 'small',
          min: 0,
          step: 0.5,
          precision: 1,
          showButton: false,
          placeholder: '不报',
          'onUpdate:value': (value: number | null) => actions.onPatch(row, { work_days: value })
        })
    },
    {
      title: '日期',
      key: 'dates',
      width: 180,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        const occurred = row.occurred_on ? `提出 ${formatDate(row.occurred_on)}` : null;
        const completed = row.completed_on ? `完成 ${formatDate(row.completed_on)}` : null;
        const text = [occurred, completed].filter(Boolean).join('\n');

        return h('div', { class: 'flex flex-col gap-3px' }, [
          h(NDatePicker, {
            formattedValue: row.due_date ?? null,
            valueFormat: 'yyyy-MM-dd',
            type: 'date',
            size: 'small',
            clearable: true,
            placeholder: '截止日期',
            class: 'w-full',
            'onUpdate:formattedValue': (value: string | null) => actions.onPatch(row, { due_date: value })
          }),
          h('span', { class: 'whitespace-pre-line text-10px leading-relaxed text-muted' }, text || '无文档日期')
        ]);
      }
    },
    {
      title: '需要确认',
      key: 'warning',
      width: 195,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        row.warning
          ? h(
              NTag,
              { type: 'warning', size: 'small', bordered: false, style: { whiteSpace: 'normal' } },
              { default: () => row.warning }
            )
          : h('span', { class: 'text-12px text-muted' }, '—')
    }
  ];
}
