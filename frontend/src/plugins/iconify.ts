import { addAPIProvider } from '@iconify/vue';

/** Setup the iconify offline */
export function setupIconifyOffline() {
  const { VITE_ICONIFY_URL } = import.meta.env;

  if (VITE_ICONIFY_URL) {
    addAPIProvider('', { resources: [VITE_ICONIFY_URL] });
    return;
  }

  // 本地只打包源码实际用到的图标，避免页面运行时依赖公网 Iconify API。
  addAPIProvider('', { resources: [`${import.meta.env.BASE_URL}iconify`] });
}
