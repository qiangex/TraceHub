// offline-icons.json 由 scripts/generate-offline-icons.mjs 生成，不要手改。
import offlineIcons from './offline-icons.json';

const availableIcons = new Set<string>(offlineIcons.icons);
const hasRemoteIconProvider = Boolean(import.meta.env.VITE_ICONIFY_URL);

/** 菜单图标来自后端配置，保存前必须确认它在当前图标源中可用。 */
export const OFFLINE_ICON_NAME_PATTERN = /^[a-z0-9-]+:[a-z0-9-]+$/;

/** 配置远程 Iconify 时由远程源决定图标是否存在，前端只校验格式。 */
export function isIconAvailable(icon: string): boolean {
  if (!OFFLINE_ICON_NAME_PATTERN.test(icon)) return false;
  return hasRemoteIconProvider || availableIcons.has(icon);
}
