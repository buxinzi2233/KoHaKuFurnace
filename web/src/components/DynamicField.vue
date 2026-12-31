<script setup lang="ts">
import { computed, useId } from 'vue'
import { useAppStore } from '@/stores/app'
import KgSelect from './KgSelect.vue'
import PathInput from './PathInput.vue'
import SamplePromptsEditor from './SamplePromptsEditor.vue'

const props = withDefaults(defineProps<{
  fieldKey: string
  modelValue: any
  label?: string
  help?: string
  error?: string
  origin?: string
  choiceLabels?: Record<string, string>
  choices?: string[] | null
  multiline?: boolean
  mono?: boolean
  disabled?: boolean
  levels?: number[]
  isPreprocess?: boolean
  nullable?: boolean
  fieldType?: string
  browseMode?: 'dir' | 'file' | 'any' | false
  immediate?: boolean
}>(), { browseMode: undefined })

const emit = defineEmits<{
  'update:modelValue': [value: any]
}>()

const app = useAppStore()
const id = useId()

function cleanLabel(label: string) {
  const text = label.trim().replace(/[:\uFF1A]+$/, '').trimEnd()
  return text.replace(/\s*[(\uFF08]([^()\uFF08\uFF09]+)[)\uFF09]$/, (suffix, key) =>
    key.trim() === props.fieldKey ? '' : suffix,
  )
}

const humanLabel = computed(() => {
  const label = cleanLabel(props.label || '')
  return label && label !== props.fieldKey ? label : cleanLabel(app.fieldLabel(props.fieldKey))
})
const fieldAttrs = computed(() => ({
  id,
  disabled: props.disabled,
  'aria-label': humanLabel.value || props.fieldKey,
  'aria-describedby': props.error ? id + '-wrong' : plainHint.value ? id + '-hint' : undefined,
  'aria-invalid': props.error ? 'true' as const : undefined,
}))
const effectiveHelp = computed(
  () => props.help || app.fieldHelp(props.fieldKey, props.isPreprocess),
)
const plainHint = computed(() =>
  effectiveHelp.value.replace(/`([^`]+)`/g, '$1').replace(/\*\*([^*]+)\*\*/g, '$1'),
)

const browse = computed(() => {
  if (props.browseMode !== undefined) return props.browseMode
  const key = props.fieldKey.toLowerCase()
  if (/(^|_)dir$/.test(key) || key === 'path_scope') return 'dir'
  if (/(^|_)file$/.test(key) || ['network_weights', 'qwen3', 'vae', 'lora_weight', 'pixel_head'].includes(key)) return 'file'
  if (/(^|_)path$/.test(key) || ['src', 'out', 'cache', 'lora', 'ref', 'ref_image', 'dit', 'text_encoder', 'vocab_pack'].includes(key)) return 'any'
  return false
})

const kind = computed(() => {
  const value = props.modelValue
  const structured = (item: unknown) => item !== null && typeof item === 'object'
  if (Array.isArray(value) ? value.some(structured) : structured(value)) return 'json'
  if (props.fieldKey === 'sample_prompts') return 'prompts'
  if (props.levels?.length) return 'levels'
  if (props.fieldType === 'multi' && props.choices?.length) return 'multi'
  if (Array.isArray(value) || props.fieldType === 'list') return 'list'
  if (props.nullable && (props.fieldType === 'int' || props.fieldType === 'float')) return 'number'
  if (props.choices?.length) return 'choices'
  if (typeof value === 'boolean' || props.fieldType === 'bool') return 'bool'
  if (typeof value === 'number' || props.fieldType === 'int' || props.fieldType === 'float') return 'number'
  if (props.multiline || (typeof props.modelValue === 'string' && props.modelValue.includes('\n'))) {
    return 'multiline'
  }
  return 'text'
})

const choiceOptions = computed(() =>
  (props.choices || []).map(c => ({
    value: c,
    label: props.choiceLabels?.[c] || c,
  })),
)

const isMono = computed(() => {
  if (props.mono) return true
  const k = props.fieldKey.toLowerCase()
  return (
    k.includes('dir') ||
    k.includes('path') ||
    k.includes('file') ||
    k.includes('pattern') ||
    k.includes('model') ||
    k.includes('lora') ||
    k.includes('encoder') ||
    k.includes('cache') ||
    k.includes('lr') ||
    k.includes('optimizer')
  )
})

const listText = computed(() =>
  Array.isArray(props.modelValue) ? props.modelValue.join(', ') : '',
)

const isMultiLevels = computed(() => Array.isArray(props.modelValue) || props.fieldType === 'list')

function isLevelActive(level: number) {
  return Array.isArray(props.modelValue)
    ? props.modelValue.map(Number).includes(level)
    : Number(props.modelValue) === level
}

function toggleMulti(choice: string) {
  const current = Array.isArray(props.modelValue) ? props.modelValue.map(String) : []
  const next = current.includes(choice)
    ? current.filter(item => item !== choice)
    : [...current, choice]
  emit('update:modelValue', next)
}

function toggleLevel(level: number) {
  if (!isMultiLevels.value) {
    emit('update:modelValue', level)
    return
  }
  const selected: number[] = Array.isArray(props.modelValue)
    ? props.modelValue.map(Number).filter(n => Number.isFinite(n) && n > 0)
    : []
  const next = selected.includes(level) ? selected.filter(n => n !== level) : [...selected, level]
  if (next.length) emit('update:modelValue', next.sort((a, b) => a - b))
}

function onListInput(ev: Event) {
  const raw = (ev.target as HTMLInputElement).value
  const parts = raw.split(',').map(s => s.trim()).filter(Boolean)
  const allNums = parts.length > 0 && parts.every(s => !Number.isNaN(Number(s)))
  emit('update:modelValue', allNums ? parts.map(s => Number(s)) : parts)
}

function onNumberInput(ev: Event) {
  const raw = (ev.target as HTMLInputElement).value
  if (raw === '') {
    if (props.nullable) emit('update:modelValue', null)
    return
  }
  const n = Number(raw)
  if (!Number.isNaN(n)) emit('update:modelValue', n)
}

function onPathPicked(path: string) {
  if (props.fieldKey === 'path_scope') {
    emit('update:modelValue', path.replace(/^image_dataset(?:\/|$)/, ''))
    return
  }
  emit('update:modelValue', path)
}

function openExplain() {
  const text = effectiveHelp.value || `${props.fieldKey}`
  const escaped = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/\n/g, '<br>')
  app.showExplain(humanLabel.value || props.fieldKey, `<p>${escaped}</p>`)
}

const originTone = computed(() => {
  if (props.origin === 'method' || props.origin === 'recipe') return 'iolite'
  if (props.origin === 'preset') return 'amber'
  return ''
})
</script>

<template>
  <div class="kg-field wb-field" :class="{ all: kind === 'prompts' || kind === 'json' || kind === 'multi' }">
    <div class="name">
      <template v-if="humanLabel && humanLabel !== fieldKey">
        <span><label :for="id">{{ humanLabel }}</label></span>
        <code class="wb-field-key">{{ fieldKey }}</code>
      </template>
      <label v-else :for="id" class="kg-mono">{{ fieldKey }}</label>
      <span v-if="origin && origin !== 'base'" class="kg-badge" :class="originTone">
        {{ app.t('origin.' + origin, origin) }}
      </span>
      <button
        v-if="effectiveHelp"
        type="button"
        class="kg-btn icon quiet small kg-end flush-end wb-field-help"
        :aria-label="app.t('field.explain', undefined, { field: fieldKey })"
        @click="openExplain"
      >
        <i class="kg-i kg-i-help" />
      </button>
    </div>

    <pre v-if="kind === 'json'" class="kg-term wb-field-json">{{ JSON.stringify(modelValue, null, 2) }}</pre>
    <SamplePromptsEditor
      v-else-if="kind === 'prompts'"
      :model-value="fieldType === 'str' ? String(modelValue ?? '') : Array.isArray(modelValue) ? modelValue : modelValue ? [modelValue] : []"
      @update:model-value="emit('update:modelValue', $event)"
    />

    <!-- Boolean toggle (switch when immediate, checkbox when waiting for Save) -->
    <label v-else-if="kind === 'bool'" class="kg-check">
      <input
        type="checkbox"
        :role="immediate ? 'switch' : undefined"
        v-bind="fieldAttrs"
        :checked="Boolean(modelValue)"
        @change="emit('update:modelValue', ($event.target as HTMLInputElement).checked)"
      />
      <span>{{ modelValue ? app.t('common.enabled') : app.t('common.disabled') }}</span>
    </label>

    <!-- Multi-select choice pills -->
    <div v-else-if="kind === 'multi'" class="kg-choices" role="group" v-bind="fieldAttrs">
      <button
        v-for="c in choices"
        :key="c"
        type="button"
        class="kg-choice"
        :disabled="disabled"
        :aria-pressed="Array.isArray(modelValue) && modelValue.includes(c)"
        @click="toggleMulti(c)"
      >
        {{ choiceLabels?.[c] || c }}
      </button>
    </div>

    <!-- Choices: KgSelect for 6+ options, compact select otherwise -->
    <KgSelect
      v-else-if="kind === 'choices' && choiceOptions.length > 5"
      :id="id"
      :model-value="String(modelValue ?? '')"
      :options="choiceOptions"
      :aria-label="humanLabel || fieldKey"
      :disabled="disabled"
      :invalid="!!error"
      @update:model-value="emit('update:modelValue', $event)"
    />
    <select
      v-else-if="kind === 'choices'"
      class="kg-input"
      :class="{ mono: isMono && !choiceLabels }"
      v-bind="fieldAttrs"
      :value="String(modelValue ?? '')"
      @change="emit('update:modelValue', ($event.target as HTMLSelectElement).value)"
    >
      <option v-for="c in choices" :key="c" :value="c">{{ choiceLabels?.[c] || c }}</option>
    </select>

    <!-- Number input -->
    <input
      v-else-if="kind === 'number'"
      type="number"
      v-bind="fieldAttrs"
      :step="fieldType === 'int' ? 1 : 'any'"
      :placeholder="nullable ? app.t('common.default') : undefined"
      class="kg-input mono"
      :value="modelValue"
      @input="onNumberInput"
    />

    <div v-else-if="kind === 'levels'" class="kg-choices wb-tiers" role="group" v-bind="fieldAttrs">
      <button
        v-for="level in levels"
        :key="level"
        type="button"
        class="kg-choice kg-mono"
        :aria-pressed="isLevelActive(level)"
        :aria-disabled="isMultiLevels && Array.isArray(modelValue) && modelValue.length === 1 && isLevelActive(level)"
        @click="toggleLevel(level)"
      >
        {{ level }}
      </button>
      <input
        v-if="!isMultiLevels"
        type="number"
        step="16"
        min="256"
        class="kg-input mono wb-tier-custom"
        :value="modelValue"
        :placeholder="nullable ? app.t('common.default') : undefined"
        :disabled="disabled"
        :aria-label="humanLabel || fieldKey"
        @input="onNumberInput"
      />
    </div>

    <!-- Comma-separated list -->
    <input
      v-else-if="kind === 'list'"
      type="text"
      v-bind="fieldAttrs"
      class="kg-input mono"
      :value="listText"
      :placeholder="app.t('field.list')"
      @change="onListInput"
    />

    <!-- Multiline textarea -->
    <textarea
      v-else-if="kind === 'multiline'"
      v-bind="fieldAttrs"
      class="kg-input"
      :class="{ mono: isMono }"
      rows="3"
      :value="String(modelValue ?? '')"
      @input="emit('update:modelValue', ($event.target as HTMLTextAreaElement).value)"
    />

    <PathInput
      v-else-if="browse"
      :id="id"
      :mode="browse"
      :model-value="modelValue ?? ''"
      :browse-value="fieldKey === 'path_scope' ? 'image_dataset/' + String(modelValue || '') : undefined"
      :aria-label="humanLabel || fieldKey"
      :aria-describedby="error ? id + '-wrong' : plainHint ? id + '-hint' : undefined"
      :invalid="!!error"
      :disabled="disabled"
      @update:model-value="emit('update:modelValue', $event)"
      @browse="onPathPicked"
    />

    <input
      v-else
      type="text"
      v-bind="fieldAttrs"
      class="kg-input"
      :class="{ mono: isMono }"
      :value="modelValue ?? ''"
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
    />

    <span v-if="error" :id="id + '-wrong'" class="wrong" role="alert">{{ error }}</span>
    <span v-else-if="plainHint" :id="id + '-hint'" class="hint kg-clip-2">{{ plainHint }}</span>
  </div>
</template>
