export const BOARD_STATUS_ORDER: Api.Item.Status[] = ['pending', 'in_progress', 'on_hold', 'done', 'wont_do'];

export const BOARD_STATUS_META: Record<Api.Item.Status, { icon: string }> = {
  pending: { icon: 'mdi:clock-outline' },
  in_progress: { icon: 'mdi:progress-clock' },
  on_hold: { icon: 'mdi:pause-circle-outline' },
  done: { icon: 'mdi:check-circle-outline' },
  wont_do: { icon: 'mdi:cancel' }
};

export function boardStatusMeta(key: string) {
  return BOARD_STATUS_META[key as Api.Item.Status] ?? { icon: 'mdi:view-column-outline' };
}
