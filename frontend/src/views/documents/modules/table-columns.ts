import { h } from 'vue';
import { NInput, NInputNumber, NSelect, NTag } from 'naive-ui';
import { ITEM_STATUSES, ITEM_TYPES } from '@/constants/business';
import type { EditableDocumentEntry } from './types';

const typeOptions = ITEM_TYPES.map(entry => ({ label: entry.label, value: entry.value }));
const statusOptions = ITEM_STATUSES.map(entry => ({ label: entry.label, value: entry.value }));

/** 文档解析预览的可编辑列。 */
export function createDocumentColumns(): NaiveUI.TableColumn<EditableDocumentEntry>[] {
  return [
    { type: 'selection' },
    {
      title: '标题',
      key: 'title',
      minWidth: 300,
      render: row =>
        h(NInput, {
          value: row.title,
          size: 'small',
          'onUpdate:value': (value: string) => (row.title = value)
        })
    },
    {
      title: '类型',
      key: 'type',
      width: 108,
      render: row =>
        h(NSelect, {
          value: row.type,
          size: 'small',
          options: typeOptions,
          'onUpdate:value': (value: Api.Item.Type) => (row.type = value)
        })
    },
    {
      title: '状态',
      key: 'status',
      width: 108,
      render: row =>
        h(NSelect, {
          value: row.status,
          size: 'small',
          options: statusOptions,
          'onUpdate:value': (value: Api.Item.Status) => (row.status = value)
        })
    },
    {
      title: '估点',
      key: 'estimated_days',
      width: 104,
      render: row =>
        h(NInputNumber, {
          value: row.estimated_days ?? null,
          size: 'small',
          min: 0,
          step: 0.5,
          'onUpdate:value': (value: number | null) => (row.estimated_days = value)
        })
    },
    {
      title: '顺带报工',
      key: 'work_days',
      width: 112,
      render: row =>
        h(NInputNumber, {
          value: row.work_days,
          size: 'small',
          min: 0,
          step: 0.5,
          placeholder: '不报',
          'onUpdate:value': (value: number | null) => (row.work_days = value)
        })
    },
    {
      title: '文档日期',
      key: 'dates',
      width: 160,
      render: row => {
        const text = [row.occurred_on, row.completed_on ? `完成 ${row.completed_on}` : null].filter(Boolean).join(' → ');

        return h('span', { class: 'text-12px text-muted' }, text || '—');
      }
    },
    {
      title: '需要确认',
      key: 'warning',
      width: 220,
      render: row =>
        row.warning
          ? h(NTag, { type: 'warning', size: 'small', bordered: false }, { default: () => row.warning })
          : h('span', { class: 'text-12px text-muted' }, '—')
    }
  ];
}
