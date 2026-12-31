<script setup lang="ts">
import BrowseButton from './BrowseButton.vue'

const props = withDefaults(defineProps<{
  modelValue?: string | null
  mode: 'dir' | 'file' | 'any'
  extensions?: string[]
  id?: string
  name?: string
  list?: string
  placeholder?: string
  ariaLabel?: string
  ariaDescribedby?: string
  invalid?: boolean
  disabled?: boolean
  browseValue?: string
}>(), {
  modelValue: '',
})

const emit = defineEmits<{
  'update:modelValue': [value: string]
  browse: [path: string]
}>()

function onPick(path: string) {
  emit('browse', path)
  emit('update:modelValue', path)
}
</script>

<template>
  <div class="kg-box">
    <input
      :id="id"
      type="text"
      class="mono"
      :name="name"
      :list="list"
      :value="modelValue ?? ''"
      :placeholder="placeholder"
      :aria-label="ariaLabel"
      :aria-describedby="ariaDescribedby"
      :aria-invalid="invalid ? 'true' : undefined"
      :disabled="disabled"
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
    />
    <BrowseButton
      :mode="mode"
      :extensions="extensions"
      :model-value="browseValue ?? modelValue"
      :disabled="disabled"
      @update:model-value="onPick"
    />
  </div>
</template>
