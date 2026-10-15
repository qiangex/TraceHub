import { createApp } from 'vue'

import App from '@/App.vue'
import '@/styles/main.css'
import 'nprogress/nprogress.css'

import { setupRouter } from '@/router'
import { setupStore } from '@/store'

const app = createApp(App)

setupStore(app)
setupRouter(app)

app.mount('#app')
