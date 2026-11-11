export const BOARD_STATUS_ORDER: Api.Item.Status[] = ['pending', 'in_progress', 'on_hold', 'done', 'wont_do'];

export const BOARD_STATUS_META: Record<Api.Item.Status, { icon: string; hint: string }> = {
  pending: { icon: 'mdi:clock-outline', hint: '等待开始' },
  in_progress: { icon: 'mdi:progress-clock', hint: '正在推进' },
  on_hold: { icon: 'mdi:pause-circle-outline', hint: '暂时挂起' },
  done: { icon: 'mdi:check-circle-outline', hint: '已经完成' },
  wont_do: { icon: 'mdi:cancel', hint: '不再跟进' }
};

export function boardStatusMeta(key: string) {
  return BOARD_STATUS_META[key as Api.Item.Status] ?? { icon: 'mdi:view-column-outline', hint: '记录分组' };
}
