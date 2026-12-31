<script setup lang="ts">
import { useAppStore } from '@/stores/app'

const app = useAppStore()

function iconFor(tone: string) {
  if (tone === 'amber') return 'kg-i-warning-alt kg-amber'
  if (tone === 'iolite') return 'kg-i-information kg-iolite'
  return 'kg-i-checkmark kg-sage'
}
</script>

<template>
  <TransitionGroup
    name="wb-toast"
    tag="div"
    class="kg-toasts"
    role="status"
    aria-live="polite"
  >
    <div v-for="item in app.toasts" :key="item.id" class="kg-float kg-toast">
      <i class="kg-i" :class="iconFor(item.tone)" />
      <span>{{ item.text }}</span>
      <button
        v-if="item.undo"
        type="button"
        class="kg-btn quiet small"
        @click="item.undo(); app.dismissToast(item.id)"
      >
        {{ app.t('common.undo') }}
      </button>
    </div>
  </TransitionGroup>
</template>
