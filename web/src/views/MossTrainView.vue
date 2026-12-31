<script setup lang="ts">
import { computed, watch } from 'vue'
import InlineError from '@/components/InlineError.vue'
import LineStageEditor from '@/components/LineStageEditor.vue'
import QuickQueueDialog from '@/components/QuickQueueDialog.vue'
import TrainingActions from '@/components/TrainingActions.vue'
import TrainingMethods from '@/components/TrainingMethods.vue'
import { useAppStore } from '@/stores/app'
import { useMossPage } from '@/stores/linePipeline'
import { adapterOptions } from '@/utils/lineGroups'
import { useUnsavedGuard } from '@/utils/useUnsavedGuard'

const app = useAppStore()
const {
  values, schemas, drafts, pendingJson, presetValues, presetLabel, dirty, sharedChanges,
  recipes, activeRecipe, recipePatch, teacherNeeded, distillEnabled, pageError,
  selectRecipe, resetStage, discardStage,
  busy, ready, loading, saving, running, locked, enqueue, refresh, save, runAction,
} = useMossPage('train')

useUnsavedGuard(dirty, { onDiscard: discardStage })

const adapters = computed(() =>
  adapterOptions(schemas.value.train, key => app.t('moss.adapterDesc.' + key, '')),
)
const activeAlgo = computed(() => String(values.value.train.algo || 'lora'))
const current = computed(() => adapters.value.find(option => option.key === activeAlgo.value))
const activeRecipeConfig = computed(() => recipes.value.find(r => r.key === activeRecipe.value)?.config ?? '')
const adapterHint = computed(() => app.t('moss.adapterDesc.' + activeAlgo.value, ''))
const recipeHint = computed(() => app.t('moss.recipeDetail.' + activeRecipe.value, app.t('moss.summary.' + activeRecipe.value, '')))
const options = computed(() =>
  recipes.value.map(({ key }) => ({
    key,
    label: key === 'lora' ? app.t('editor.standard') : app.t('moss.recipe.' + key, key),
    description: app.t('moss.summary.' + key, ''),
  })),
)

function guide() {
  const algoLabel = current.value?.label || activeAlgo.value
  const recipeLabel = options.value.find(o => o.key === activeRecipe.value)?.label || activeRecipe.value
  const html = [
    `<h4>${app.t('editor.adapter')} — ${algoLabel}</h4><p>${adapterHint.value}</p>`,
    `<h4>${app.t('editor.recipe')} — ${recipeLabel}</h4><p>${recipeHint.value}</p>`,
  ].join('')
  app.showExplain(`${app.t('moss.methodTitle')} — ${algoLabel} / ${recipeLabel}`, html, 'method')
}

watch([activeAlgo, activeRecipe, () => app.lang], () => {
  if (!app.explainDrawer.open) return
  if (app.explainDrawer.source === 'method') guide()
  else app.closeExplain()
})
</script>

<template>
  <div class="kg-page">
    <TrainingMethods
      page-key="moss_train"
      :path="activeRecipeConfig"
      :disabled="locked"
      :adapters="adapters"
      :adapter-hint="adapterHint"
      :adapter="activeAlgo"
      :recipes="options"
      :recipe="activeRecipe"
      :recipe-hint="recipeHint"
      @adapter="values.train.algo = $event"
      @recipe="selectRecipe"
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
      line="moss"
      stage="train"
      :schema="schemas.train"
      :preset="presetValues"
      :recipe-patch="recipePatch"
      :busy="busy"
    >
      <div v-if="teacherNeeded && distillEnabled" class="kg-note waits">
        <i class="kg-i kg-i-information" />
        <div class="words">
          <b>{{ app.t('moss.teacher') }}</b>
          <div class="kg-caption">{{ app.t('moss.distill') }}</div>
        </div>
      </div>
    </LineStageEditor>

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
      line="moss"
      :busy="busy"
      @close="enqueue = false"
      @submit="(chain, time) => runAction(chain ? 'chain' : 'train', time)"
    />
  </div>
</template>
