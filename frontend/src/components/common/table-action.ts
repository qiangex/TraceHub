import { h } from 'vue';
import type { VNode } from 'vue';
import { NButton } from 'naive-ui';
import type { ButtonProps } from 'naive-ui';
import SvgIcon from '@/components/common/svg-icon.vue';

type TableActionType = ButtonProps['type'];

export interface TableActionOptions {
  label: string;
  icon: string;
  onClick?: (event: MouseEvent) => void;
  type?: TableActionType;
  disabled?: boolean;
  title?: string;
}

/** 表格操作列统一按钮：tiny、次级样式、图标在文案前。 */
export function renderTableAction(options: TableActionOptions): VNode {
  const title = options.title ?? options.label;

  return h(
    NButton,
    {
      size: 'tiny',
      quaternary: true,
      type: options.type ?? 'default',
      disabled: options.disabled,
      title,
      'aria-label': title,
      onClick: options.onClick
    },
    {
      icon: () => h(SvgIcon, { icon: options.icon }),
      default: () => options.label
    }
  );
}

/** 表格操作列统一容器：居中对齐、紧凑间距。 */
export function renderTableActions(actions: Array<VNode | null | undefined>): VNode {
  return h('div', { class: 'flex items-center justify-center gap-2px' }, actions);
}
