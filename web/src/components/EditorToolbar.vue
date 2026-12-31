<script setup lang="ts">
import { ref } from 'vue'
import { useAppStore } from '@/stores/app'
import type { EditorMode } from '@/utils/parameters'
import SearchInput from './SearchInput.vue'

defineProps<{
  advanced: boolean
  busy: boolean
  lockForm?: boolean
  lockSource?: boolean
  notice?: string
  empty: boolean
}>()
const mode = defineModel<EditorMode>('mode', { required: true })
const query = defineModel<string>({ required: true })
const app = useAppStore()
const searchBox = ref<InstanceType<typeof SearchInput>>()
const toolbar = ref<HTMLElement>()

function revealFirst() {
  const bar = toolbar.value
  const scroller = bar?.closest('.wb-scroll')
  if (!bar || !scroller) return
  const offset = bar.parentElement!.getBoundingClientRect().top - scroller.getBoundingClientRect().top
  if (offset < 0) scroller.scrollTop += offset
}

function clear() {
  revealFirst()
  query.value = ''
  searchBox.value?.focus()
}
</script>

<template>
  <div ref="toolbar" class="kg-head fused wb-editor-toolbar">
    <div class="kg-tabs on-card" role="tablist" :aria-label="app.t('common.form')" @click="revealFirst">
      <button
        type="button"
        role="tab"
        class="kg-tab"
        :aria-selected="mode === 'basic'"
        :tabindex="mode === 'basic' ? 0 : -1"
        :disabled="busy || lockForm"
        @click="mode = 'basic'"
      >
        {{ app.t('train.core') }}
      </button>
      <button
        v-if="advanced"
        type="button"
        role="tab"
        class="kg-tab"
        :aria-selected="mode === 'advanced'"
        :tabindex="mode === 'advanced' ? 0 : -1"
        :disabled="busy || lockForm"
        @click="mode = 'advanced'"
      >
        {{ app.t('train.advanced') }}
      </button>
      <button
        type="button"
        role="tab"
        class="kg-tab"
        :aria-selected="mode === 'source'"
        :tabindex="mode === 'source' ? 0 : -1"
        :title="lockSource ? notice : undefined"
        :disabled="busy || lockSource"
        @click="mode = 'source'"
      >
        {{ app.t('editor.source') }}
      </button>
    </div>
    <span v-if="notice && mode === 'source'" class="kg-caption kg-end wb-editor-notice" role="status">{{ notice }}</span>
    <template v-if="mode !== 'source'">
      <button
        type="button"
        class="kg-btn small quiet kg-end wb-hints"
        :aria-pressed="app.showFieldHints"
        @click="app.setShowFieldHints(!app.showFieldHints)"
      >
        <i class="kg-i" :class="app.showFieldHints ? 'kg-i-view-off' : 'kg-i-view'" />
        {{ app.t(app.showFieldHints ? 'editor.hideHints' : 'editor.showHints') }}
      </button>
      <SearchInput
        ref="searchBox"
        v-model="query"
        :placeholder="app.t('train.search')"
        :aria-label="app.t('train.search')"
        @update:model-value="revealFirst"
        @clear="revealFirst"
      />
    </template>
  </div>
  <div v-if="mode !== 'source' && empty" class="kg-empty small" role="status">
    <i class="kg-i kg-i-search" />
    <b>{{ app.t('moss.noFields') }}</b>
    <button v-if="query" class="kg-btn small" type="button" @click="clear">{{ app.t('guide.clearFilter') }}</button>
  </div>
</template>
