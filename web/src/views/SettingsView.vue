<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api/client'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import InlineError from '@/components/InlineError.vue'
import KgSelect, { type SelectOption } from '@/components/KgSelect.vue'
import PresetManagerDialog from '@/components/PresetManagerDialog.vue'
import { LINE_DEFAULT_MASCOTS, MASCOTS, MASCOT_LIST, PAGE_DEFAULT_MASCOTS, resolveMascotSrc } from '@/constants/mascots'
import { LANGUAGE_NAMES } from '@/i18n/loader'
import { useAppStore, type LangCode, type ModelMode, type ThemeMode } from '@/stores/app'

const app = useAppStore()
const mcp = ref<{ cli: string; json: string } | null>(null)
const copyingReport = ref(false)
const managePresets = ref(false)
const error = ref('')

const languageOptions = computed<SelectOption[]>(() =>
  Object.entries(LANGUAGE_NAMES).map(([value, label]) => ({ value, label })),
)

const linePresetRows = computed(() => ([
  {
    line: 'anima' as ModelMode,
    title: app.t('settings.preset'),
    hint: app.t('settings.presetHint'),
    value: app.hardwarePreset,
    options: app.presetsByLine.anima.map(p => ({
      value: p.id,
      label: app.presetLabel(p),
      description: app.presetDescription(p) || undefined,
    })),
  },
  {
    line: 'moss' as ModelMode,
    title: app.t('moss.settingsPreset'),
    hint: app.t('moss.settingsPresetHint'),
    value: app.mossHardwarePreset,
    options: app.presetsByLine.moss.map(p => ({
      value: p.id,
      label: app.presetLabel(p),
      description: app.presetDescription(p) || undefined,
    })),
  },
  {
    line: 'qwen' as ModelMode,
    title: app.t('qwen.settingsPreset'),
    hint: app.t('qwen.settingsPresetHint'),
    value: app.qwenHardwarePreset,
    options: app.presetsByLine.qwen.map(p => ({
      value: p.id,
      label: app.presetLabel(p),
      description: app.presetDescription(p) || undefined,
    })),
  },
]).filter(row => row.options.length > 0))

const companionLines: { key: ModelMode; label: string }[] = [
  { key: 'anima', label: 'Anima' },
  { key: 'moss', label: 'MOSS-Image' },
  { key: 'qwen', label: 'Qwen-Image-2.1' },
]

const companionPages = computed(() => [
  { key: 'curation', label: app.t('nav.curation') },
  { key: 'preprocess', label: `Anima · ${app.t('nav.preprocess')}` },
  { key: 'train', label: `Anima · ${app.t('nav.config')}` },
  { key: 'test', label: `Anima · ${app.t('nav.mossTest')}` },
  { key: 'easycontrol', label: `Anima · ${app.t('nav.easycontrol')}` },
  { key: 'experimental', label: `Anima · ${app.t('nav.experimental')}` },
  { key: 'merge', label: app.t('nav.merge') },
  { key: 'moss_preprocess', label: `MOSS · ${app.t('nav.preprocess')}` },
  { key: 'moss_train', label: `MOSS · ${app.t('nav.config')}` },
  { key: 'moss_test', label: `MOSS · ${app.t('nav.mossTest')}` },
  { key: 'moss_i2i', label: `MOSS · ${app.t('nav.mossI2i')}` },
  { key: 'qwen_preprocess', label: `Qwen · ${app.t('nav.preprocess')}` },
  { key: 'qwen_train', label: `Qwen · ${app.t('nav.config')}` },
  { key: 'qwen_test', label: `Qwen · ${app.t('nav.mossTest')}` },
  { key: 'queue', label: app.t('nav.queue') },
  { key: 'tensorboard', label: app.t('nav.tensorboard') },
  { key: 'models', label: app.t('nav.models') },
  { key: 'kernels', label: app.t('nav.kernels') },
  { key: 'guidebook', label: app.t('nav.guide') },
  { key: 'settings', label: app.t('nav.settings') },
])

function previewSrc(girlId: string) {
  return resolveMascotSrc(girlId, 'idle')
}

const companionOptions = computed<SelectOption[]>(() => [
  { value: '', label: app.t('common.default') },
  ...MASCOT_LIST.map(g => ({ value: g.id, label: app.t(g.nameKey) })),
])

async function copyText(text: string, label: string) {
  try {
    await navigator.clipboard.writeText(text)
    app.toast(app.t('common.copied', undefined, { item: label }), 'sage')
  } catch {
    app.toast(app.t('common.copyError'), 'amber')
  }
}

async function copyDebugReport() {
  copyingReport.value = true
  error.value = ''
  try {
    const res = await api.get('/api/debug-report')
    await copyText(res.report || '', app.t('settings.report'))
  } catch (err: any) {
    error.value = err.message
  } finally {
    copyingReport.value = false
  }
}

onMounted(async () => {
  try {
    mcp.value = await api.get('/api/mcp')
  } catch {
    // ignore
  }
})
</script>

<template>
  <div class="kg-page narrow wb-settings">
    <InlineError :message="error" dismissible @dismiss="error = ''" />

    <!-- Appearance -->
    <section class="kg-group">
      <header>
        <h2 class="kg-label">{{ app.t('settings.appearance') }}</h2>
      </header>
      <DragonGirlCompanion page-key="settings" :size="88">
        <div class="kg-card flush">
        <div class="kg-set">
          <div class="what">
            <b>{{ app.t('settings.theme') }}</b>
            <span>{{ app.t('settings.colors') }}</span>
          </div>
          <div class="with">
            <div class="kg-seg" role="group" :aria-label="app.t('settings.theme')">
              <button
                v-for="m in (['system', 'dark', 'light'] as ThemeMode[])"
                :key="m"
                type="button"
                :aria-pressed="app.theme === m"
                @click="app.setTheme(m)"
              >
                {{
                  m === 'system'
                    ? app.t('settings.system')
                    : m === 'dark'
                      ? app.t('settings.dark')
                      : app.t('settings.light')
                }}
              </button>
            </div>
          </div>
        </div>

        <div class="kg-set">
          <div class="what">
            <b>{{ app.t('nav.language') }}</b>
            <span>{{ app.t('settings.languageHint') }}</span>
          </div>
          <div class="with">
            <KgSelect
              class="wb-settings-select"
              :model-value="app.lang"
              :options="languageOptions"
              :aria-label="app.t('nav.language')"
              @update:model-value="app.setLanguage($event as LangCode)"
            />
          </div>
        </div>

        <div class="kg-set one">
          <div class="what">
            <b>{{ app.t('settings.companions') }}</b>
            <span>{{ app.t('settings.companionHint') }}</span>
          </div>
          <div class="with">
            <input
              type="checkbox"
              role="switch"
              :aria-label="app.t('settings.companions')"
              :checked="app.mascotsEnabled"
              @change="app.setMascotsEnabled(($event.target as HTMLInputElement).checked)"
            />
          </div>
        </div>
        </div>
      </DragonGirlCompanion>
    </section>

    <!-- 19-Dragon-Girl Companion Studio -->
    <section v-if="app.mascotsEnabled" class="kg-group">
      <header>
        <h2 class="kg-label">{{ app.t('settings.lineCompanions') }}</h2>
        <span class="kg-caption kg-end">{{ MASCOT_LIST.length }}</span>
      </header>
      <div class="kg-card flush">
        <div class="wb-mascot-roster" :aria-label="app.t('settings.companions')">
          <figure v-for="g in MASCOT_LIST" :key="g.id" class="wb-roster-chip" :title="app.t(g.nameKey)">
            <img :src="previewSrc(g.id)" :alt="app.t(g.nameKey)" loading="lazy" decoding="async" />
            <figcaption class="kg-caption kg-clip">{{ app.t(g.nameKey) }}</figcaption>
          </figure>
        </div>

        <div v-for="item in companionLines" :key="item.key" class="kg-set">
          <div class="what">
            <b>{{ item.label }}</b>
            <span>
              {{
                app.t('mascot.default', undefined, {
                  name: app.t(MASCOTS[LINE_DEFAULT_MASCOTS[item.key]].nameKey),
                })
              }}
            </span>
          </div>
          <div class="with">
            <img
              class="wb-companion-mini"
              :src="previewSrc(app.mascotOverrides[`line_${item.key}`] || LINE_DEFAULT_MASCOTS[item.key])"
              alt=""
              decoding="async"
            />
            <KgSelect
              class="wb-settings-select"
              :model-value="app.mascotOverrides[`line_${item.key}`] || ''"
              :options="companionOptions"
              :aria-label="item.label"
              @update:model-value="app.setMascotOverride(`line_${item.key}`, $event)"
            />
          </div>
        </div>

        <details class="kg-fold">
          <summary>{{ app.t('settings.pageCompanions') }} ({{ companionPages.length }})</summary>
          <div class="wb-page-companions">
            <div v-for="pg in companionPages" :key="pg.key" class="kg-set">
              <div class="what">
                <b>{{ pg.label }}</b>
                <span>
                  {{
                    app.t('mascot.default', undefined, {
                      name: app.t(MASCOTS[PAGE_DEFAULT_MASCOTS[pg.key] || 'kohaku'].nameKey),
                    })
                  }}
                </span>
              </div>
              <div class="with">
                <img
                  class="wb-companion-mini"
                  :src="previewSrc(app.mascotOverrides[pg.key] || PAGE_DEFAULT_MASCOTS[pg.key] || 'kohaku')"
                  alt=""
                  decoding="async"
                />
                <KgSelect
                  class="wb-settings-select"
                  :model-value="app.mascotOverrides[pg.key] || ''"
                  :options="companionOptions"
                  :aria-label="pg.label"
                  @update:model-value="app.setMascotOverride(pg.key, $event)"
                />
              </div>
            </div>
          </div>
        </details>
      </div>
    </section>

    <!-- Hardware & Diagnostics -->
    <section class="kg-group">
      <header>
        <h2 class="kg-label">{{ app.t('settings.hardware') }}</h2>
        <button type="button" class="kg-btn quiet small kg-end" @click="managePresets = true">
          <i class="kg-i kg-i-tool-kit" />{{ app.t('settings.managePresets') }}
        </button>
      </header>
      <div class="kg-card flush">
        <div v-for="row in linePresetRows" :key="row.line" class="kg-set">
          <div class="what">
            <b>{{ row.title }}</b>
            <span>{{ row.hint }}</span>
          </div>
          <div class="with">
            <KgSelect
              class="wb-settings-select"
              :model-value="row.value"
              :options="row.options"
              :aria-label="row.title"
              @update:model-value="app.selectPreset(row.line, $event)"
            />
          </div>
        </div>

        <div class="kg-set one">
          <div class="what">
            <b>{{ app.t('settings.debug') }}</b>
            <span>{{ app.t('settings.debugHint') }}</span>
          </div>
          <div class="with">
            <input
              type="checkbox"
              role="switch"
              :aria-label="app.t('settings.debug')"
              :checked="app.debugMode"
              @change="app.setDebugMode(($event.target as HTMLInputElement).checked)"
            />
          </div>
        </div>

        <div class="kg-set">
          <div class="what">
            <b>{{ app.t('settings.report') }}</b>
            <span>{{ app.t('settings.reportHint') }}</span>
          </div>
          <div class="with">
            <button type="button" class="kg-btn" :aria-busy="copyingReport" @click="copyDebugReport">
              <i class="kg-i kg-i-copy" />
              {{ app.t('settings.copy') }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- MCP Server Registration (direct .kg-pre blocks, no nested card frame) -->
    <section v-if="mcp" class="kg-group wb-mcp">
      <header>
        <h2 class="kg-label">{{ app.t('settings.mcp') }}</h2>
      </header>
      <div class="kg-stack">
        <div class="kg-pre">
          <header>
            <span>Claude Code CLI</span>
            <button type="button" class="kg-btn icon quiet small kg-end" :aria-label="`${app.t('guide.copy')} CLI`" @click="copyText(mcp.cli, app.t('common.cli'))">
              <i class="kg-i kg-i-copy" />
            </button>
          </header>
          <pre>{{ mcp.cli }}</pre>
        </div>

        <div class="kg-pre">
          <header>
            <span>mcpServers JSON</span>
            <button type="button" class="kg-btn icon quiet small kg-end" :aria-label="`${app.t('guide.copy')} JSON`" @click="copyText(mcp.json, 'MCP JSON')">
              <i class="kg-i kg-i-copy" />
            </button>
          </header>
          <pre>{{ mcp.json }}</pre>
        </div>
      </div>
    </section>

    <!-- About & Third-Party Attribution (satisfies KohakuTerrarium License v1.0 Section 6) -->
    <section class="kg-group">
      <header>
        <h2 class="kg-label">{{ app.t('settings.about') }}</h2>
      </header>
      <div class="kg-card flush">
        <div class="kg-set">
          <div class="what">
            <b>{{ app.t('settings.kohakuUiTitle') }}</b>
            <span>{{ app.t('settings.kohakuUiDesc') }}</span>
          </div>
          <div class="with">
            <a
              class="kg-btn quiet"
              href="https://github.com/Kohaku-Lab/KohakuTerrarium"
              target="_blank"
              rel="noopener noreferrer"
            >
              <i class="kg-i kg-i-launch" />
              {{ app.t('settings.viewLicenseLink') }}
            </a>
          </div>
        </div>

        <div class="kg-set">
          <div class="what">
            <b>{{ app.t('settings.upstreamTitle') }}</b>
            <span>{{ app.t('settings.upstreamDesc') }}</span>
          </div>
          <div class="with">
            <a
              class="kg-btn quiet"
              href="https://github.com/sorryhyun/anima_lora"
              target="_blank"
              rel="noopener noreferrer"
            >
              <i class="kg-i kg-i-launch" />
              {{ app.t('settings.viewLicenseLink') }}
            </a>
          </div>
        </div>
      </div>
    </section>

    <PresetManagerDialog v-if="managePresets" :open="managePresets" @close="managePresets = false" />
  </div>
</template>

<style scoped>
.wb-settings .kg-set { gap: var(--kg-space-2); }
.wb-settings .what { overflow-wrap: anywhere; }
.wb-settings-select { width: 14rem; }
.wb-companion-mini {
  width: 34px;
  height: 34px;
  object-fit: contain;
  flex: none;
}
.wb-mascot-roster {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(4.75rem, 1fr));
  gap: var(--kg-space-2);
  padding: var(--kg-space-3) var(--kg-space-4);
  border-bottom: 1px solid var(--kg-line);
}
.wb-roster-chip {
  display: grid;
  justify-items: center;
  gap: 2px;
  margin: 0;
  padding: var(--kg-space-2) var(--kg-space-1);
  border-radius: var(--kg-radius-control);
  background: var(--kg-canvas);
  border: 1px solid var(--kg-line);
}
.wb-roster-chip img {
  width: 44px;
  height: 44px;
  object-fit: contain;
}
.wb-page-companions {
  margin: 0 -16px -16px;
}
.wb-mcp pre { max-width: 100%; white-space: pre-wrap; overflow-wrap: anywhere; }
@media (max-width: 767px) {
  .wb-settings-select { width: 100%; }
}
</style>
