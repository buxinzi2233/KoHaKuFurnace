<script setup lang="ts">
import { computed, useId } from 'vue'
import KgSelect from './KgSelect.vue'

export interface PickerOption {
  key: string
  label: string
  title?: string
  description?: string
}

const props = defineProps<{
  options: PickerOption[]
  selected: string
  label: string
  hint?: string
  disabled?: boolean
  menu?: boolean
  pick?: boolean
}>()

const emit = defineEmits<{ choose: [key: string] }>()
const groupName = useId()

const useSelect = computed(() => props.menu || props.options.length > 5)
const usePickCards = computed(
  () => !useSelect.value && props.options.length > 1 && (props.pick || props.options.some(o => o.description)),
)

const selectOptions = computed(() =>
  props.options.map(item => ({
    value: item.key,
    label: item.label,
    description: item.description || item.title,
  })),
)
</script>

<template>
  <div class="kg-field wb-picker" :class="{ all: usePickCards }">
    <span class="name">{{ label }}</span>

    <KgSelect
      v-if="useSelect"
      :model-value="selected"
      :options="selectOptions"
      :aria-label="label"
      :disabled="disabled"
      @update:model-value="emit('choose', $event)"
    />

    <div
      v-else-if="usePickCards"
      class="kg-cols wb-pick-grid"
      role="radiogroup"
      :aria-label="label"
    >
      <label v-for="item in options" :key="item.key" class="kg-pick">
        <input
          type="radio"
          :name="groupName"
          :value="item.key"
          :checked="selected === item.key"
          :disabled="disabled"
          @change="item.key !== selected && emit('choose', item.key)"
        />
        <b>{{ item.label }}</b>
        <span v-if="item.description || item.title">{{ item.description || item.title }}</span>
      </label>
    </div>

    <div
      v-else-if="options.length >= 1"
      class="kg-seg"
      :class="{ single: options.length === 1 }"
      role="group"
      :aria-label="label"
    >
      <button
        v-for="item in options"
        :key="item.key"
        type="button"
        :title="item.title"
        :disabled="disabled"
        :aria-pressed="selected === item.key"
        @click="item.key !== selected && emit('choose', item.key)"
      >
        {{ item.label }}
      </button>
    </div>
    <span v-else class="kg-row kg-muted" :aria-label="label">—</span>
    <p v-if="hint && !usePickCards" class="hint">{{ hint }}</p>
  </div>
</template>

<style scoped>
.wb-picker > .kg-seg { justify-self: stretch; }
.wb-picker > .kg-seg > button { flex: 1 1 0; }
.wb-picker > .kg-seg.single > button { cursor: default; }
.wb-picker > .kg-row { min-height: var(--kg-control); }
.wb-pick-grid { --kg-min: 12.5rem; gap: var(--kg-space-2); }
</style>
