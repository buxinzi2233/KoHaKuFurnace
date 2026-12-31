import { createApp } from 'vue'
import { createPinia } from 'pinia'
import '@fontsource-variable/noto-sans-sc'

import './styles/kohaku-gems.css'
import './styles/workbench.css'
import './styles/shell.css'
import './styles/forms.css'
import './styles/motion.css'

import App from './App.vue'
import { router } from './router'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
