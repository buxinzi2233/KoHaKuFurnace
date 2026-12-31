<script setup lang="ts">
import { computed, watch } from 'vue'
import LineStageEditor from '@/components/LineStageEditor.vue'
import PreprocessPage from '@/components/PreprocessPage.vue'
import PreprocessPreview from '@/components/PreprocessPreview.vue'
import { useAppStore } from '@/stores/app'
import { useQwenPage } from '@/stores/linePipeline'
import { useSizePreview } from '@/utils/useSizePreview'
import { useUnsavedGuard } from '@/utils/useUnsavedGuard'

const app = useAppStore()
const {
  values, schemas, drafts, pendingJson, presetValues, scanInfo, scanCurrent, dirty, sharedChanges,
  modelReady, modelDirResolved, pageError, busy, ready, loading, saving, running, locked,
  refresh, save, runAction, discardStage,
} = useQwenPage('cache')

useUnsavedGuard(dirty, { onDiscard: discardStage })

const counts = ['images', 'latents_cached', 'text_cached', 'pairs', 'stale_text', 'duplicates']
const cacheStats = computed(() =>
  counts.map(key => ({ label: app.t('moss.scan.' + key), value: scanInfo.value[key] })),
)

const dupesCount = computed(() => Number(scanInfo.value.duplicates || 0))
const staleCount = computed(() => Number(scanInfo.value.stale_text || 0))
const blockReason = computed(() =>
  dupesCount.value > 0 ? app.tq('scan_dupes', '', { n: dupesCount.value }) : '',
)

const previewParams = computed(() => ({
  source_dir: values.value.cache.src || 'post_image_dataset/resized',
  resolution: Number(values.value.cache.resolution) || 1024,
  limit: 24,
}))
const {
  result: previewResult,
  loading: previewLoading,
  run: runPreview,
} = useSizePreview('/api/qwen/preview', previewParams, msg => { pageError.value = msg })

const showCurationBridge = computed(() => ready.value && scanCurrent.value && Number(scanInfo.value.images || 0) === 0)

function openGuide() {
  app.showExplain(app.t('nav.preprocess'), app.t('qwen.cacheHelp'), 'method')
}

watch(() => app.lang, () => {
  if (app.explainDrawer.open && app.explainDrawer.source === 'method') openGuide()
})
</script>

<template>
  <PreprocessPage
    page-key="qwen_preprocess"
    :source="values.cache.src"
    :cache="values.cache.out"
    :counts="cacheStats"
    :current="scanCurrent"
    :ready="ready"
    :loading="loading"
    :saving="saving"
    :running="running"
    :locked="locked"
    :dirty="dirty"
    :context="sharedChanges"
    :error="pageError"
    :run-disabled-reason="blockReason"
    @guide="openGuide"
    @scan="refresh"
    @save="save"
    @run="runAction('cache')"
    @dismiss-error="pageError = ''"
  >
    <div v-if="!modelReady" class="kg-note waits">
      <i class="kg-i kg-i-warning-alt" />
      <div class="words">
        <p>{{ app.tq('model_missing', '', { path: modelDirResolved }) }}</p>
      </div>
    </div>
    <div v-if="dupesCount > 0" class="kg-note failed" role="alert">
      <i class="kg-i kg-i-error-outline" />
      <div class="words">
        <p>{{ app.tq('scan_dupes', '', { n: dupesCount }) }}</p>
      </div>
    </div>
    <div v-else-if="staleCount > 0" class="kg-note waits">
      <i class="kg-i kg-i-warning-alt" />
      <div class="words">
        <p>{{ app.tq('scan_stale', '', { stale: staleCount }) }}</p>
      </div>
    </div>
    <div v-if="showCurationBridge" class="kg-note">
      <i class="kg-i kg-i-information" />
      <div class="words">
        <b>{{ app.t('prep.curationBridge') }}</b>
        <p class="kg-caption">{{ app.t('prep.curationBridgeHelp') }}</p>
      </div>
      <div class="kg-acts">
        <RouterLink class="kg-btn small" to="/curation">{{ app.t('nav.curation') }}</RouterLink>
      </div>
    </div>

    <LineStageEditor
      v-model="values.cache"
      v-model:pending="pendingJson"
      v-model:source="drafts.cache"
      line="qwen"
      stage="cache"
      :schema="schemas.cache"
      :preset="presetValues"
      :busy="busy"
    >
      <template #actions-image>
        <button
          type="button"
          class="kg-btn quiet small kg-end flush-end"
          :title="app.t('prep.inspect')"
          :aria-busy="previewLoading"
          :disabled="previewLoading"
          @click="runPreview"
        >
          <i class="kg-i kg-i-view" />{{ app.t('prep.runSizePreview') }}
        </button>
      </template>
      <template #after-image>
        <PreprocessPreview :result="previewResult" :loading="previewLoading" />
      </template>
    </LineStageEditor>
    <template #secondary>
      <button type="button" class="kg-btn" :disabled="locked || !!blockReason" @click="runAction('encode_text')">
        {{ app.t('prep.encodeText') }}
      </button>
      <button type="button" class="kg-btn" :disabled="locked || !!blockReason" @click="runAction('chain')">
        <i class="kg-i kg-i-flow-stream" />{{ app.t('train.chain') }}
      </button>
    </template>
  </PreprocessPage>
</template>
