<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useAppStore } from '@/stores/app'

const props = defineProps<{
  open: boolean
  title?: string
  ariaLabel?: string
}>()
const emit = defineEmits<{ close: [] }>()
const app = useAppStore()
const dialogEl = ref<HTMLDialogElement | null>(null)

function syncOpen(open: boolean) {
  const el = dialogEl.value
  if (!el || el.open === open) return
  if (open) {
    if (typeof el.showModal === 'function') el.showModal()
    else el.setAttribute('open', '')
  } else if (typeof el.close === 'function') {
    el.close()
  } else {
    el.removeAttribute('open')
  }
}

onMounted(() => {
  watch(() => props.open, syncOpen, { immediate: true, flush: 'post' })
})
onBeforeUnmount(() => syncOpen(false))

function onBackdrop(ev: MouseEvent) {
  if (ev.target === dialogEl.value) emit('close')
}
</script>

<template>
  <dialog
    ref="dialogEl"
    class="kg-sheet"
    :aria-label="ariaLabel || title"
    @cancel.prevent="emit('close')"
    @click="onBackdrop"
  >
    <header v-if="title || $slots.header">
      <slot name="header"><span>{{ title }}</span></slot>
      <button
        type="button"
        class="kg-btn icon quiet small kg-end flush-end"
        :aria-label="app.t('common.close')"
        @click="emit('close')"
      >
        <i class="kg-i kg-i-close" />
      </button>
    </header>
    <div class="in kg-stack"><slot /></div>
  </dialog>
</template>
