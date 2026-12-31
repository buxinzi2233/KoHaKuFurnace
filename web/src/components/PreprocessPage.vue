<script setup lang="ts">
import { useAppStore } from '@/stores/app'
import CacheOverview from './CacheOverview.vue'
import DragonGirlCompanion from './DragonGirlCompanion.vue'
import FormActions from './FormActions.vue'
import InlineError from './InlineError.vue'

defineProps<{
  pageKey?: string
  context?: string
  source?: string
  cache?: string
  counts: { label: string; value?: number | null }[]
  current: boolean
  ready: boolean
  loading: boolean
  saving: boolean
  running: boolean
  locked: boolean
  dirty: boolean
  runLabel?: string
  destructive?: boolean
  error?: string
  runDisabledReason?: string
}>()
defineEmits<{ guide: []; scan: []; save: []; run: []; dismissError: [] }>()
const app = useAppStore()
</script>

<template>
  <div class="kg-page">
    <DragonGirlCompanion :page-key="pageKey || 'preprocess'" :size="88">
      <CacheOverview :source="source" :cache="cache" :counts="counts" :current="current" @guide="$emit('guide')">
        <p v-if="ready && !current" class="kg-caption" role="status">{{ app.t('moss.scan.saveFirst') }}</p>
      </CacheOverview>
    </DragonGirlCompanion>

    <InlineError
      :message="error"
      :retry-label="!ready ? app.t('common.refresh') : undefined"
      :dismissible="ready"
      @retry="$emit('scan')"
      @dismiss="$emit('dismissError')"
    />

    <div v-if="loading && !ready" class="kg-card kg-bones wb-editor-skeleton">
      <span class="kg-bone" style="--w: 38%; --h: 1.1rem" />
      <span class="kg-bone" style="--w: 92%; --h: 0.85rem" />
      <span class="kg-bone" style="--w: 76%; --h: 0.85rem" />
    </div>
    <slot v-else-if="ready" />
    <div v-else-if="!error" class="kg-note failed" role="alert">
      <i class="kg-i kg-i-error-outline" />
      <span class="words">{{ app.t('train.loadError') }}</span>
      <button class="kg-btn small" type="button" @click="$emit('scan')">{{ app.t('common.refresh') }}</button>
    </div>

    <FormActions
      v-if="ready"
      :context="runDisabledReason || context"
      :dirty="dirty"
      :saving="saving"
      :disabled="locked"
      :save-label="app.t('prep.save')"
      @save="$emit('save')"
    >
      <template #leading>
        <button
          type="button"
          class="kg-btn quiet flush"
          :disabled="locked || !current"
          :title="!current ? app.t('moss.scan.saveFirst') : undefined"
          :aria-busy="loading"
          @click="$emit('scan')"
        >
          <i class="kg-i kg-i-renew" />{{ app.t('merge.rescan') }}
        </button>
      </template>
      <template #secondary><slot name="secondary" /></template>
      <button
        type="button"
        class="kg-btn"
        :class="destructive ? 'stop' : 'main'"
        :disabled="locked || !!runDisabledReason"
        :title="runDisabledReason || undefined"
        :aria-busy="running"
        @click="$emit('run')"
      >
        <i class="kg-i kg-i-play" />{{ runLabel || app.t('editor.preprocess') }}
      </button>
    </FormActions>
  </div>
</template>
