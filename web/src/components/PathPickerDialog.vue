<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import KgDialog from './KgDialog.vue'
import SearchInput from './SearchInput.vue'

const props = withDefaults(defineProps<{
  open: boolean
  mode?: 'dir' | 'file' | 'any'
  initialPath?: string
  title?: string
  extensions?: string[]
}>(), { mode: 'any' })
const emit = defineEmits<{ select: [path: string]; close: [] }>()
const app = useAppStore()
const path = ref('')
const filter = ref('')
const busy = ref(false)
const error = ref('')
const listing = ref<{ dirs: string[]; files: string[] }>({ dirs: [], files: [] })
const parts = computed(() => path.value.split('/').filter(Boolean))
const basename = (p: string) => p.slice(p.lastIndexOf('/') + 1)
const parent = (p: string) => p.split('/').slice(0, -1).join('/')
const entries = computed(() => {
  const query = filter.value.trim().toLowerCase()
  const extensions = props.extensions?.map(ext => '.' + ext.toLowerCase().replace(/^\./, ''))
  const files = props.mode === 'dir' ? [] : listing.value.files.filter(file =>
    !extensions?.length || extensions.some(ext => file.toLowerCase().endsWith(ext)),
  )
  return [
    ...listing.value.dirs.map(p => ({ path: p, dir: true })),
    ...files.map(p => ({ path: p, dir: false })),
  ].filter(entry => basename(entry.path).toLowerCase().includes(query))
})

let request = 0
async function navigate(target: string) {
  const id = ++request
  path.value = target
  filter.value = error.value = ''
  busy.value = true
  try {
    const result = await api.get('/api/fs/list?path=' + encodeURIComponent(target))
    if (id !== request) return
    path.value = result.path ?? target
    listing.value = { dirs: result.dirs || [], files: result.files || [] }
  } catch (err) {
    if (id === request) error.value = err instanceof Error ? err.message : app.t('picker.error')
  } finally {
    if (id === request) busy.value = false
  }
}

watch(() => props.open, open => {
  if (!open) {
    request++
    return
  }
  const initial = (props.initialPath || '').trim().replaceAll('\\', '/').replace(/\/+$/, '')
  if (initial === '.') return navigate('')
  const file = props.mode !== 'dir' && /\.[^./]+$/.test(initial)
  navigate(file ? parent(initial) : initial)
}, { immediate: true })

function select(value: string) {
  emit('select', value || '.')
  emit('close')
}
</script>

<template>
  <KgDialog :open="open" :title="title || app.t('picker.title')" wide="36rem" @close="emit('close')">
    <nav class="kg-bar" :aria-label="app.t('picker.title')">
      <button type="button" class="kg-btn icon quiet small" :disabled="!path"
        :aria-label="app.t('picker.up')" @click="navigate(parent(path))">
        <i class="kg-i kg-i-arrow-up" />
      </button>
      <button type="button" class="kg-btn quiet small" @click="navigate('')">{{ app.t('picker.root') }}</button>
      <template v-for="(part, i) in parts" :key="i">
        <span class="kg-muted">/</span>
        <button type="button" class="kg-btn quiet small" style="max-width: 100%"
          @click="navigate(parts.slice(0, i + 1).join('/'))">
          <span class="kg-mono kg-clip">{{ part }}</span>
        </button>
      </template>
    </nav>

    <SearchInput
      v-model="filter"
      :placeholder="app.t('picker.filter')"
      :aria-label="app.t('picker.filter')"
    />

    <div class="wb-picker-list" :aria-busy="busy">
      <div v-if="busy" class="kg-bones" style="padding: var(--kg-space-3)"><span class="kg-bone" /></div>
      <div v-else-if="error" class="kg-empty small kg-coral">{{ error }}</div>
      <div v-else-if="!entries.length" class="kg-empty small">{{ app.t('picker.empty') }}</div>
      <div v-else class="kg-list">
        <button v-for="entry in entries" :key="entry.path" type="button" class="kg-item"
          :title="entry.path" @click="entry.dir ? navigate(entry.path) : select(entry.path)">
          <i class="kg-i" :class="entry.dir ? 'kg-i-folder kg-amber' : 'kg-i-document'" />
          <span class="kg-mono kg-clip">{{ basename(entry.path) }}</span>
          <i v-if="entry.dir" class="kg-i kg-i-chevron-right kg-end" />
        </button>
      </div>
    </div>

    <template #footer>
      <div class="kg-acts end stack" style="width: 100%">
        <button type="button" class="kg-btn" @click="emit('close')">{{ app.t('common.cancel') }}</button>
        <button v-if="mode !== 'file'" type="button" class="kg-btn main" :disabled="busy || !!error"
          @click="select(path)">{{ app.t('picker.choose') }}</button>
      </div>
    </template>
  </KgDialog>
</template>

<style scoped>
.wb-picker-list {
  height: min(40vh, 22rem);
  overflow: auto;
  border: 1px solid var(--kg-line);
  border-radius: var(--kg-radius-control);
  background: var(--kg-panel);
}
</style>
