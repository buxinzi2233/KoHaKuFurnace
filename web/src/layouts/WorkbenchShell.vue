<script setup lang="ts">
import { useMediaQuery } from '@/utils/useMediaQuery'
import { routeStage } from '@/utils/workbenchRoutes'
import WorkbenchNav from './WorkbenchNav.vue'
import LineSwitch from './LineSwitch.vue'
import KgDialog from '@/components/KgDialog.vue'
import KgSelect from '@/components/KgSelect.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import InlineError from '@/components/InlineError.vue'
import { LANGUAGE_NAMES } from '@/i18n/loader'
import { computed, ref, watch, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { Splitpanes, Pane } from 'splitpanes'
import 'splitpanes/dist/splitpanes.css'
import { useAppStore, type LangCode } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import LiveConsoleDock from '@/components/LiveConsoleDock.vue'
import PresetManagerDialog from '@/components/PresetManagerDialog.vue'
import ExplainFloat from '@/components/ExplainFloat.vue'
import ToastHost from '@/components/ToastHost.vue'
import { answerRouteLeave, pendingRouteLeave } from '@/utils/useUnsavedGuard'

const app = useAppStore()
const daemon = useDaemonStore()
const route = useRoute()
const compact = useMediaQuery('(max-width: 767px)')
const collapsed = useMediaQuery('(min-width: 768px) and (max-width: 1179px)')
const prefersDark = useMediaQuery('(prefers-color-scheme: dark)')
const drawer = ref(false)
const scroller = ref<HTMLElement>()

// Retain peer editors across Anima / MOSS / Qwen only while comparing the same stage.
const editorStage = computed(() => {
  const stage = routeStage(route.path)
  return stage === 'preprocess' || stage === 'train' || stage === 'test' || stage === 'paired' ? stage : ''
})

watch(() => route.path, () => {
  drawer.value = false
  app.shellError = ''
  if (compact.value) app.consoleOpen = false
  if (scroller.value) scroller.value.scrollTop = 0
})
watch([compact, collapsed], () => { drawer.value = false })

watch(() => app.consoleOpen, open => {
  if (open && compact.value) app.closeExplain()
})

function navigateTabs(event: KeyboardEvent) {
  if (event.altKey || event.ctrlKey || event.metaKey || event.defaultPrevented) return
  const target = event.target
  if (!(target instanceof HTMLButtonElement) || target.role !== 'tab') return
  const group = target.closest('[role="tablist"]')
  if (!group) return
  const tabs = Array.from(group.querySelectorAll<HTMLButtonElement>('button[role="tab"]:enabled'))
  const current = tabs.indexOf(target)
  const last = tabs.length - 1
  let next: number
  switch (event.key) {
    case 'ArrowLeft': next = current === 0 ? last : current - 1; break
    case 'ArrowRight': next = current === last ? 0 : current + 1; break
    case 'Home': next = 0; break
    case 'End': next = last; break
    default: return
  }
  event.preventDefault()
  tabs[next]?.focus()
  tabs[next]?.click()
}

const mobileNav = computed(() => {
  const mode = app.modelMode
  return [
    { to: '/', icon: 'kg-i-home', label: app.t('nav.home') },
    {
      to: mode === 'moss' ? '/moss/preprocess' : mode === 'qwen' ? '/qwen/preprocess' : '/preprocess',
      icon: 'kg-i-flow-stream',
      label: app.t('nav.prep'),
    },
    {
      to: mode === 'moss' ? '/moss/train' : mode === 'qwen' ? '/qwen/train' : '/train',
      icon: 'kg-i-settings-adjust',
      label: app.t('nav.train'),
    },
    {
      to: mode === 'moss' ? '/moss/test' : mode === 'qwen' ? '/qwen/test' : '/test',
      icon: 'kg-i-image',
      label: app.t('nav.testShort'),
    },
    { to: '/queue', icon: 'kg-i-list', label: app.t('nav.queue') },
  ]
})

function onLangChange(ev: Event) {
  const code = (ev.target as HTMLSelectElement).value as LangCode
  app.setLanguage(code)
}

const managing = ref(false)
const selecting = ref(false)
async function onPresetSelect(id: string) {
  if (!id || id === app.activeHardwarePresetId) return
  selecting.value = true
  app.shellError = ''
  try {
    await app.setActiveHardwarePreset(id)
  } catch (err: any) {
    app.shellError = err.message
  } finally {
    selecting.value = false
  }
}

// Show hardware preset selector ONLY on routes where switching presets actually takes effect.
const presetRoutes = new Set([
  'train', 'preprocess', 'test',
  'moss-train', 'moss-preprocess', 'moss-test', 'moss-i2i',
  'qwen-train', 'qwen-preprocess', 'qwen-test',
])
const showPreset = computed(() => presetRoutes.has(String(route.name || '')))
const presetOptions = computed(() =>
  app.activeLinePresets.map(hp => ({
    value: hp.id,
    label: app.presetLabel(hp),
    description: app.presetDescription(hp),
  })),
)
const isDarkEffective = computed(() => app.theme === 'system' ? prefersDark.value : app.theme === 'dark')
const titleKey = computed(() => String(route.meta.titleKey || 'nav.workbench'))
const currentTitle = computed(() => app.t(titleKey.value))
const compactTitle = computed(() => app.t(titleKey.value.replace(/^title\./, 'nav.'), currentTitle.value))
watchEffect(() => { document.title = currentTitle.value + ' — KoHaKuFurnace' })
</script>

<template>
  <div class="kg-app">
    <WorkbenchNav v-if="!compact" :collapsed="collapsed" @expand="drawer = true" />
    <KgDialog v-if="drawer" :open="drawer" class="wb-nav-drawer" :title="app.t('nav.primary')" @close="drawer = false">
      <WorkbenchNav drawer @navigate="drawer = false" />
    </KgDialog>

    <main class="wb-main-wrap" @keydown="navigateTabs">
      <header class="kg-head wb-topbar" :class="{ 'has-preset': showPreset }">
        <button
          v-if="compact"
          class="kg-btn icon quiet"
          type="button"
          :aria-label="app.t('nav.primary')"
          aria-haspopup="dialog"
          :aria-expanded="drawer"
          @click="drawer = true"
        >
          <i class="kg-i kg-i-menu" />
        </button>
        <h1 :title="currentTitle">{{ compact ? compactTitle : currentTitle }}</h1>
        <LineSwitch class="wb-head-mode-switch" />
        <span
          v-if="app.ready && !app.health.has_torch"
          class="kg-badge amber wb-light-mode"
          :title="app.t('nav.lightHint')"
        >
          {{ app.t('nav.light') }}
        </span>

        <div class="kg-row kg-end wb-tools">
          <div v-if="showPreset" class="kg-row wb-preset">
            <KgSelect
              class="wb-preset-select"
              :model-value="app.activeHardwarePresetId"
              :options="presetOptions"
              :placeholder="app.t('nav.preset')"
              :aria-label="app.t('nav.preset')"
              :disabled="selecting || !presetOptions.length"
              @update:model-value="onPresetSelect"
            />
            <button
              type="button"
              class="kg-btn icon quiet"
              :title="app.t('hw.manage')"
              :aria-label="app.t('hw.manage')"
              :disabled="selecting"
              @click="managing = true"
            >
              <i class="kg-i kg-i-tool-kit" />
            </button>
          </div>
          <span
            v-if="app.primaryGpu?.vram_used_gb != null && app.primaryGpu.vram_total_gb != null"
            class="kg-caption kg-mono wb-head-vram"
          >
            VRAM {{ app.primaryGpu.vram_used_gb }}/{{ app.primaryGpu.vram_total_gb }} GB
          </span>
          <button
            type="button"
            class="kg-btn quiet wb-console-toggle"
            :aria-pressed="app.consoleOpen"
            :aria-label="app.t('nav.console')"
            :title="app.t('nav.console')"
            @click="app.consoleOpen = !app.consoleOpen"
          >
            <i class="kg-i kg-i-terminal" />
            <span class="kg-not-phone">{{ app.t('nav.console') }}</span>
            <span v-if="daemon.activeJob" class="kg-dot busy" />
          </button>
          <select
            class="kg-input kg-not-phone wb-language"
            :value="app.lang"
            :aria-label="app.t('nav.language')"
            @change="onLangChange"
          >
            <option v-for="(name, code) in LANGUAGE_NAMES" :key="code" :value="code">{{ name }}</option>
          </select>
          <button
            type="button"
            class="kg-btn icon quiet flush-end"
            :aria-label="app.t('nav.theme')"
            :title="app.t('nav.theme')"
            @click="app.toggleTheme()"
          >
            <i class="kg-i" :class="isDarkEffective ? 'kg-i-sun' : 'kg-i-moon'" />
          </button>
        </div>
      </header>

      <div v-if="app.shellError" class="wb-shell-error">
        <InlineError :message="app.shellError" dismissible @dismiss="app.shellError = ''" />
      </div>

      <!-- Single scroll workspace + workspace-scoped .kg-window + unified sticky footer slot -->
      <Splitpanes horizontal class="wb-workspace" :class="{ 'console-only': compact && app.consoleOpen }">
        <Pane :size="app.consoleOpen ? 66 : 100" :min-size="30" class="wb-pane-host">
          <div class="wb-scroll-stage">
            <div ref="scroller" class="wb-scroll">
              <RouterView v-slot="{ Component }">
                <KeepAlive v-if="editorStage" :key="editorStage" :max="3">
                  <component :is="Component" :key="route.path" />
                </KeepAlive>
                <component :is="Component" v-else />
              </RouterView>
            </div>
            <ExplainFloat />
          </div>
          <div id="wb-footer-slot" />
        </Pane>
        <Pane v-if="app.consoleOpen" :size="34" :min-size="18">
          <LiveConsoleDock />
        </Pane>
      </Splitpanes>
    </main>

    <nav class="kg-bottom" :aria-label="app.t('nav.mobile')">
      <RouterLink
        v-for="item in mobileNav"
        :key="item.to"
        :to="item.to"
        @click="app.consoleOpen = false"
      >
        <i class="kg-i" :class="item.icon" />
        <span>{{ item.label }}</span>
      </RouterLink>
    </nav>

    <PresetManagerDialog v-if="managing" :open="managing" @close="managing = false" />
    <ConfirmDialog
      :open="!!pendingRouteLeave"
      :title="app.t('guard.unsavedTitle')"
      :cancel-label="app.t('guard.stay')"
      :confirm-label="app.t('guard.discard')"
      destructive
      @cancel="answerRouteLeave(false)"
      @confirm="answerRouteLeave(true)"
    >
      <p class="kg-muted">{{ app.t('guard.unsavedBody') }}</p>
    </ConfirmDialog>
    <ToastHost />
  </div>
</template>

<style scoped>
.wb-shell-error {
  padding: var(--kg-space-2) var(--wb-inset) 0;
}
</style>
