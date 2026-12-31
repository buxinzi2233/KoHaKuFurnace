<script setup lang="ts">
import { ref } from 'vue'
import { useAppStore } from '@/stores/app'
import PathPickerDialog from './PathPickerDialog.vue'

defineProps<{ modelValue?: string | null; mode: 'dir' | 'file' | 'any'; extensions?: string[]; disabled?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [path: string] }>()
const app = useAppStore()
const open = ref(false)
</script>

<template>
  <button type="button" class="kg-btn icon quiet small" :disabled="disabled" :title="app.t('picker.browse')"
    :aria-label="app.t('picker.browse')" @click="open = true">
    <i class="kg-i kg-i-folder" />
  </button>
  <PathPickerDialog v-if="open" :open="open" :mode="mode" :extensions="extensions"
    :initial-path="modelValue || ''" @select="emit('update:modelValue', $event)" @close="open = false" />
</template>
