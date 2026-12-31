<script setup lang="ts">
import { onActivated, onDeactivated, onMounted, ref, watch } from 'vue'
import { useAppStore } from '@/stores/app'
import { useMediaQuery } from '@/utils/useMediaQuery'
import KgSheet from './KgSheet.vue'

defineProps<{
  context?: string
  dirty?: boolean
  disabled: boolean
  saving?: boolean
  saveLabel?: string
  hideSave?: boolean
}>()
defineEmits<{ save: [] }>()
const app = useAppStore()
const compact = useMediaQuery('(max-width: 767px)')
const condensed = useMediaQuery('(max-width: 959px), (pointer: coarse) and (max-width: 1279px)')
const showMore = ref(false)
const hasSlotTarget = ref(typeof document !== 'undefined' && !!document.getElementById('wb-footer-slot'))
const active = ref(true)
watch(condensed, () => { showMore.value = false })

function syncSlotTarget() {
  hasSlotTarget.value = typeof document !== 'undefined' && !!document.getElementById('wb-footer-slot')
}

onMounted(syncSlotTarget)
onActivated(() => {
  active.value = true
  syncSlotTarget()
})
onDeactivated(() => {
  active.value = false
  showMore.value = false
})
</script>

<template>
  <div class="wb-footer-anchor">
    <Teleport v-if="active" :key="hasSlotTarget ? 'slot' : 'inline'" to="#wb-footer-slot" :disabled="!hasSlotTarget">
      <footer class="wb-sticky-bar">
        <slot v-if="!condensed" name="leading" />
        <span v-if="dirty" class="kg-badge amber" role="status">{{ app.t('train.unsaved') }}</span>
        <span v-if="context && !compact" class="kg-caption kg-clip" :title="context">{{ context }}</span>
        <div class="kg-acts kg-end">
          <button
            v-if="!hideSave"
            type="button"
            class="kg-btn"
            :class="{ icon: compact }"
            :disabled="disabled"
            :aria-busy="saving"
            :aria-label="saveLabel || app.t('common.save')"
            :title="saveLabel || app.t('common.save')"
            @click="$emit('save')"
          >
            <i class="kg-i kg-i-save" />
            <span v-if="!compact">{{ saveLabel || app.t('common.save') }}</span>
          </button>
          <slot v-if="!condensed" name="secondary" />
          <button
            v-else-if="$slots.leading || $slots.secondary"
            type="button"
            class="kg-btn icon"
            :aria-label="app.t('common.more')"
            :aria-expanded="showMore"
            aria-haspopup="dialog"
            @click="showMore = true"
          >
            <i class="kg-i kg-i-overflow-menu-horizontal" />
          </button>
          <slot />
        </div>
        <KgSheet v-if="showMore" :open="showMore" :title="app.t('common.more')" @close="showMore = false">
          <div class="kg-stack wb-sheet-actions" @click="showMore = false">
            <slot name="leading" />
            <slot name="secondary" />
          </div>
        </KgSheet>
      </footer>
    </Teleport>
  </div>
</template>

<style scoped>
.wb-footer-anchor { display: contents; }
.wb-sticky-bar {
  display: flex;
  flex: none;
  align-items: center;
  gap: var(--kg-space-3);
  padding: var(--kg-space-3) var(--wb-inset);
  background: var(--kg-chrome);
  border-top: 1px solid var(--kg-line-strong);
}
.wb-sticky-bar > .kg-clip { flex: 1 1 0; }
.kg-acts { flex: 0 1 auto; justify-content: end; }
.wb-sheet-actions :deep(.kg-btn:not(.icon)) { justify-self: stretch; }
@media (max-width: 767px) {
  .wb-sticky-bar { gap: var(--kg-space-2); padding-block: var(--kg-space-2); }
  .kg-acts { flex: 1; flex-wrap: nowrap; }
  .kg-acts :deep(.kg-btn:not(.icon)) { flex: 1; min-width: 0; }
  .wb-sticky-bar .kg-badge { font-size: var(--kg-fs-micro); }
}
</style>
