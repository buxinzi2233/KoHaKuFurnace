<script setup lang="ts">
import { computed, ref, useSlots } from 'vue'
import { useAppStore, type ModelMode } from '@/stores/app'
import { lineGroups, type LineField, type LineStage } from '@/utils/lineGroups'
import {
  aliasesFor,
  orderTrainingFields,
  resolutionLevels,
  trainingAdvanced,
  type EditorMode,
  type Parameter,
  type ParameterGroup,
} from '@/utils/parameters'
import JsonSource from './JsonSource.vue'
import ParameterEditor from './ParameterEditor.vue'

const props = withDefaults(defineProps<{
  line?: ModelMode
  stage: LineStage
  schema: LineField[]
  busy: boolean
  preset?: Record<string, unknown>
  recipePatch?: Record<string, unknown>
  hideAlgo?: boolean
}>(), {
  line: 'moss',
  preset: () => ({}),
  hideAlgo: true,
})

const values = defineModel<Record<string, any>>({ required: true })
const pending = defineModel<boolean>('pending', { required: true })
const source = defineModel<{ text: string; baseline: string }>('source')
const app = useAppStore()
const slots = useSlots()
const mode = ref<EditorMode>(source.value ? 'source' : 'basic')
const query = ref('')

const forwardedSlotNames = computed(() =>
  Object.keys(slots).filter(name => name.startsWith('actions-') || name.startsWith('after-')),
)

function valuesEqual(a: unknown, b: unknown): boolean {
  if (Object.is(a, b)) return true
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((v, i) => valuesEqual(v, b[i]))
  }
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    const ka = Object.keys(a as Record<string, unknown>)
    const kb = Object.keys(b as Record<string, unknown>)
    return (
      ka.length === kb.length &&
      ka.every(k => valuesEqual((a as Record<string, unknown>)[k], (b as Record<string, unknown>)[k]))
    )
  }
  return false
}

function fieldOrigin(field: LineField) {
  const current = values.value[field.name]
  if (valuesEqual(current, field.default)) return ''
  if (Object.hasOwn(props.preset, field.name) && valuesEqual(current, props.preset[field.name])) return 'preset'
  if (props.stage === 'train' && Object.hasOwn(props.recipePatch ?? {}, field.name)) return 'recipe'
  return ''
}

function groupTitle(name: string) {
  if (name === 'other') return app.t('moss.group.other')
  if (props.stage === 'train' || (props.stage === 'cache' && name === 'files')) return app.t('group.' + name)
  if (props.stage === 'cache' && name === 'options') return app.t('prep.options')
  return app.t('moss.group.' + props.stage + '.' + name)
}

function isRelevant(field: LineField) {
  if (props.stage !== 'train') return true
  const { algo = 'lora' } = values.value
  if (props.hideAlgo && field.name === 'algo') return false
  if (field.name === 'factor') return algo === 'lokr'
  if (
    algo !== 'lora' &&
    ['down_init', 'grad_init_samples', 'svd_drop_loud', 'svd_slice', 'svd_slice_count'].includes(field.name)
  ) {
    return false
  }
  return true
}

function choiceLabelsFor(field: LineField): Record<string, string> | undefined {
  if (!field.choices?.length) return undefined
  if (field.name === 'int8') {
    return {
      off: app.t('common.disabled'),
      on: app.t('common.enabled'),
      fwd: 'fwd',
      full: 'full',
      stream: 'stream',
    }
  }
  if (field.name === 'decoder') {
    return {
      vae: 'VAE',
      pixel_head: 'Pixel Head',
    }
  }
  return undefined
}

function browseModeFor(key: string): 'dir' | 'file' | 'any' | undefined {
  if ((props.stage === 'cache' && ['src', 'out'].includes(key)) || ['cache', 'out_dir', 'model_dir'].includes(key)) {
    return 'dir'
  }
  if (['prompts_file', 'lora_weight', 'pixel_head', 'te_file', 'int8_file'].includes(key)) return 'file'
  if (['output', 'lora', 'dit', 'vae', 'text_encoder', 'vocab_pack'].includes(key)) return 'any'
  return undefined
}

function fieldMeta(key: string) {
  if (props.line === 'qwen') return app.qwenField(key, props.stage === 'test')
  if (props.line === 'anima') {
    return {
      label: app.fieldLabel(key),
      help: app.fieldHelp(key),
    }
  }
  return app.mossField(key, props.stage === 'test')
}

function parameter(field: LineField): Parameter {
  const key = field.name
  const info = fieldMeta(key)
  const alias = props.stage === 'train' && aliasesFor(key)[0]
  const advanced = props.stage === 'train'
    ? trainingAdvanced(key, field.advanced)
    : props.stage === 'cache' && key === 'vae_dtype'
      ? false
      : field.advanced
  const cacheLabels: Record<string, string> = {
    src: 'moss.scan.src',
    out: 'prep.folder',
    skip_latents: 'editor.skipLatents',
    skip_text: 'editor.skipText',
    overwrite: 'field.overwrite',
  }
  const cacheLabel = props.stage === 'cache' && cacheLabels[key] ? app.t(cacheLabels[key]) : ''
  return {
    key,
    value: values.value[key],
    advanced,
    origin: fieldOrigin(field),
    label: cacheLabel || (alias && app.fieldLabel(alias)) || info.label,
    help: info.help || field.help,
    fieldType: field.type,
    nullable: field.nullable,
    choices: field.choices,
    choiceLabels: choiceLabelsFor(field),
    levels: key === 'resolution' ? resolutionLevels([1024]) : undefined,
    multiline: field.multiline || (props.stage === 'test' && key === 'negative_prompt'),
    browseMode: browseModeFor(key),
  }
}

const groups = computed<ParameterGroup[]>(() =>
  lineGroups(props.stage, props.schema.filter(isRelevant)).map(group => {
    const fields = group.fields.map(parameter)
    if (props.stage === 'cache' && group.name === 'options') {
      const priority = (field: Parameter) =>
        field.key === 'skip_latents' ? 0 : field.key === 'skip_text' ? 1 : 2
      fields.sort((a, b) => priority(a) - priority(b))
    }
    return {
      name: group.name,
      title: groupTitle(group.name),
      fields: props.stage === 'train' ? orderTrainingFields(fields) : fields,
    }
  }),
)

const conflicts = computed(() => {
  if (props.line !== 'moss' || props.stage !== 'train') return []
  const { algo, int8, up_init, mod_rank, ref_adapters } = values.value
  if (!algo || algo === 'lora') return []
  const issues = []
  if (algo === 'loha' && int8 && int8 !== 'off') issues.push({ key: 'int8', message: 'editor.lohaInt8' })
  if (up_init && up_init !== 'zero') issues.push({ key: 'up_init', message: 'editor.loraInit' })
  if (mod_rank) issues.push({ key: 'mod_rank', message: 'editor.loraMod' })
  if (ref_adapters && ref_adapters !== 'off') issues.push({ key: 'ref_adapters', message: 'editor.loraRef' })
  return issues
})
</script>

<template>
  <slot />
  <div v-for="issue in conflicts" :key="issue.key" class="kg-note waits" role="status">
    <i class="kg-i kg-i-warning-alt" />
    <span class="words">{{ app.t(issue.message) }}</span>
    <button type="button" class="kg-btn small" :disabled="pending || busy" @click="mode = 'basic'; query = issue.key">
      {{ app.t('editor.locate', undefined, { key: issue.key }) }}
    </button>
  </div>
  <ParameterEditor
    v-model:mode="mode"
    v-model:query="query"
    :groups="groups"
    :busy="busy"
    :lock-form="pending"
    :notice="pending ? app.t('moss.jsonPending') : ''"
    @change="(_, field, value) => values[field.key] = value"
  >
    <template #source>
      <JsonSource
        v-model:source="source"
        v-model:pending="pending"
        :name="stage + '.json'"
        :busy="busy"
        :values="values"
        :keys="schema.map(field => field.name)"
        @apply="Object.assign(values, $event)"
      />
    </template>
    <template v-for="slotName in forwardedSlotNames" :key="slotName" #[slotName]>
      <slot :name="slotName" />
    </template>
  </ParameterEditor>
</template>
