<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAppStore, type ModelMode } from '@/stores/app'
import { switchLinePath } from '@/utils/workbenchRoutes'

const router = useRouter()
const app = useAppStore()

const lines: { key: ModelMode; label: string }[] = [
  { key: 'anima', label: 'Anima' },
  { key: 'moss', label: 'MOSS' },
  { key: 'qwen', label: 'Qwen' },
]

async function switchMode(next: ModelMode) {
  if (app.modelMode === next) return
  const target = switchLinePath(router.currentRoute.value.path, next)
  await app.setModelMode(next)
  if (target && target !== router.currentRoute.value.path) {
    await router.push(target)
  }
}
</script>

<template>
  <div class="kg-seg" role="group" :aria-label="app.t('nav.line')">
    <button
      v-for="item in lines"
      :key="item.key"
      type="button"
      :aria-pressed="app.modelMode === item.key"
      @click="switchMode(item.key)"
    >
      {{ item.label }}
    </button>
  </div>
</template>
