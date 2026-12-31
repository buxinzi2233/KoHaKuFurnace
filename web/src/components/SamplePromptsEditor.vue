<script setup lang="ts">
import { ref, watch } from 'vue'
import { useAppStore } from '@/stores/app'

const props = defineProps<{ modelValue: string[] | string }>()
const emit = defineEmits<{ 'update:modelValue': [value: string[] | string] }>()
const app = useAppStore()

// Anima stores a list. MOSS stores prompt lines or a file path in one string.
// Keep a newly added blank row visible even when it serializes to the empty string.
const rows = ref<string[]>([])
watch(() => props.modelValue, value => {
  if (Array.isArray(value)) rows.value = value
  else if (rows.value.join('\n') !== value) rows.value = value ? value.split('\n') : []
}, { immediate: true })

function update(next: string[]) {
  rows.value = next
  emit('update:modelValue', typeof props.modelValue === 'string' ? next.join('\n') : next)
}

function replace(index: number, ...items: string[]) {
  const next = [...rows.value]
  next.splice(index, 1, ...items)
  update(next)
}

function move(index: number, offset: number) {
  const next = [...rows.value]
  next.splice(index + offset, 0, ...next.splice(index, 1))
  update(next)
}
</script>

<template>
  <div class="kg-stack close">
    <div v-for="(prompt, i) in rows" :key="i" class="kg-row">
      <textarea class="kg-input mono kg-grow" rows="2" :value="prompt"
        :aria-label="app.t('prompts.row', undefined, { index: i + 1 })"
        @input="replace(i, ($event.target as HTMLTextAreaElement).value)" />
      <button type="button" class="kg-btn icon quiet small" :disabled="i === 0"
        :aria-label="app.t('prompts.up')" @click="move(i, -1)"><i class="kg-i kg-i-arrow-up" /></button>
      <button type="button" class="kg-btn icon quiet small" :disabled="i === rows.length - 1"
        :aria-label="app.t('prompts.down')" @click="move(i, 1)"><i class="kg-i kg-i-arrow-down" /></button>
      <button type="button" class="kg-btn icon quiet small stop" :aria-label="app.t('common.remove')"
        @click="replace(i)"><i class="kg-i kg-i-trash-can" /></button>
    </div>
    <div class="kg-bar">
      <button type="button" class="kg-btn small" @click="replace(rows.length, '')">
        <i class="kg-i kg-i-add" />{{ app.t('prompts.add') }}
      </button>
      <span v-if="typeof modelValue === 'string'" class="kg-caption">{{ app.t('editor.promptFile') }}</span>
      <span v-else class="kg-caption kg-mono">{{ app.t('prompts.flags') }}</span>
    </div>
  </div>
</template>
