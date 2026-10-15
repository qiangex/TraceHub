import type { App } from 'vue'
import { createPinia } from 'pinia'

/** 挂载 Pinia。各域 store 都放在 store/modules 下，按业务域拆分。 */
export function setupStore(app: App) {
  app.use(createPinia())
}
