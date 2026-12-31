<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useAppStore, type ModelMode, type PresetItem } from '@/stores/app'
import ConfirmDialog from './ConfirmDialog.vue'
import InlineError from './InlineError.vue'
import KgDialog from './KgDialog.vue'

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()
const app = useAppStore()
const line = ref<ModelMode>(app.modelMode)
const presets = computed(() => app.presetsByLine[line.value])
const selected = computed(() =>
  line.value === 'anima' ? app.hardwarePreset : line.value === 'qwen' ? app.qwenHardwarePreset : app.mossHardwarePreset,
)
const editing = ref<string>()
const pendingDelete = ref<PresetItem | null>(null)
const label = ref('')
const description = ref('')
const raw = ref('')
const activate = ref(true)
const busy = ref(false)
const error = ref('')
type Choice = string | boolean

const fields = computed(() => {
  if (line.value === 'anima') {
    return ['blocks_to_swap', 'gradient_checkpointing', 'unsloth_offload_checkpointing', 'int8', 'stream', 'train_batch_size', 'activation_memory_budget']
  }
  if (line.value === 'qwen') {
    return ['blocks_to_swap', 'te_blocks_to_swap', 'grad_checkpointing', 'compile', 'compile_seq']
  }
  return ['int8', 'stream', 'text_encoder', 'blocks_to_swap', 'grad_checkpointing', 'act_offload_blocks', 'activation_memory_budget']
})

const quick = ref<Record<string, Choice | number>>({})
const choices = computed<Record<string, Choice[]>>(() => {
  const int8 = line.value === 'anima' ? ['off', 'fwd', 'full', 'stream'] : ['off']
  for (const p of presets.value) {
    if (typeof p.values.int8 === 'string' && !int8.includes(p.values.int8)) int8.push(p.values.int8)
  }
  return {
    int8,
    stream: ['fp32', 'bf16'],
    text_encoder: ['int8', 'fp8', 'bf16'],
    gradient_checkpointing: [true, false],
    unsloth_offload_checkpointing: [true, false],
    grad_checkpointing: [true, false],
    compile: [true, false],
    compile_seq: ['dynamic', 'static', 'off'],
  }
})

function fieldLabel(key: string) {
  if (line.value === 'qwen') return app.qwenField(key).label || app.fieldLabel(key) || key
  if (line.value === 'moss') return app.mossField(key).label || app.fieldLabel(key) || key
  return app.fieldLabel(key) || key
}

function reset(p?: PresetItem) {
  editing.value = p?.id
  pendingDelete.value = null
  error.value = ''
  label.value = p?.label ?? ''
  description.value = p?.description ?? ''
  activate.value = true
  quick.value = {}
  const extra = { ...p?.values }
  for (const key of fields.value) {
    const v = extra[key]
    if (choices.value[key]?.includes(v as Choice) || (!choices.value[key] && typeof v === 'number')) {
      quick.value[key] = v as Choice | number
      delete extra[key]
    } else quick.value[key] = ''
  }
  raw.value = Object.keys(extra).length ? JSON.stringify(extra, null, 2) : ''
}

watch(() => props.open, open => {
  if (open) {
    line.value = app.modelMode
    reset()
  }
}, { immediate: true })
watch(line, () => reset())

function summaryEntries(p: PresetItem) {
  return Object.entries(p.values).map(([k, v]) => k + '=' + JSON.stringify(v))
}

async function run(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch (err: any) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}

function save() {
  let extra
  try {
    extra = JSON.parse(raw.value.trim() || '{}')
    if (!extra || typeof extra !== 'object' || Array.isArray(extra)) throw new Error()
  } catch {
    error.value = app.t('hw.invalid')
    return
  }
  const values = Object.fromEntries(Object.entries(quick.value).filter(([, v]) => v !== ''))
  run(async () => {
    const saved = await app.saveCustomPreset({
      line: line.value,
      ...(editing.value && { id: editing.value }),
      label: label.value.trim(),
      description: description.value.trim(),
      values: { ...values, ...extra },
    })
    editing.value = saved.id
    if (activate.value) await app.selectPreset(line.value, saved.id)
    reset()
    emit('close')
    app.toast(app.t('hw.saved'))
  })
}

function confirmDelete() {
  const target = pendingDelete.value
  if (!target) return
  run(async () => {
    await app.deleteCustomPreset(line.value, target.id)
    if (editing.value === target.id) reset()
    pendingDelete.value = null
  })
}
</script>

<template>
  <KgDialog :open="open" :title="app.t('hw.manage')" wide="58rem" @close="!busy && emit('close')">
    <div class="kg-seg" role="group" :aria-label="app.t('nav.line')">
      <button v-for="mode in (['anima', 'moss', 'qwen'] as const)" :key="mode" type="button"
        :aria-pressed="mode === line" :disabled="busy" @click="line = mode">
        {{ mode === 'anima' ? 'Anima' : mode === 'qwen' ? 'Qwen' : 'MOSS' }}
      </button>
    </div>

    <InlineError :message="error" dismissible @dismiss="error = ''" />

    <div class="kg-cols wb-presets" style="--kg-min: 22rem">
      <div class="wb-preset-list">
        <div v-for="p in presets" :key="p.id" class="kg-set">
          <div class="what">
            <div class="kg-row wrap">
              <b class="kg-clip">{{ app.presetLabel(p) }}</b>
              <span v-if="p.builtin" class="kg-badge">{{ app.t('hw.builtin') }}</span>
              <span v-if="selected === p.id" class="kg-badge iolite">{{ app.t('hw.active') }}</span>
            </div>
            <p v-if="app.presetDescription(p)" class="kg-caption">{{ app.presetDescription(p) }}</p>
            <div class="wb-preset-chips">
              <code v-for="entry in summaryEntries(p)" :key="entry" class="kg-caption">{{ entry }}</code>
            </div>
          </div>
          <div class="kg-row wrap">
            <button v-if="p.id !== selected" type="button" class="kg-btn small" :disabled="busy"
              @click="run(() => app.selectPreset(line, p.id))">{{ app.t('hw.apply') }}</button>
            <template v-if="!p.builtin">
              <button type="button" class="kg-btn quiet small" :disabled="busy" @click="reset(p)">
                <i class="kg-i kg-i-edit" />{{ app.t('hw.edit') }}
              </button>
              <button type="button" class="kg-btn quiet small stop" :disabled="busy" @click="pendingDelete = p">
                <i class="kg-i kg-i-trash-can" />{{ app.t('hw.delete') }}
              </button>
            </template>
          </div>
        </div>
      </div>

      <form id="preset-form" class="kg-stack" @submit.prevent="save">
        <h3>{{ app.t(editing ? 'hw.editTitle' : 'hw.create') }}</h3>
        <div class="kg-field">
          <label for="preset-label">{{ app.t('hw.name') }}</label>
          <input id="preset-label" v-model="label" class="kg-input" name="label" required />
        </div>
        <div class="kg-field">
          <label for="preset-desc">{{ app.t('hw.description') }}</label>
          <input id="preset-desc" v-model="description" class="kg-input" name="description" />
        </div>
        <div class="kg-cols" style="--kg-min: 10rem">
          <div v-for="key in fields" :key="key" class="kg-field" :title="key">
            <label :for="'preset-f-' + key" class="kg-caption">{{ fieldLabel(key) }}</label>
            <select v-if="choices[key]" :id="'preset-f-' + key" v-model="quick[key]" :name="key" class="kg-input">
              <option value="">{{ app.t('hw.inherit') }}</option>
              <option v-for="v in choices[key]" :key="String(v)" :value="v">
                {{ typeof v === 'boolean' ? app.t(v ? 'common.enabled' : 'common.disabled') : v }}
              </option>
            </select>
            <input v-else :id="'preset-f-' + key" v-model.number="quick[key]" type="number" class="kg-input mono" :name="key"
              :placeholder="app.t('hw.inherit')" :min="key === 'train_batch_size' ? 1 : 0"
              :max="key === 'activation_memory_budget' ? 1 : undefined"
              :step="key === 'activation_memory_budget' ? 'any' : 1" />
          </div>
        </div>
        <div class="kg-field">
          <label for="preset-raw">{{ app.t('hw.json') }}</label>
          <textarea id="preset-raw" v-model="raw" class="kg-input mono" rows="3" placeholder="{}" spellcheck="false" />
        </div>
        <label class="kg-check"><input v-model="activate" type="checkbox" />{{ app.t('hw.activate') }}</label>
      </form>
    </div>

    <template #footer>
      <div class="kg-acts end stack" style="width: 100%">
        <button type="button" class="kg-btn" :disabled="busy" @click="editing ? reset() : emit('close')">
          {{ app.t('common.cancel') }}
        </button>
        <button type="submit" form="preset-form" class="kg-btn main" :disabled="busy || !label.trim()" :aria-busy="busy">
          <i class="kg-i kg-i-save" />{{ app.t('hw.save') }}
        </button>
      </div>
    </template>
  </KgDialog>

  <ConfirmDialog
    :open="!!pendingDelete"
    :title="app.t('hw.confirmDelete')"
    :confirm-label="app.t('hw.delete')"
    :cancel-label="app.t('common.keep')"
    destructive
    :busy="busy"
    @confirm="confirmDelete"
    @cancel="pendingDelete = null"
  >
    <p>{{ pendingDelete ? app.presetLabel(pendingDelete) : '' }}</p>
  </ConfirmDialog>
</template>

<style>
.wb-presets .wb-preset-list {
  align-self: start;
  max-height: 58dvh;
  overflow-y: auto;
  overflow-wrap: anywhere;
  border: 1px solid var(--kg-line);
  border-radius: var(--kg-radius-control);
  background: var(--kg-panel);
}
.wb-preset-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 6px;
  margin-top: 2px;
}
.wb-preset-chips code {
  padding: 1px 6px;
  border-radius: var(--kg-radius-code);
  background: var(--kg-code);
  overflow-wrap: anywhere;
}
.wb-presets form > .kg-cols { align-items: end; }
@media (max-width: 767px) {
  .wb-presets .wb-preset-list { max-height: 32dvh; }
}
</style>
