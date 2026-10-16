import { useEventBus } from '@vueuse/core';

export interface ItemChangedPayload {
  id: number;
  code: string;
}

/**
 * 跨组件的轻量通知。
 *
 * 新建 / 修改记录后，列表类页面需要重新拉数据，但它们和"快速记录"、"提醒铃"不在同一条父子链上，
 * 走事件总线比"层层透传 emit"或裸 window 事件都干净。
 */
export const itemChangedBus = useEventBus<ItemChangedPayload>('tracehub:item-changed');
