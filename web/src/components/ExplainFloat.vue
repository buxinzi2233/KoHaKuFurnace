<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { sanitizeHtml } from '@/utils/sanitizeHtml'
import { useAppStore } from '@/stores/app'

const app = useAppStore()
const route = useRoute()
const panel = ref<HTMLElement>()
const position = ref<{ left: number; top: number }>()
let drag: { id: number; x: number; y: number } | undefined

function hostBounds() {
  const host = panel.value?.offsetParent as HTMLElement | null
  if (host) return host.getBoundingClientRect()
  return new DOMRect(0, 0, window.innerWidth, window.innerHeight)
}

function place(left: number, top: number) {
  if (!panel.value) return
  const rect = panel.value.getBoundingClientRect()
  const host = hostBounds()
  const maxLeft = Math.max(8, host.width - rect.width - 8)
  const maxTop = Math.max(8, host.height - rect.height - 8)
  position.value = {
    left: Math.max(8, Math.min(left, maxLeft)),
    top: Math.max(8, Math.min(top, maxTop)),
  }
}

function resize() {
  if (position.value) place(position.value.left, position.value.top)
}

function move(ev: PointerEvent) {
  if (drag && drag.id === ev.pointerId) {
    const host = hostBounds()
    place(ev.clientX - host.left - drag.x, ev.clientY - host.top - drag.y)
  }
}

function stop(ev?: PointerEvent) {
  if (ev && drag?.id !== ev.pointerId) return
  drag = undefined
  window.removeEventListener('pointermove', move)
  window.removeEventListener('pointerup', stop)
  window.removeEventListener('pointercancel', stop)
}

function start(ev: PointerEvent) {
  if (drag || ev.button !== 0 || !panel.value) return
  const { left, top } = panel.value.getBoundingClientRect()
  drag = { id: ev.pointerId, x: ev.clientX - left, y: ev.clientY - top }
  window.addEventListener('pointermove', move)
  window.addEventListener('pointerup', stop)
  window.addEventListener('pointercancel', stop)
}

function reset() {
  stop()
  position.value = undefined
}

function onKey(ev: KeyboardEvent) {
  if (ev.key === 'Escape' && !ev.defaultPrevented && !document.querySelector('dialog[open]')) app.closeExplain()
}

watch(() => route.path, () => app.closeExplain(), { flush: 'sync' })
watch(panel, (el, _, onCleanup) => {
  if (!el) return
  const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(resize) : undefined
  observer?.observe(el)
  if (el.offsetParent) observer?.observe(el.offsetParent)
  window.addEventListener('resize', resize)
  window.addEventListener('keydown', onKey)
  onCleanup(() => {
    reset()
    observer?.disconnect()
    window.removeEventListener('resize', resize)
    window.removeEventListener('keydown', onKey)
  })
})
</script>

<template>
  <!-- Official Kohaku Gems .kg-window: floats over the workspace pane without squeezing text
       and never collides with the sticky footer bar or the console splitpane below. -->
  <Transition name="wb-float">
    <aside
      v-if="app.explainDrawer.open"
      ref="panel"
      class="kg-float kg-window wb-explain-window"
      :style="position && { left: position.left + 'px', top: position.top + 'px', right: 'auto' }"
      role="complementary"
      :aria-label="app.explainDrawer.title"
    >
      <header :title="app.t('help.drag')" @pointerdown="start" @dblclick="reset">
        <i class="kg-i kg-i-draggable kg-muted" aria-hidden="true" />
        <i class="kg-i kg-i-information kg-sapphire" aria-hidden="true" />
        <b class="kg-grow kg-clip">{{ app.explainDrawer.title }}</b>
        <button
          type="button"
          class="kg-btn icon quiet small flush-end"
          :aria-label="app.t('help.close')"
          @pointerdown.stop
          @dblclick.stop
          @click="app.closeExplain()"
        >
          <i class="kg-i kg-i-close" />
        </button>
      </header>
      <!-- eslint-disable-next-line vue/no-v-html -->
      <div class="in" v-html="sanitizeHtml(app.explainDrawer.html)" />
    </aside>
  </Transition>
</template>

<style scoped>
.wb-explain-window {
  top: 12px;
  right: 16px;
  z-index: 20;
  width: min(25rem, calc(100% - 24px));
  max-height: calc(100% - 24px);
  display: flex;
  flex-direction: column;
  overflow-wrap: anywhere;
}
.wb-explain-window > header {
  gap: 8px;
  padding-inline: 14px 12px;
  user-select: none;
}
.wb-explain-window > header:active { cursor: grabbing; }
.wb-explain-window > .in {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: grid;
  gap: var(--kg-space-2);
  font-size: var(--kg-fs-body);
  line-height: 1.65;
}
.wb-explain-window > .in :deep(code) {
  padding: 0.1em 0.24em;
  border-radius: var(--kg-radius-code);
  background: var(--kg-code);
  font-size: 0.875em;
}
.wb-explain-window > .in :deep(ul),
.wb-explain-window > .in :deep(ol) {
  padding-inline-start: 1.25em;
}
</style>
