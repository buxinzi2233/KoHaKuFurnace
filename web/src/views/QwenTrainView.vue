<script setup lang="ts">
import { computed, watch } from 'vue'
import InlineError from '@/components/InlineError.vue'
import LineStageEditor from '@/components/LineStageEditor.vue'
import QuickQueueDialog from '@/components/QuickQueueDialog.vue'
import TrainingActions from '@/components/TrainingActions.vue'
import TrainingMethods from '@/components/TrainingMethods.vue'
import { useAppStore } from '@/stores/app'
import { useQwenPage } from '@/stores/linePipeline'
import { adapterOptions } from '@/utils/lineGroups'
import { useUnsavedGuard } from '@/utils/useUnsavedGuard'

const app = useAppStore()
const {
  values, schemas, drafts, pendingJson, presetValues, presetLabel, dirty, sharedChanges,
  modelReady, modelDirResolved, pageError, resetStage, discardStage,
  busy, ready, loading, saving, running, locked, enqueue, refresh, save, runAction,
} = useQwenPage('train')

useUnsavedGuard(dirty, { onDiscard: discardStage })

const adapters = computed(() =>
  adapterOptions(schemas.value.train, key => app.t('moss.adapterDesc.' + key, '')),
)
const activeAlgo = computed(() => String(values.value.train.algo || 'lora'))
const current = computed(() => adapters.value.find(option => option.key === activeAlgo.value))
const adapterHint = computed(() => app.t('moss.adapterDesc.' + activeAlgo.value, ''))

function guide() {
  const algoLabel = current.value?.label || activeAlgo.value
  const html = `<h4>${app.t('editor.adapter')} — ${algoLabel}</h4><p>${adapterHint.value}</p><p>${app.t('qwen.trainHelp')}</p>`
  app.showExplain(`${app.t('qwen.methodTitle')} — ${algoLabel}`, html, 'method')
}

watch([activeAlgo, () => app.lang], () => {
  if (!app.explainDrawer.open) return
  if (app.explainDrawer.source === 'method') guide()
  else app.closeExplain()
})
</script>

<template>
  <div class="kg-page">
    <TrainingMethods
      page-key="qwen_train"
      :title="app.t('qwen.methodTitle')"
      :path="values.train.output || 'output/qwen21/qwen21_lora.safetensors'"
      :disabled="locked"
      :adapters="adapters"
      :adapter="activeAlgo"
      :adapter-hint="adapterHint"
      @adapter="values.train.algo = $event"
      @reset="resetStage('train')"
      @explain="guide"
    />

    <InlineError
      :message="pageError"
      :retry-label="!ready ? app.t('common.refresh') : undefined"
      :dismissible="ready"
      @retry="refresh"
      @dismiss="pageError = ''"
    />

    <div v-if="ready && !modelReady" class="kg-note waits">
      <i class="kg-i kg-i-warning-alt" />
      <div class="words">
        <p>{{ app.tq('model_missing', '', { path: modelDirResolved }) }}</p>
      </div>
    </div>

    <div v-if="loading && !ready" class="kg-card kg-bones wb-editor-skeleton">
      <span class="kg-bone" style="--w: 38%; --h: 1.1rem" />
      <span class="kg-bone" style="--w: 92%; --h: 0.85rem" />
      <span class="kg-bone" style="--w: 75%; --h: 0.85rem" />
    </div>
    <LineStageEditor
      v-else-if="ready"
      v-model="values.train"
      v-model:pending="pendingJson"
      v-model:source="drafts.train"
      line="qwen"
      stage="train"
      :schema="schemas.train"
      :preset="presetValues"
      :busy="busy"
    />

    <TrainingActions
      v-if="ready"
      :dirty="dirty"
      :saving="saving"
      :disabled="locked"
      :running="running"
      :notice="sharedChanges"
      :context="[current?.label, presetLabel].filter(Boolean).join(' / ')"
      @save="save"
      @enqueue="enqueue = true"
      @start="runAction($event ? 'chain' : 'train')"
    />
    <QuickQueueDialog
      v-if="enqueue"
      line="qwen"
      :busy="busy"
      @close="enqueue = false"
      @submit="(chain, time) => runAction(chain ? 'chain' : 'train', time)"
    />
  </div>
</template>
