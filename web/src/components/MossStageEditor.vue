<script setup lang="ts">
import LineStageEditor from './LineStageEditor.vue'
import type { LineField, LineStage } from '@/utils/lineGroups'

defineProps<{
  stage: LineStage
  schema: LineField[]
  busy: boolean
  preset: Record<string, unknown>
  recipePatch?: Record<string, unknown>
}>()
const values = defineModel<Record<string, any>>({ required: true })
const pending = defineModel<boolean>('pending', { required: true })
const source = defineModel<{ text: string; baseline: string }>('source')
</script>

<template>
  <LineStageEditor
    v-model="values"
    v-model:pending="pending"
    v-model:source="source"
    line="moss"
    :stage="stage"
    :schema="schema"
    :busy="busy"
    :preset="preset"
    :recipe-patch="recipePatch"
  >
    <slot />
  </LineStageEditor>
</template>
