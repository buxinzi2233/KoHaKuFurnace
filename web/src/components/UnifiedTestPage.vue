<script setup lang="ts">
import { computed } from 'vue'
import { useAppStore, type ModelMode } from '@/stores/app'
import type { LineField } from '@/utils/lineGroups'
import type { TestRun } from '@/stores/linePipeline'
import DragonGirlCompanion from './DragonGirlCompanion.vue'
import FormActions from './FormActions.vue'
import InlineError from './InlineError.vue'
import LineStageEditor from './LineStageEditor.vue'
import MethodCard from './MethodCard.vue'
import MossOutputs from './MossOutputs.vue'

const props = defineProps<{
  line: ModelMode
  title: string
  path?: string
  schema: LineField[]
  preset?: Record<string, unknown>
  testRuns: TestRun[]
  ready: boolean
  loading: boolean
  saving: boolean
  running: boolean
  busy: boolean
  locked: boolean
  dirty: boolean
  context?: string
  error?: string
  pageKey?: string
}>()

defineEmits<{
  explain: []
  refresh: []
  save: []
  run: []
  dismissError: []
}>()

const values = defineModel<Record<string, any>>({ required: true })
const pending = defineModel<boolean>('pending', { required: true })
const source = defineModel<{ text: string; baseline: string }>('source')
const app = useAppStore()
const recentTitle = computed(() =>
  props.line === 'anima'
    ? app.t('anima.recent')
    : props.line === 'qwen'
      ? app.t('qwen.recent')
      : app.t('moss.recent'),
)
</script>

<template>
  <div class="kg-page">
    <DragonGirlCompanion :page-key="pageKey || (line === 'anima' ? 'test' : line + '_test')" :size="88">
      <MethodCard :title="title" :path="path || ''" guide @explain="$emit('explain')">
        <template #detail><slot name="notice" /></template>
      </MethodCard>
    </DragonGirlCompanion>

    <InlineError
      :message="error"
      :retry-label="!ready ? app.t('common.refresh') : undefined"
      :dismissible="ready"
      @retry="$emit('refresh')"
      @dismiss="$emit('dismissError')"
    />

    <div v-if="loading && !ready" class="kg-card kg-bones wb-editor-skeleton">
      <span class="kg-bone" style="--w: 38%; --h: 1.1rem" />
      <span class="kg-bone" style="--w: 90%; --h: 0.85rem" />
      <span class="kg-bone" style="--w: 72%; --h: 0.85rem" />
    </div>
    <LineStageEditor
      v-else-if="ready"
      v-model="values"
      v-model:pending="pending"
      v-model:source="source"
      :line="line"
      stage="test"
      :schema="schema"
      :preset="preset"
      :busy="busy"
    />

    <MossOutputs
      v-if="ready"
      :title="recentTitle"
      :runs="testRuns"
      :busy="busy"
      :page-key="pageKey || (line + '_test')"
      hide-mascot
      @refresh="$emit('refresh')"
    />

    <FormActions
      v-if="ready"
      :context="context"
      :dirty="dirty"
      :saving="saving"
      :disabled="locked"
      @save="$emit('save')"
    >
      <button type="button" class="kg-btn main" :disabled="locked" :aria-busy="running" @click="$emit('run')">
        <i class="kg-i kg-i-play" />{{ app.t('moss.runTest') }}
      </button>
    </FormActions>
  </div>
</template>
