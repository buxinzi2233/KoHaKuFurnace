<script setup lang="ts">
import { watch } from 'vue'
import UnifiedTestPage from '@/components/UnifiedTestPage.vue'
import { useAppStore } from '@/stores/app'
import { useQwenPage } from '@/stores/linePipeline'
import { useUnsavedGuard } from '@/utils/useUnsavedGuard'

const app = useAppStore()
const {
  values, schemas, drafts, pendingJson, presetValues, dirty, sharedChanges, testRuns,
  modelReady, modelDirResolved, pageError, busy, ready, loading, saving, running, locked,
  refresh, save, runAction, discardStage,
} = useQwenPage('test')

useUnsavedGuard(dirty, { onDiscard: discardStage })

function openGuide() {
  app.showExplain(app.t('qwen.testTitle'), app.t('qwen.testHelp'), 'method')
}

watch(() => app.lang, () => {
  if (app.explainDrawer.open && app.explainDrawer.source === 'method') openGuide()
})
</script>

<template>
  <UnifiedTestPage
    v-model="values.test"
    v-model:pending="pendingJson"
    v-model:source="drafts.test"
    line="qwen"
    page-key="qwen_test"
    :title="app.t('qwen.testTitle')"
    :path="values.test.out_dir"
    :schema="schemas.test"
    :preset="presetValues"
    :test-runs="testRuns"
    :ready="ready"
    :loading="loading"
    :saving="saving"
    :running="running"
    :busy="busy"
    :locked="locked"
    :dirty="dirty"
    :context="sharedChanges"
    :error="pageError"
    @explain="openGuide"
    @refresh="refresh"
    @save="save"
    @run="runAction('test')"
    @dismiss-error="pageError = ''"
  >
    <template #notice>
      <div v-if="ready && !modelReady" class="kg-note waits">
        <i class="kg-i kg-i-warning-alt" />
        <div class="words">
          <p>{{ app.tq('model_missing', '', { path: modelDirResolved }) }}</p>
        </div>
      </div>
    </template>
  </UnifiedTestPage>
</template>
