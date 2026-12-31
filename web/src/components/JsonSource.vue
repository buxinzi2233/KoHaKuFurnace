<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useAppStore } from '@/stores/app'
import SourceEditor from './SourceEditor.vue'

const props = defineProps<{
  name: string
  values: Record<string, any>
  busy: boolean
  keys?: string[]
  validate?: (input: Record<string, any>) => boolean
}>()
const emit = defineEmits<{ apply: [patch: Record<string, any>] }>()
const source = defineModel<{ text: string; baseline: string }>('source')
const pending = defineModel<boolean>('pending', { required: true })
const app = useAppStore()
const fresh = computed(() => JSON.stringify(props.values, null, 2))
const localText = ref(source.value?.text ?? fresh.value)
const baseline = ref(source.value?.baseline ?? fresh.value)
const errorDetail = ref('')

// Keep editor synchronized when external form/preset changes occur and no invalid draft exists.
watch(fresh, next => {
  if (!errorDetail.value && !source.value) {
    localText.value = next
    baseline.value = next
  }
})

function validateJson(raw: string): { obj: Record<string, any> | null; error: string } {
  try {
    const obj = JSON.parse(raw)
    if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
      return { obj: null, error: app.t('moss.invalidJson') }
    }
    const known = new Set([...Object.keys(props.values), ...(props.keys || [])])
    const unknown = Object.keys(obj).filter(key => !known.has(key) || key === '__proto__')
    if (unknown.length) {
      return { obj: null, error: `${app.t('moss.invalidJson')} (${unknown.slice(0, 3).join(', ')})` }
    }
    if (props.validate && !props.validate(obj)) {
      return { obj: null, error: app.t('moss.invalidJson') }
    }
    return { obj: obj as Record<string, any>, error: '' }
  } catch (err: any) {
    return { obj: null, error: err?.message || app.t('moss.invalidJson') }
  }
}

const text = computed({
  get: () => localText.value,
  set: value => {
    localText.value = value
    const { obj, error } = validateJson(value)
    errorDetail.value = error
    if (!obj) {
      source.value = { text: value, baseline: baseline.value }
      pending.value = true
      return
    }
    // Live bidirectional sync: valid JSON immediately updates the form draft,
    // so users can switch Form <-> Source seamlessly without an extra "Apply" step.
    const patch: Record<string, any> = {}
    for (const [k, v] of Object.entries(obj)) {
      if (JSON.stringify(v) !== JSON.stringify(props.values[k])) patch[k] = v
    }
    source.value = undefined
    pending.value = false
    if (Object.keys(patch).length) emit('apply', patch)
  },
})

const canReset = computed(() => localText.value !== baseline.value || pending.value)

function reset() {
  localText.value = baseline.value
  errorDetail.value = ''
  source.value = undefined
  pending.value = false
  try {
    const original = JSON.parse(baseline.value)
    if (original && typeof original === 'object') emit('apply', original)
  } catch {
    // ignore
  }
}

function format() {
  const { obj } = validateJson(localText.value)
  if (obj) localText.value = JSON.stringify(obj, null, 2)
}
</script>

<template>
  <SourceEditor v-model="text" :name="name" :busy="busy" :invalid="errorDetail">
    <button type="button" class="kg-btn small quiet" :disabled="busy || !canReset" @click="reset">
      {{ app.t('common.reset') }}
    </button>
    <button type="button" class="kg-btn small" :disabled="busy || !!errorDetail" @click="format">
      {{ app.t('moss.format') }}
    </button>
  </SourceEditor>
</template>
