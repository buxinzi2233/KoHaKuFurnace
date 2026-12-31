<script setup lang="ts">
import { ref } from 'vue'
import { useAppStore } from '@/stores/app'

defineProps<{
  modelValue: string
  placeholder?: string
  ariaLabel?: string
  ariaControls?: string
  disabled?: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
  enter: []
  clear: []
}>()

const app = useAppStore()
const input = ref<HTMLInputElement>()

function clear() {
  emit('update:modelValue', '')
  emit('clear')
  input.value?.focus()
}

function onEnter(ev: KeyboardEvent) {
  if (!ev.isComposing) emit('enter')
}

defineExpose({
  focus: () => input.value?.focus(),
})
</script>

<template>
  <div class="kg-box">
    <i class="kg-i kg-i-search" aria-hidden="true" />
    <input
      ref="input"
      type="search"
      :value="modelValue"
      :placeholder="placeholder"
      :aria-label="ariaLabel || placeholder"
      :aria-controls="ariaControls"
      :disabled="disabled"
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
      @keydown.enter="onEnter"
      @keydown.esc="clear"
    />
    <button
      v-if="modelValue"
      type="button"
      class="kg-btn icon quiet small clear"
      :aria-label="app.t('guide.clearFilter')"
      :disabled="disabled"
      @click="clear"
    >
      <i class="kg-i kg-i-close" />
    </button>
  </div>
</template>
