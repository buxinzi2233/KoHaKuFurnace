<script setup lang="ts">
import { computed } from 'vue'
import { useAppStore } from '@/stores/app'
import { aliasesFor, type EditorMode, type Parameter, type ParameterGroup } from '@/utils/parameters'
import DynamicField from './DynamicField.vue'
import EditorToolbar from './EditorToolbar.vue'
import FieldGroup from './FieldGroup.vue'

const props = defineProps<{
  groups: ParameterGroup[]
  busy: boolean
  lockSource?: boolean
  lockForm?: boolean
  notice?: string
}>()
defineEmits<{ change: [group: string, field: Parameter, value: any] }>()
const mode = defineModel<EditorMode>('mode', { default: 'basic' })
const query = defineModel<string>('query', { default: '' })
const app = useAppStore()
const advanced = computed(() => props.groups.some(group => group.fields.some(field => field.advanced)))
const search = computed(() => query.value.trim().toLowerCase())
const visible = computed(() => {
  const q = search.value
  const exact = (field: Parameter) => field.key === q || aliasesFor(field.key).includes(q)
  const hasExact = !!q && props.groups.some(group => group.fields.some(exact))
  return props.groups.map(group => ({
    ...group,
    fields: group.fields.filter(field => {
      if (!q) return Boolean(field.advanced) === (mode.value === 'advanced')
      if (hasExact) return exact(field)
      return [field.key, field.label, field.help, app.fieldLabel(field.key),
        app.fieldHelp(field.key, field.isPreprocess), ...aliasesFor(field.key)]
        .some(text => text?.toLowerCase().includes(q))
    }),
  })).filter(group => group.fields.length)
})
</script>

<template>
  <div class="kg-card flush wb-editor" :class="{ 'with-hints': app.showFieldHints }">
    <EditorToolbar v-model="query" v-model:mode="mode" :advanced="advanced" :busy="busy"
      :lock-form="lockForm" :lock-source="lockSource" :notice="notice" :empty="!visible.length" />
    <slot v-if="mode === 'source'" name="source" />
    <template v-else>
      <FieldGroup v-for="(group, index) in visible" :key="group.name"
        :title="group.title" :foldable="mode === 'advanced' && !search" :expanded="index === 0">
        <template #actions><slot :name="'actions-' + group.name" /></template>
        <DynamicField v-for="field in group.fields" :key="field.key" :field-key="field.key"
          :model-value="field.value" :label="field.label" :levels="field.levels" :disabled="field.disabled"
          :help="field.help" :origin="field.origin" :field-type="field.fieldType" :nullable="field.nullable"
          :choices="field.choices" :choice-labels="field.choiceLabels" :multiline="field.multiline"
          :is-preprocess="field.isPreprocess" :mono="field.mono" :browse-mode="field.browseMode"
          @update:model-value="$emit('change', group.name, field, $event)" />
        <template #after><slot :name="'after-' + group.name" /></template>
      </FieldGroup>
    </template>
  </div>
</template>
