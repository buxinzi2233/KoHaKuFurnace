<script lang="ts">
interface Loop {
  columns: number
  width: number
  height: number
  ms: number[]
  again?: [number, number]
}
type Loops = Record<string, Record<string, Loop>>
let loopsRequest: Promise<Loops> | undefined
const loadedSheets = new Set<string>()

function loadLoops() {
  return loopsRequest ??= fetch('/mascots/loops.json')
    .then(response => response.ok ? response.json() : {})
    .catch(() => ({}))
}
</script>

<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useAppStore } from '@/stores/app'
import { useDaemonStore, type MascotMood } from '@/stores/daemon'
import { LINE_DEFAULT_MASCOTS, MASCOTS, PAGE_DEFAULT_MASCOTS, resolveMascotSrc } from '@/constants/mascots'
import { useMediaQuery } from '@/utils/useMediaQuery'

/**
 * DragonGirlCompanion — strictly follows Kohaku-Gems.html (pieces/creatures.html):
 * - One guest per welcoming/empty/closing surface, standing flat-bottomed on the card's
 *   top-right edge via native `.kg-leans > .kg-girl` (bottom: calc(100% - 1px); inset-inline-end: 24px).
 * - Never below 64px, never cropped, never crammed into the narrow navigation rail.
 */
const props = withDefaults(
  defineProps<{
    pageKey?: string
    lineKey?: 'anima' | 'moss' | 'qwen'
    mood?: MascotMood
    size?: number
    caption?: string
  }>(),
  {
    pageKey: 'home',
    size: 124,
  },
)

const app = useAppStore()
const daemon = useDaemonStore()
const compact = useMediaQuery('(max-width: 767px)')

const activeGirlId = computed(() => {
  const pageOverride = props.pageKey ? app.mascotOverrides[props.pageKey] : undefined
  if (pageOverride && MASCOTS[pageOverride]) return pageOverride
  if (props.lineKey) {
    const lineOverride = app.mascotOverrides[`line_${props.lineKey}`]
    if (lineOverride && MASCOTS[lineOverride]) return lineOverride
    return LINE_DEFAULT_MASCOTS[props.lineKey]
  }
  if (props.pageKey && PAGE_DEFAULT_MASCOTS[props.pageKey]) {
    return PAGE_DEFAULT_MASCOTS[props.pageKey]
  }
  return LINE_DEFAULT_MASCOTS[app.modelMode] || 'kohaku'
})

const girlDef = computed(() => MASCOTS[activeGirlId.value] || MASCOTS.kohaku)
const effectiveMood = computed<MascotMood>(() => props.mood ?? daemon.mascotMood)
const safeSize = computed(() => Math.max(64, compact.value ? Math.min(props.size, 76) : props.size))
const headroomPx = computed(() => Math.max(56, safeSize.value - 10))
const staticSrc = computed(() => resolveMascotSrc(girlDef.value.id, effectiveMood.value))

const pose = computed(() => girlDef.value.poses[effectiveMood.value])
const loops = shallowRef<Loops>({})
const reduced = ref(true)
const hidden = ref(true)
const frame = ref(0)
const meta = computed(() => {
  if (reduced.value || !app.mascotsEnabled) return
  return loops.value[girlDef.value.id]?.[pose.value]
})
const sheetUrl = computed(() =>
  meta.value ? `/mascots/${girlDef.value.id}/${pose.value}.sheet.webp` : '',
)
const sheetReady = ref(false)

watch(sheetUrl, (url, _, cleanup) => {
  sheetReady.value = loadedSheets.has(url)
  if (!url || sheetReady.value) return

  const img = new Image()
  let active = true
  cleanup(() => { active = false })
  function ready() {
    loadedSheets.add(url)
    if (active) sheetReady.value = true
  }

  const canDecode = typeof img.decode === 'function'
  if (!canDecode) img.onload = ready
  img.src = url
  if (canDecode) img.decode().then(ready).catch(() => {})
})

let media: MediaQueryList | undefined
function syncMotion() {
  reduced.value = media?.matches ?? true
}
function syncVisibility() {
  hidden.value = document.hidden
}
onMounted(() => {
  media = window.matchMedia?.('(prefers-reduced-motion: reduce)')
  syncMotion()
  syncVisibility()
  media?.addEventListener?.('change', syncMotion)
  document.addEventListener('visibilitychange', syncVisibility)
})
onBeforeUnmount(() => {
  media?.removeEventListener?.('change', syncMotion)
  document.removeEventListener('visibilitychange', syncVisibility)
})

watch(() => app.mascotsEnabled && !reduced.value, async enabled => {
  if (enabled && typeof fetch === 'function') loops.value = await loadLoops()
})

let firstPass = true
watch(meta, () => {
  frame.value = 0
  firstPass = true
})
watch([meta, hidden, sheetReady], ([loop, paused, ready], _, cleanup) => {
  if (!loop?.ms.length || paused || !ready) return
  const { ms, again } = loop
  let timer: ReturnType<typeof setTimeout>
  function tick() {
    const next = (frame.value + 1) % ms.length
    if (next === 0) firstPass = false
    frame.value = again && !firstPass && frame.value === again[1] ? again[0] : next
    timer = setTimeout(tick, ms[frame.value])
  }
  timer = setTimeout(tick, ms[frame.value])
  cleanup(() => clearTimeout(timer))
})

const spriteStyle = computed(() => {
  const loop = meta.value
  if (!loop) return
  const cols = loop.columns
  const rows = Math.ceil(loop.ms.length / cols)
  const col = frame.value % cols
  const row = Math.floor(frame.value / cols)
  const x = cols > 1 ? col * 100 / (cols - 1) : 0
  const y = rows > 1 ? row * 100 / (rows - 1) : 0
  return {
    '--size': safeSize.value + 'px',
    aspectRatio: loop.width + ' / ' + loop.height,
    backgroundImage: `url('${sheetUrl.value}')`,
    backgroundSize: cols * 100 + '% ' + rows * 100 + '%',
    backgroundPosition: x + '% ' + y + '%',
  }
})

const altText = computed(() => {
  const name = app.t(girlDef.value.nameKey)
  return `${name} (${app.t('state.' + effectiveMood.value)})`
})

const bubbleText = computed(() => {
  if (props.caption) return props.caption
  if (daemon.activeJob && daemon.activeJob.state === 'running') {
    const p = daemon.progress
    const label = daemon.activeJob.label || daemon.activeJob.method || app.t('queue.job')
    if (p?.label) return `${label}, ${p.label}`
    return app.t('mascot.running', undefined, { job: label })
  }
  if (daemon.queuedCount > 0) {
    return app.t('mascot.queued', undefined, { count: daemon.queuedCount })
  }
  return ''
})
</script>

<template>
  <div
    :class="app.mascotsEnabled ? 'kg-leans wb-guest-space' : ''"
    :style="app.mascotsEnabled ? { '--wb-guest-headroom': `${headroomPx}px` } : undefined"
  >
    <div
      v-if="meta && sheetReady"
      class="kg-girl wb-girl-sprite"
      role="img"
      :aria-label="altText"
      :style="spriteStyle"
    />
    <img
      v-else-if="app.mascotsEnabled"
      class="kg-girl"
      :style="{ '--size': `${safeSize}px` }"
      :src="staticSrc"
      :alt="altText"
      decoding="async"
    />
    <div
      v-if="app.mascotsEnabled && bubbleText"
      class="wb-companion-bubble"
      :style="{ '--size': `${safeSize}px` }"
    >
      {{ bubbleText }}
    </div>
    <slot />
  </div>
</template>
