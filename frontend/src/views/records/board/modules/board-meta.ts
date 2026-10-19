export const BOARD_STATUS_ORDER: Api.Item.Status[] = ['pending', 'in_progress', 'on_hold', 'done', 'wont_do'];

export const BOARD_STATUS_META: Record<Api.Item.Status, { icon: string; hint: string }> = {
  pending: { icon: 'mdi:clock-outline', hint: '等待排期或认领' },
  in_progress: { icon: 'mdi:progress-clock', hint: '正在推进' },
  on_hold: { icon: 'mdi:pause-circle-outline', hint: '暂缓但需关注' },
  done: { icon: 'mdi:check-circle-outline', hint: '已经收口' },
  wont_do: { icon: 'mdi:cancel', hint: '确认不处理' }
};

export function boardStatusMeta(key: string) {
  return BOARD_STATUS_META[key as Api.Item.Status] ?? { icon: 'mdi:view-column-outline', hint: '' };
}
