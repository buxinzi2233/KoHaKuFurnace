<script setup lang="ts">
import { useAppStore } from '@/stores/app'
import KgDialog from './KgDialog.vue'

withDefaults(defineProps<{
  open: boolean
  title: string
  confirmLabel: string
  cancelLabel?: string
  destructive?: boolean
  busy?: boolean
  wide?: string
}>(), {
  wide: '27rem',
})

const emit = defineEmits<{
  confirm: []
  cancel: []
}>()

const app = useAppStore()
</script>

<template>
  <KgDialog :open="open" :title="title" :wide="wide" @close="!busy && emit('cancel')">
    <slot />
    <template #footer>
      <div class="kg-acts end stack" style="width: 100%">
        <button type="button" class="kg-btn" :disabled="busy" @click="emit('cancel')">
          {{ cancelLabel || app.t('common.keep') }}
        </button>
        <button
          type="button"
          class="kg-btn"
          :class="destructive ? 'final' : 'main'"
          :disabled="busy"
          :aria-busy="busy"
          @click="emit('confirm')"
        >
          {{ confirmLabel }}
        </button>
      </div>
    </template>
  </KgDialog>
</template>
