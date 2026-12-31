<script setup lang="ts">
import { LANG_HTML_MAP, useAppStore } from '@/stores/app'
import { workspacePath } from '@/utils/workspacePath'

defineProps<{
  current: boolean
  source?: string
  cache?: string
  counts: { label: string; value?: number | null }[]
}>()
defineEmits<{ guide: [] }>()
const app = useAppStore()
</script>

<template>
  <section class="kg-card kg-stack">
    <header>
      <h2>{{ app.t('prep.overview') }}</h2>
      <div class="kg-row kg-end">
        <slot v-if="!current" />
        <span v-for="entry in current ? counts.slice(4) : []" :key="entry.label" class="kg-caption"
          :class="{ 'kg-amber': entry.value }">
          {{ entry.label }} <b class="kg-mono">{{ entry.value?.toLocaleString(LANG_HTML_MAP[app.lang]) ?? '—' }}</b>
        </span>
      </div>
      <button type="button" class="kg-btn quiet small flush-end" @click="$emit('guide')">
        <i class="kg-i kg-i-help" />{{ app.t('common.guide') }}
      </button>
    </header>
    <dl class="kg-facts wb-paths">
      <div>
        <dt>{{ app.t('moss.scan.src') }}</dt>
        <dd class="kg-mono kg-clip" :title="source">{{ workspacePath(source, app.health.root) }}</dd>
      </div>
      <div>
        <dt>{{ app.t('prep.folder') }}</dt>
        <dd class="kg-mono kg-clip" :title="cache">{{ workspacePath(cache, app.health.root) }}</dd>
      </div>
    </dl>
    <dl v-if="counts.length" class="kg-facts wb-counts">
      <div v-for="entry in counts.slice(0, 4)" :key="entry.label">
        <dt>{{ entry.label }}</dt>
        <dd class="kg-mono">{{ current ? entry.value?.toLocaleString(LANG_HTML_MAP[app.lang]) ?? '—' : '—' }}</dd>
      </div>
    </dl>
  </section>
</template>

<style scoped>
.wb-paths { grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: var(--kg-space-6); }
.wb-counts {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  row-gap: var(--kg-space-3);
  border-top: 1px solid var(--kg-line);
  padding-top: var(--kg-space-3);
}
dt { font-size: var(--kg-fs-caption); }
dd { margin-top: var(--kg-space-1); }
.wb-counts dd { font-size: var(--kg-fs-emphasis); font-weight: 600; }
@media (max-width: 767px) {
  .wb-paths { grid-template-columns: minmax(0, 1fr); }
  .wb-counts { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
