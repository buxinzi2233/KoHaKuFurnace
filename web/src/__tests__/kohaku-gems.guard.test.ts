import MossTrainView from '@/views/MossTrainView.vue'
import MossPreprocessView from '@/views/MossPreprocessView.vue'
import QwenPreprocessView from '@/views/QwenPreprocessView.vue'
import PreprocessView from '@/views/PreprocessView.vue'
import MossTestView from '@/views/MossTestView.vue'
import WorkbenchShell from '@/layouts/WorkbenchShell.vue'
import { router as workbenchRouter } from '@/router'
import MossI2IView from '@/views/MossI2IView.vue'
import ExperimentalView from '@/views/ExperimentalView.vue'
import EasyControlView from '@/views/EasyControlView.vue'
import TrainConfigView from '@/views/TrainConfigView.vue'
import QueueView from '@/views/QueueView.vue'
import QueuePipelineDialog from '@/components/QueuePipelineDialog.vue'
import { mossGroups, stages } from '@/utils/mossGroups'
import { createMemoryHistory, createRouter } from 'vue-router'
import GuidebookView from '@/views/GuidebookView.vue'
import GuideDiagram from '@/components/GuideDiagram.vue'
import { parseGuide } from '@/utils/guidebook'
import ExplainFloat from '@/components/ExplainFloat.vue'
import TelemetryPanel from '@/components/TelemetryPanel.vue'
import PresetManagerDialog from '@/components/PresetManagerDialog.vue'
import LiveConsoleDock from '@/components/LiveConsoleDock.vue'
import ModelsView from '@/views/ModelsView.vue'
import { describe, expect, it, beforeEach, afterEach, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import { LINE_DEFAULT_MASCOTS, MASCOTS, MASCOT_LIST, PAGE_DEFAULT_MASCOTS } from '@/constants/mascots'
import FormActions from '@/components/FormActions.vue'
import { defineComponent, ref } from 'vue'
import DynamicField from '@/components/DynamicField.vue'
import SamplePromptsEditor from '@/components/SamplePromptsEditor.vue'
import MetricsChart from '@/components/MetricsChart.vue'
import KgDialog from '@/components/KgDialog.vue'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import { WEB_I18N } from '@/i18n'
import { modelMeta } from '@/i18n/modelMeta'
import { sanitizeHtml } from '@/utils/sanitizeHtml'
import { api } from '@/api/client'

const SRC_ROOT = resolve(__dirname, '..')

function walkFiles(dir: string, exts: string[]): string[] {
  const out: string[] = []
  for (const name of readdirSync(dir)) {
    const full = join(dir, name)
    const st = statSync(full)
    if (st.isDirectory()) {
      if (name === '__tests__') continue
      out.push(...walkFiles(full, exts))
    } else if (exts.some((e) => name.endsWith(e))) {
      out.push(full)
    }
  }
  return out
}

describe('Kohaku Gems Design System Guard', () => {
  it('keeps dataset curation native', () => {
    expect(readFileSync(join(SRC_ROOT, 'views/CurationView.vue'), 'utf8')).not.toMatch(/<iframe\b/i)
  })

  it('keeps language branches, static open dialogs and Element Plus out of source', () => {
    for (const file of walkFiles(SRC_ROOT, ['.vue', '.ts', '.css'])) {
      const source = readFileSync(file, 'utf8')
      expect(source, file).not.toMatch(/app\.lang\s*===\s*['"]en['"]/)
      expect(source, file).not.toMatch(/<dialog\b[^>]*\sopen(?=[\s=>])/i)
      expect(source, file).not.toMatch(/['"]element-plus(?:\/|['"])/)
    }
  })

  it('has matching, nonempty translations and parameters in all four locales', () => {
    const params = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort()
    for (const code of ['cn', 'en', 'ja', 'ko'] as const) {
      const entries = WEB_I18N[code]
      expect(Object.keys(entries).sort()).toEqual(Object.keys(WEB_I18N.en).sort())
      for (const [key, value] of Object.entries(entries)) {
        expect(value.trim(), key).toBeTruthy()
        expect(params(value), key).toEqual(params(WEB_I18N.en[key]))
      }
    }
  })

  it('localizes all 41 full_catalog assets and keeps English free of CJK text', () => {
    const ids = `
      anima_dit anima_te anima_vae anima_dit_int8 anima_pixel_head anima_pixel_head_base_v2
      anima_pixel_head_sharp anima_pixel_head_rgba anima_pixel_head_x2 anima_vae_sorry pe_core vocab_pack
      moss_base_root moss_base_transformer moss_base_text_encoder moss_base_vae
      moss_base_tokenizer moss_base_scheduler moss_dit_int8 moss_te_int8 moss_te_fp8 moss_sft_root
      moss_sft_transformer tagger tagger_backbone sam3 pe_spatial soft_prompt danbooru_tags
      danbooru_tags_en ocr_reader_18_v1_3 ocr_reader_18_v1_2 ocr_reader_18_v1_1 ocr_reader_18_v1
      ocr_reader_18_v1_preview vl16_base ocr_reader ocr_reader_v8_preview ocr_reader_v7
      ocr_reader_v6 animetext_det
    `.trim().split(/\s+/).sort()
    expect(ids).toHaveLength(41)
    for (const lang of ['cn', 'en', 'ja', 'ko'] as const) {
      const assets = modelMeta[lang]
      expect(Object.keys(assets).sort()).toEqual(ids)
      expect(Object.values(assets).every(a => a.title.trim() && a.usedBy.trim() && a.notes.trim())).toBe(true)
      for (const id of ids) expect(assets[id].title, id).toBe(modelMeta.en[id].title)
      expect(assets.sam3.gatedNote.trim()).toBeTruthy()
    }
    expect(JSON.stringify([WEB_I18N.en, modelMeta.en])).not.toMatch(
      /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}\u3000-\u303F\uFF00-\uFFEF]/u,
    )
  })

  it('keeps guide markup and removes executable content', () => {
    const clean = sanitizeHtml('<h3>Guide</h3><p><code>lr</code></p><script>alert(1)</script>' +
      '<img onerror="bad()"><a href="javascript:bad()">bad</a><a href="java&#x09;script:bad()">bad</a>' +
      '<a href="https://example.org" target="_blank">docs</a>')
    expect(clean).not.toMatch(/script|onerror|bad\(\)/i)
    expect(clean).toContain('<h3>Guide</h3><p><code>lr</code></p>')
    expect(clean).toContain('<a href="https://example.org" target="_blank" rel="noopener noreferrer">docs</a>')
  })

  it('opens on mount and requests dismissal on cancel, backdrop or close button', async () => {
    setActivePinia(createPinia())
    const dialog = mount(KgDialog, { props: { open: true, title: 'Test' } })
    expect(dialog.element.hasAttribute('open')).toBe(true)
    await dialog.get('.in').trigger('click')
    expect(dialog.emitted('close')).toBeUndefined()
    await dialog.trigger('cancel')
    await dialog.trigger('click')
    await dialog.get('button').trigger('click')
    expect(dialog.emitted('close')).toHaveLength(3)
    await dialog.setProps({ open: false })
    expect(dialog.element.hasAttribute('open')).toBe(false)
  })

  it('ships official --kg-* warm-stone surfaces and all 7 semantic gems in kohaku-gems.css', () => {
    const css = readFileSync(join(SRC_ROOT, 'styles/kohaku-gems.css'), 'utf-8')
    for (const stone of [
      '--kg-rail',
      '--kg-strip',
      '--kg-chrome',
      '--kg-canvas',
      '--kg-panel',
      '--kg-card',
      '--kg-float',
      '--kg-field',
      '--kg-code',
    ]) {
      expect(css).toContain(stone)
    }
    for (const gem of [
      'iolite',
      'aquamarine',
      'amber',
      'coral',
      'sapphire',
      'taaffeite',
      'sage',
    ]) {
      expect(css).toContain(`--kg-ink-${gem}`)
      expect(css).toContain(`--kg-mark-${gem}`)
      expect(css).toContain(`--kg-wash-${gem}`)
    }
  })

  it('forbids default Tailwind neutral grays (gray/slate/zinc/neutral) across authored views and components', () => {
    const files = walkFiles(SRC_ROOT, ['.vue', '.ts', '.css']).filter(
      (f) => !f.endsWith('kohaku-gems.css'),
    )
    const banned = /\b(?:bg|text|border)-(?:gray|slate|zinc|neutral)-\d{2,3}\b/
    for (const f of files) {
      const text = readFileSync(f, 'utf-8')
      expect(text, `Found banned neutral gray utility in ${f}`).not.toMatch(banned)
    }
  })

  it('forbids clickable pill badges (<button ... kg-badge) per Kohaku-Gems.html', () => {
    const files = walkFiles(SRC_ROOT, ['.vue'])
    const clickableBadge = /<button\b[^>]*\bkg-badge\b/
    for (const f of files) {
      const text = readFileSync(f, 'utf-8')
      expect(text, `Found clickable .kg-badge button in ${f}`).not.toMatch(clickableBadge)
    }
  })

  it('preserves official Kohaku Gems CSS primitives and forbids legacy anti-patterns', () => {
    const wbCss = readFileSync(join(SRC_ROOT, 'styles/workbench.css'), 'utf-8')
    expect(wbCss).not.toMatch(/\.kg-tab::(?:before|after)/)
    expect(wbCss).not.toMatch(/\.kg-input:focus\b/)
    expect(wbCss).not.toMatch(/\.wb-action-sheet\b/)

    for (const f of walkFiles(SRC_ROOT, ['.vue', '.ts'])) {
      const text = readFileSync(f, 'utf-8')
      expect(text, `Coral toast forbidden (use InlineError) in ${f}`).not.toMatch(/app\.toast\([^)]*['"]coral['"]/)
      expect(text, `Legacy UnoCSS i-carbon-* forbidden in ${f}`).not.toMatch(/\bi-carbon-[\w-]+/)
      expect(text, `Legacy .wb-action-sheet forbidden in ${f}`).not.toMatch(/\bwb-action-sheet\b/)
      if (f.endsWith('.vue')) {
        // No interactive <button> nested inside <summary>
        for (const match of text.matchAll(/<summary\b[^>]*>([\s\S]*?)<\/summary>/gi)) {
          expect(match[1], `Interactive button inside <summary> in ${f}`).not.toMatch(/<button\b/i)
        }
        // Only PathInput.vue and BrowseButton.vue may reference <BrowseButton
        if (!f.endsWith('PathInput.vue') && !f.endsWith('BrowseButton.vue')) {
          expect(text, `Use PathInput instead of bare BrowseButton in ${f}`).not.toMatch(/<BrowseButton\b/)
        }
      }
    }
  })
})

describe('Domain controls', () => {
  beforeEach(() => { setActivePinia(createPinia()) })

  it('pairs a clean translated label with exactly one monospace config key', async () => {
    useAppStore().lang = 'ja'
    const field = mount(DynamicField, { props: { fieldKey: 'learning_rate', modelValue: 0.001 } })
    expect(field.findAll('.name > span, .name > code.wb-field-key').map(el => el.text()))
      .toEqual([WEB_I18N.ja['field.learning_rate'], 'learning_rate'])
    for (const label of ['Rate (learning_rate):', 'Rate\uFF08learning_rate\uFF09\uFF1A', 'Rate:']) {
      await field.setProps({ label })
      expect(field.get('.name > span').text()).toBe('Rate')
    }
    await field.setProps({ fieldKey: 'alpha', label: 'alpha' })
    expect(field.get('.name > span').text()).toBe(WEB_I18N.ja['field.alpha'])
  })

  it('keeps Danbooru commas inside a single sample prompt', async () => {
    const editor = mount(SamplePromptsEditor, { props: { modelValue: ['', 'second'] } })
    const prompt = '1girl, blue eyes, long hair --w 1024'
    await editor.get('textarea').setValue(prompt)
    expect(editor.emitted('update:modelValue')).toEqual([[[prompt, 'second']]])
  })

  it('draws finite loss and learning rate paths, including a flat series', () => {
    const chart = mount(MetricsChart, { props: { points: [
      { step: 1, loss: 0.9, lr: 1e-5 }, { step: 2, loss: 0.4, lr: 1e-5 },
    ] } })
    for (const selector of ['.t1', '.t2']) {
      const d = chart.get('svg ' + selector + ' path.line').attributes('d')
      expect(d).toMatch(/^M[\d.]+ [\d.]+ L[\d.]+ [\d.]+$/)
    }
  })
})

describe('DragonGirlCompanion (.kg-leans > .kg-girl)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('assigns distinct line defaults and ships every pose and live sprite sheet', () => {
    const lineDefaults = Object.values(LINE_DEFAULT_MASCOTS)
    expect(lineDefaults).toHaveLength(3)
    expect(new Set(lineDefaults).size).toBe(3)
    const defaults = Object.values(PAGE_DEFAULT_MASCOTS)
    expect(defaults.length).toBeGreaterThanOrEqual(18)
    expect(PAGE_DEFAULT_MASCOTS).toMatchObject({
      moss_train: 'moss-agate', moss_preprocess: 'jade', moss_test: 'rubellite', moss_i2i: 'shell',
      qwen_train: 'sapphire', qwen_preprocess: 'onyx',
    })
    expect(new Set([...lineDefaults, ...defaults]).size).toBe(19)
    for (const id of [...lineDefaults, ...defaults]) expect(MASCOTS[id]?.id).toBe(id)

    const root = join(SRC_ROOT, '../public/mascots')
    const loops = JSON.parse(readFileSync(join(root, 'loops.json'), 'utf8'))
    expect(MASCOT_LIST).toHaveLength(19)
    for (const { id, poses, nameKey } of MASCOT_LIST) {
      expect(WEB_I18N.en[nameKey], nameKey).toBeTruthy()
      for (const pose of new Set(Object.values(poses))) {
        expect(statSync(join(root, id, pose + '.webp')).isFile()).toBe(true)
      }
      for (const mood of ['empty', 'idle', 'running', 'queued'] as const) {
        const pose = poses[mood]
        expect(loops[id]?.[pose]?.ms.length, id + '/' + pose).toBeGreaterThan(1)
        expect(statSync(join(root, id, pose + '.sheet.webp')).isFile()).toBe(true)
      }
    }
  })

  it('clamps mascot width to >= 64px and reacts to daemon mood', async () => {
    const app = useAppStore()
    const daemon = useDaemonStore()
    app.mascotsEnabled = true

    const wrapper = mount(DragonGirlCompanion, {
      props: { pageKey: 'train', size: 32 },
      slots: { default: '<div class="kg-card">Content</div>' },
    })

    const img = wrapper.find('img.kg-girl')
    expect(img.exists()).toBe(true)
    expect(img.attributes('style')).toContain('--size: 64px')
    expect(img.attributes('src')).toBe('/mascots/iolite/work.webp')

    daemon.jobs = [{ id: 'j1', label: 'lora', state: 'running' }]
    daemon.activeJobId = 'j1'
    await wrapper.vm.$nextTick()
    expect(wrapper.find('img.kg-girl').attributes('src')).toBe('/mascots/iolite/busy.webp')
  })

  it('animates an empty queue on the frame deadline and stops on a static pose', async () => {
    useAppStore().mascotsEnabled = true
    vi.useFakeTimers()
    vi.stubGlobal('matchMedia', () => ({ matches: false }))
    vi.stubGlobal('Image', class { decode() { return Promise.resolve() } })
    vi.stubGlobal('fetch', async () => ({ ok: true, json: () => ({
      iolite: { work: { columns: 2, width: 1, height: 1, ms: [130, 90] } },
    }) }))
    const wrapper = mount(DragonGirlCompanion, { props: { pageKey: 'train', mood: 'empty' } })
    try {
      await flushPromises()
      const sprite = wrapper.get('.wb-girl-sprite').element as HTMLElement
      await vi.advanceTimersByTimeAsync(129)
      expect(sprite.style.backgroundPosition).toBe('0% 0%')
      await vi.advanceTimersByTimeAsync(1)
      expect(sprite.style.backgroundPosition).toBe('100% 0%')
      await wrapper.setProps({ mood: 'done' })
      expect(vi.getTimerCount()).toBe(0)
    } finally {
      wrapper.unmount()
      vi.useRealTimers()
      vi.unstubAllGlobals()
    }
  })

  it('hides dragon girl cleanly when mascotsEnabled is false', () => {
    const app = useAppStore()
    app.mascotsEnabled = false
    const wrapper = mount(DragonGirlCompanion, {
      props: { pageKey: 'home' },
      slots: { default: '<div class="kg-card">Content</div>' },
    })
    expect(wrapper.find('img.kg-girl').exists()).toBe(false)
  })
})

describe('App Store theme and language DOM sync', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('updates data-theme attribute cleanly between dark and light', async () => {
    const patch = vi.spyOn(api, 'patch').mockResolvedValue({})
    const app = useAppStore()
    await app.setTheme('light')
    expect(document.documentElement.dataset.theme).toBe('light')
    await app.setTheme('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
    patch.mockRestore()
  })
})

describe('Illustrated web guidebook', () => {
  const dir = resolve(SRC_ROOT, '../../docs/web-guide')
  const languages = ['cn', 'en', 'ja', 'ko'] as const
  const editions = {
    quickstart: { chapters: 5, bytes: 6500, diagrams: [] },
    anima: { chapters: 9, bytes: 18000, diagrams: ['anima-pipeline', 'queue-pipeline'] },
    moss: { chapters: 6, bytes: 12500, diagrams: ['moss-vs-anima'] },
    qwen: { chapters: 5, bytes: 7000, diagrams: ['moss-vs-anima'] },
    architecture: { chapters: 6, bytes: 9000, diagrams: ['web-arch', 'queue-pipeline'] },
  }

  it.each(languages)('ships five illustrated %s editions covering every staged screenshot', lang => {
    const used = new Set<string>()
    const staged = readdirSync(join(SRC_ROOT, '../public/guide'))
      .filter(file => file.endsWith('.png')).map(file => '/guide/' + file)
    expect(staged).toHaveLength(20)
    for (const [book, spec] of Object.entries(editions)) {
      const path = join(dir, lang, book + '.md')
      const source = readFileSync(path, 'utf8')
      expect(Buffer.byteLength(source), path).toBeGreaterThanOrEqual(spec.bytes)
      expect(source, path).not.toMatch(/pyside|pyqt|\bqt(?:\d|\b)|qmainwindow|qwidget|iframe/i)
      if (lang === 'en') {
        expect(source, path).not.toMatch(
          /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}\u3000-\u303F\uFF00-\uFFEF]/u,
        )
      }
      const { blocks, toc } = parseGuide(source)
      expect(toc.filter(item => !item.sub), path).toHaveLength(spec.chapters)
      expect(blocks.filter(b => b.kind === 'diagram').map(b => b.id), path).toEqual(spec.diagrams)
      expect(blocks.some(b => b.kind === 'code'), path).toBe(true)
      expect(blocks.some(b => b.kind === 'prose' && b.html.includes('kg-table-wrap')), path).toBe(true)
      expect(blocks.filter(b => b.kind === 'callout').length, path).toBeGreaterThanOrEqual(2)
      const images = blocks.filter(b => b.kind === 'image')
      expect(images.length, path).toBeGreaterThan(0)
      expect(images.length, path).toBe(source.match(/!\[/g)?.length)
      for (const image of images) {
        expect(image.alt.trim(), path).toBeTruthy()
        expect(image.src).toMatch(/^\/guide\/[\w-]+\.png$/)
        const png = readFileSync(join(SRC_ROOT, '../public', image.src))
        expect(png.toString('ascii', 1, 4)).toBe('PNG')
        expect(png.readUInt32BE(16) / png.readUInt32BE(20)).toBe(16 / 10)
        used.add(image.src)
      }
    }
    expect(used).toEqual(new Set(staged))
  })

  it.each(languages)('renders accessible, localized Vue diagrams in %s', lang => {
    for (const id of ['anima-pipeline', 'moss-vs-anima', 'web-arch', 'queue-pipeline'] as const) {
      const wrapper = mount(GuideDiagram, { props: { id, lang } })
      const svg = wrapper.get('svg[role="img"]')
      expect(svg.attributes('aria-labelledby')).toBe(svg.get('title').attributes('id'))
      expect(svg.get('title').text()).toBe(wrapper.get('figcaption').text())
      expect(svg.get('title').text().length).toBeGreaterThan(8)
      expect(svg.attributes('viewBox')).toMatch(/^0 0 820 \d+$/)
      expect(svg.text()).not.toMatch(/undefined|NaN/)
      expect(svg.findAll('rect.panel').length).toBeGreaterThanOrEqual(2)
      if (id === 'queue-pipeline') {
        expect(svg.text()).toContain('anima_daemon (FIFO)')
        expect(svg.attributes('aria-describedby')).toBe(svg.get('desc').attributes('id'))
        expect(svg.get('desc').text()).toContain('23:30')
        expect(svg.text()).toContain({ cn: '配置快照', en: 'Frozen snapshot', ja: '設定を保存', ko: '스냅샷' }[lang])
      }
      wrapper.unmount()
    }
  })

  it('keeps untrusted markup out of the interactive renderer', () => {
    const raw = '<svg onload="bad()"><script>bad()</script></svg><style>body{}</style>' +
      '<button onclick="bad()">go</button><img src="/guide/demo.png" onerror="bad()">'
    expect(sanitizeHtml(raw)).toBe('<img src="/guide/demo.png">')
    const { blocks } = parseGuide(['~~~diagram', 'unknown', '~~~', '', raw].join('\n'))
    expect(blocks[0]).toMatchObject({ kind: 'code', text: 'unknown\n' })
    expect(blocks[1]).toMatchObject({ kind: 'prose', html: expect.stringContaining('&lt;svg') })
  })

  it('renders real chapters, tracks the scroller and handles copy, zoom and in-app navigation', async () => {
    const pinia = createPinia()
    const app = useAppStore(pinia)
    app.lang = 'en'
    app.modelMode = 'moss'
    const router = createRouter({
      history: createMemoryHistory(),
      routes: workbenchRouter.options.routes.map(route => route.redirect
        ? route
        : { path: route.path, component: { template: '<div />' } }),
    })
    await router.push('/guidebook')
    const get = vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
      const query = new URL(url, 'https://localhost').searchParams
      const path = join(dir, query.get('lang')!, query.get('mode')! + '.md')
      return { markdown: readFileSync(path, 'utf8'), path }
    })
    const patch = vi.spyOn(api, 'patch').mockResolvedValue({})
    const writeText = vi.fn().mockResolvedValue(undefined)
    const clipboard = Object.getOwnPropertyDescriptor(navigator, 'clipboard')
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
    const wrapper = mount({ components: { GuidebookView }, template: '<div class="wb-scroll"><GuidebookView /></div>' }, {
      global: { plugins: [pinia, router], stubs: { DragonGirlCompanion: { template: '<div><slot /></div>' } } },
    })
    try {
      await flushPromises()
      expect(get).toHaveBeenCalledWith('/api/guidebook?mode=quickstart&lang=en')
      expect(wrapper.findAll('nav .kg-seg button')).toHaveLength(5)
      expect(wrapper.get('nav .kg-seg button:first-child').attributes('aria-pressed')).toBe('true')
      expect(wrapper.get('.wb-guide-footer button').text()).toContain('Next')
      await wrapper.get('a[href="/guidebook?book=moss"]').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.query.book).toBe('moss')
      expect(get).toHaveBeenCalledWith('/api/guidebook?mode=moss&lang=en')
      expect(wrapper.getComponent(GuideDiagram).props('id')).toBe('moss-vs-anima')
      expect(wrapper.get('svg[role="img"] title').text()).toContain('caches')
      await wrapper.get('.wb-guide-mobile').trigger('click')
      expect(wrapper.get('.wb-guide-mobile').attributes('aria-expanded')).toBe('true')
      const search = wrapper.get('input[type="search"]')
      await search.setValue('  loKr ')
      expect(wrapper.findAll('.kg-toc').every(a => a.text().includes('LoKr'))).toBe(true)
      expect(wrapper.get('.kg-toc').text()).toContain('LoKr')
      const pane = wrapper.element as HTMLElement
      pane.scrollTo = vi.fn()
      await search.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      expect(pane.scrollTo).toHaveBeenCalledOnce()
      expect(wrapper.get('.wb-guide-mobile').attributes('aria-expanded')).toBe('false')
      await wrapper.get('.wb-guide-mobile').trigger('click')
      await search.setValue('unknown heading')
      expect(wrapper.findAll('.kg-toc')).toHaveLength(0)
      expect(wrapper.get('nav [role="status"]').text()).toContain('No matching')
      await wrapper.get('.wb-guide-footer button').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.query.book).toBe('anima')
      expect(wrapper.get('.wb-guide-mobile').attributes('aria-expanded')).toBe('false')
      expect((search.element as HTMLInputElement).value).toBe('')
      for (const word of ['EasyControl', 'Soup', 'OOM', 'ComfyUI']) {
        await search.setValue(word.toLowerCase())
        expect(wrapper.get('.kg-toc').text()).toContain(word)
        expect(wrapper.findAll('article h2')).toHaveLength(9)
      }
      await search.trigger('keydown', { key: 'Escape' })
      expect(wrapper.findAll('.kg-toc')).toHaveLength(wrapper.findAll('article h2, article h3').length)
      expect(wrapper.findAll('.kg-note.waits').some(n => n.text().includes('Black samples'))).toBe(true)
      expect(wrapper.get('.kg-note.done').text()).toContain('Lite Web Mode')
      expect(wrapper.findAll('.kg-table-wrap table').some(t => t.text().includes('Stages'))).toBe(true)
      expect(wrapper.get('.kg-pre header').text()).toContain('json')
      await wrapper.get('.kg-pre button').trigger('click')
      await flushPromises()
      expect(writeText).toHaveBeenCalledWith(wrapper.get('.kg-pre code').element.textContent)
      expect(wrapper.get('.kg-pre button').text()).toBe('Copied')
      await wrapper.get('.wb-guide-fig button').trigger('click')
      expect(wrapper.get('.wb-guide-lightbox[open] img').attributes('src')).toBe('/guide/01-workbench.png')
      const zoom = wrapper.get('.wb-guide-lightbox .in button')
      await zoom.trigger('click')
      expect(zoom.attributes('aria-pressed')).toBe('true')
      await wrapper.get('.wb-guide-lightbox').trigger('cancel')
      expect(wrapper.find('.wb-guide-lightbox[open]').exists()).toBe(false)

      wrapper.findAll('article h2, article h3').forEach((heading, i) => {
        heading.element.getBoundingClientRect = () => new DOMRect(0, i * 100 - 100, 100, 30)
      })
      await wrapper.trigger('scroll')
      expect(wrapper.get('.kg-toc.is-active[aria-current="location"]').attributes('href')).toBe('#sec-2')
      await wrapper.get('a[href="#sec-3"]').trigger('click')
      expect(pane.scrollTo).toHaveBeenCalledWith({ top: 80, behavior: 'smooth' })

      for (const [path, mode] of [
        ['/train', 'anima'], ['/moss/train', 'moss'], ['/tensorboard', 'moss'],
        ['/experimental', 'anima'], ['/easycontrol', 'anima'],
      ]) {
        await router.push('/guidebook?book=anima')
        await flushPromises()
        const link = path === '/moss/train'
          ? 'a.wb-guide-jump[href="/moss/train"], a.wb-guide-jump[href="/moss/t2i"]'
          : 'a.wb-guide-jump[href="' + path + '"]'
        await wrapper.get(link).trigger('click')
        await flushPromises()
        expect(router.currentRoute.value.path).toBe(path)
        expect(app.modelMode).toBe(mode)
      }
      await wrapper.get('nav .kg-seg button:last-child').trigger('click')
      await flushPromises()
      app.lang = 'ko'
      await flushPromises()
      expect(wrapper.getComponent(GuideDiagram).props()).toMatchObject({ lang: 'ko', id: 'web-arch' })
      expect(wrapper.get('article h1').text()).toContain('데몬')
      await wrapper.get('nav .kg-seg button:first-child').trigger('click')
      await flushPromises()
      expect(get).toHaveBeenCalledWith('/api/guidebook?mode=quickstart&lang=ko')
      for (const book of ['anima', 'moss', 'qwen', 'architecture']) {
        await wrapper.get('.wb-guide-footer button:last-child').trigger('click')
        await flushPromises()
        expect(router.currentRoute.value.query.book).toBe(book)
      }
      expect(wrapper.findAll('.wb-guide-footer button')).toHaveLength(1)
      get.mockResolvedValueOnce({
        path: 'untrusted.md',
        markdown: '## Safe\n\n<svg onload="bad()"></svg><script>bad()</script><button>click</button>\n\n' +
          '> [!TIP]\n> <img src="/guide/demo.png" onerror="bad()">\n\n[unsafe](javascript:bad())',
      })
      await wrapper.findAll('nav .kg-seg button')[1].trigger('click')
      await flushPromises()
      expect(wrapper.get('article h2').text()).toBe('Safe')
      expect(wrapper.find('article .kg-prose :is(svg,script,button,[onerror],[onload],a[href^="javascript:"])').exists()).toBe(false)
      expect(wrapper.find('article .kg-note img').exists()).toBe(false)
    } finally {
      wrapper.unmount()
      get.mockRestore()
      patch.mockRestore()
      if (clipboard) Object.defineProperty(navigator, 'clipboard', clipboard)
      else Reflect.deleteProperty(navigator, 'clipboard')
    }
  })
})

describe('V3-B workbench interactions', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    useAppStore().lang = 'en'
  })
  afterEach(() => { vi.restoreAllMocks() })

  it('keeps hardware controls localized and preserves catalog names in all four locales', () => {
    for (const code of ['cn', 'en', 'ja', 'ko'] as const) {
      expect(modelMeta[code].moss_base_root.title).toBe('MOSS-Image Base · Pipeline & Index')
      expect(modelMeta[code].anima_pixel_head_x2.title).toContain('Pixel Head (×2)')
      expect(modelMeta[code].soft_prompt.title).toBe('SAM3 · Soft Prompt Embed')
      expect(modelMeta[code].anima_pixel_head.usedBy).toContain('VAE')
      for (const key of ['hw.manage', 'telemetry.host', 'models.linkHelp', 'console.noJobSamples']) {
        expect(WEB_I18N[code][key]).toBeTruthy()
      }
    }
    expect(readFileSync(join(SRC_ROOT, 'i18n/en.ts'), 'utf8')).not.toMatch(
      /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}]/u,
    )
  })

  it('clamps dragging to every edge, resets, and dismisses help on navigation or unblocked Escape', async () => {
    const app = useAppStore()
    const router = createRouter({
      history: createMemoryHistory(),
      routes: ['/', '/train'].map(path => ({ path, component: { template: '<div />' } })),
    })
    await router.push('/')
    const wrapper = mount(ExplainFloat, { global: { plugins: [router] } })
    const modal = document.createElement('dialog')
    const pointer = (type: string, pos: number) =>
      new MouseEvent(type, { bubbles: true, clientX: pos, clientY: pos })
    const escape = () => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    try {
      app.showExplain('Test', '<b>Body</b>')
      await flushPromises()
      const panel = wrapper.get('aside').element as HTMLElement
      vi.spyOn(panel, 'getBoundingClientRect').mockReturnValue(new DOMRect(100, 100, 300, 200))
      const header = wrapper.get('header')
      wrapper.get('button').element.dispatchEvent(pointer('pointerdown', 100))
      window.dispatchEvent(pointer('pointermove', 500))
      await flushPromises()
      expect(panel.style.left).toBe('')
      header.element.dispatchEvent(pointer('pointerdown', 105))
      window.dispatchEvent(pointer('pointermove', -100))
      await flushPromises()
      expect([panel.style.left, panel.style.top]).toEqual(['8px', '8px'])
      window.dispatchEvent(pointer('pointermove', 5000))
      window.dispatchEvent(pointer('pointerup', 5000))
      window.dispatchEvent(pointer('pointermove', 0))
      await flushPromises()
      expect([panel.style.left, panel.style.top]).toEqual([window.innerWidth - 308 + 'px', window.innerHeight - 208 + 'px'])
      await header.trigger('dblclick')
      expect([panel.style.left, panel.style.top]).toEqual(['', ''])
      header.element.dispatchEvent(pointer('pointerdown', 105))
      window.dispatchEvent(pointer('pointermove', 200))
      await router.push('/train')
      await flushPromises()
      expect(app.explainDrawer.open).toBe(false)
      app.showExplain('New', 'Help')
      await flushPromises()
      expect(wrapper.get('aside').attributes('style') || '').not.toContain('left')
      document.body.append(modal)
      modal.open = true
      escape()
      expect(app.explainDrawer.open).toBe(true)
      modal.remove()
      escape()
      expect(app.explainDrawer.open).toBe(false)
    } finally {
      modal.remove()
      wrapper.unmount()
    }
  })

  it('loads per-line settings and uses one three-second telemetry timer', async () => {
    vi.useFakeTimers()
    const app = useAppStore()
    const patch = vi.spyOn(api, 'patch').mockResolvedValue({})
    const get = vi.spyOn(api, 'get').mockImplementation(async (path: string) => {
      if (path === '/api/settings') return { settings: { language: 'en', hardware_preset: 'desk', moss_hardware_preset: 'studio' } }
      if (path === '/api/presets') return { anima: [{ id: 'desk' }], moss: [{ id: 'studio' }, { id: 'travel' }] }
      return { gpus: [] }
    })
    try {
      await app.bootstrap()
      expect(app.activeHardwarePresetObj?.id).toBe('desk')
      app.modelMode = 'moss'
      expect(app.activeHardwarePresetObj?.id).toBe('studio')
      await app.setActiveHardwarePreset('travel')
      expect(patch).toHaveBeenCalledWith('/api/settings', { moss_hardware_preset: 'travel' })
      expect(app.hardwarePreset).toBe('desk')
      const readings = () => get.mock.calls.filter(([path]) => path === '/api/system/telemetry')
      await vi.advanceTimersByTimeAsync(2999)
      expect(readings()).toHaveLength(1)
      await vi.advanceTimersByTimeAsync(1)
      expect(readings()).toHaveLength(2)
      expect(get).not.toHaveBeenCalledWith('/api/gpu')
    } finally {
      app.$dispose()
      vi.useRealTimers()
    }
  })

  it('shows host, separate disk and GPU readings without missing laptop sensors', async () => {
    const app = useAppStore()
    const disk = { path: '/work', free_gb: 8.51673215, total_gb: 472.92867421, used_pct: 98.2, low_space: true }
    const data = {
      gpus: [{ index: 0, name: 'Mobile GPU', util_pct: 73, mem_util_pct: 20,
        vram_used_mb: 4096, vram_total_mb: 8192, vram_used_gb: 4, vram_total_gb: 8, vram_pct: 50,
        temp_c: 71, power_draw_w: 60, power_limit_w: null, clock_gr_mhz: 1350, fan_pct: null }],
      cpu: { pct: 12, cores_physical: 12, cores_logical: 24, freq_mhz: 3444.472875 },
      memory: { used_gb: 31, total_gb: 32, pct: 97, swap_used_gb: 0, swap_total_gb: 2, swap_pct: 0 },
      disks: { workspace: disk, models: { ...disk, path: '/models', free_gb: 5, total_gb: 100, used_pct: 95, same_mount: false } },
      summary: { dataset_images: 150, anima_latents: 120, anima_te: 110, anima_pe: 100,
        moss_cached: 70, installed_assets: 31, total_assets: 40 },
    }
    const get = vi.spyOn(api, 'get').mockResolvedValue(data)
    const wrapper = mount(TelemetryPanel)
    await app.refreshGpu()
    expect(get).toHaveBeenCalledWith('/api/system/telemetry')
    expect(app.primaryGpu).toEqual(data.gpus[0])
    for (const text of ['Mobile GPU', '4 / 8 GB', '50%', '73%', '20%', '71 °C', '60 W', '1350 MHz',
      'CPU', '12C / 24T', '3444 MHz', 'RAM', 'Swap', 'Workspace disk', 'Models disk', '464.4 / 472.9 GB (8.5 GB free, 98.2% used)',
      '120 / 110 / 100', '31 / 40']) expect(wrapper.text()).toContain(text)
    expect(wrapper.html()).not.toMatch(/null|NaN|undefined|Fan/)
    expect(wrapper.text()).not.toMatch(/\d+\.\d{6,}/)
    const workspace = wrapper.get('.kg-meter[title="/work"]')
    expect((workspace.get('i').element as HTMLElement).style.getPropertyValue('--at')).toBe('98.2%')
    expect(workspace.classes()).toContain('high')
    expect(wrapper.get('.kg-meter[title="/models"].full').text()).toContain('95.0 / 100.0 GB (5.0 GB free, 95.0% used)')
    expect(wrapper.get('.kg-meter.full').text()).toContain('RAM')
    app.telemetry!.disks.models.same_mount = true
    app.telemetry!.memory.swap_total_gb = 0
    app.telemetry!.memory.pct = 90
    await wrapper.setProps({ compact: true })
    expect(wrapper.text()).not.toMatch(/Models disk|Swap|Dataset images/)
    expect(wrapper.get('.kg-meter.high').text()).toContain('RAM')
    app.lang = 'cn'
    await flushPromises()
    expect(wrapper.get('.kg-meter[title="/work"]').text()).toContain('已用 98.2%')
    wrapper.unmount()
  })

  it('localizes built-in MOSS presets in Chinese and leaves custom text intact', () => {
    const app = useAppStore()
    app.lang = 'cn'
    const labels = {
      moss_int8_16gb: '默认 int8（12–16 GB）',
      moss_low_vram: '低显存 int8 + 换块（8–10 GB）',
      moss_bf16_24gb: '全精度 bf16（24 GB+）',
    }
    for (const [id, label] of Object.entries(labels)) {
      const p = { id, builtin: true, label: 'Original label', description: 'Original description', values: {} }
      expect(app.presetLabel(p)).toBe(label)
      expect(app.presetDescription(p)).toMatch(/\p{Script=Han}/u)
      const custom = { ...p, builtin: false }
      expect(app.presetLabel(custom)).toBe(p.label)
      expect(app.presetDescription(custom)).toBe(p.description)
    }
  })

  it.each(['anima', 'moss', 'qwen'] as const)('lists, saves, edits and deletes %s presets without changing the other lines', async line => {
    const app = useAppStore()
    app.modelMode = line
    const anima = { id: 'default', label: 'Default', description: 'Base', builtin: true, values: { stream: 'fp32' } }
    const moss = { ...anima, id: 'moss_int8_16gb', label: 'MOSS 16', values: { int8: 'full' } }
    const qwen = { ...anima, id: 'qwen_auto', label: 'Qwen Auto', values: { compile_seq: 'dynamic' } }
    const lists = { anima: [anima], moss: [moss], qwen: [qwen] }
    vi.spyOn(api, 'get').mockResolvedValue(lists)
    await app.loadPresets()
    const quick = line === 'anima'
      ? { train_batch_size: 2, gradient_checkpointing: false }
      : line === 'qwen'
        ? { blocks_to_swap: 8, compile_seq: 'static' }
        : { text_encoder: 'fp8', act_offload_blocks: 3 }
    const input = { line, label: 'Travel', description: '', values: { ...quick, custom: [1, 2] } }
    const preset = { ...input, id: 'travel', builtin: false }
    const post = vi.spyOn(api, 'post').mockResolvedValue({ ...lists, [line]: [...lists[line], preset], preset })
    const patch = vi.spyOn(api, 'patch').mockResolvedValue({})
    const del = vi.spyOn(api, 'del').mockResolvedValue(lists)
    const wrapper = mount(PresetManagerDialog, { props: { open: true } })
    expect(wrapper.text()).toContain('Built-in')
    expect(wrapper.text()).toContain(line === 'anima' ? 'stream="fp32"' : line === 'qwen' ? 'compile_seq="dynamic"' : 'int8="full"')
    expect(wrapper.find('.kg-i-trash-can').exists()).toBe(false)
    await wrapper.get('[name="label"]').setValue('Travel')
    for (const [key, v] of Object.entries(quick)) await wrapper.get('[name="' + key + '"]').setValue(String(v))
    await wrapper.get('textarea').setValue('[]')
    await wrapper.get('form').trigger('submit')
    expect(post).not.toHaveBeenCalled()
    await wrapper.get('textarea').setValue('{"custom":[1,2]}')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/api/presets', input)
    const key = line === 'anima' ? 'hardware_preset' : line === 'qwen' ? 'qwen_hardware_preset' : 'moss_hardware_preset'
    expect(patch).toHaveBeenCalledWith('/api/settings', { [key]: 'travel' })
    expect(app.activeHardwarePresetObj?.id).toBe('travel')
    expect(wrapper.get('.wb-preset-list .kg-badge.iolite').text()).toBe('Active')
    await wrapper.get('.kg-i-edit').trigger('click')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('/api/presets', { ...input, id: 'travel' })
    await wrapper.get('.kg-i-trash-can').trigger('click')
    expect(del).not.toHaveBeenCalled()
    await wrapper.get('dialog .kg-btn.final').trigger('click')
    await flushPromises()
    expect(del).toHaveBeenCalledWith('/api/presets/' + line + '/travel')
    expect(app.activeHardwarePresetId).toBe(lists[line][0].id)
    wrapper.unmount()
  })

  it('scopes samples to the selected log job and only filters all samples by folder', async () => {
    const daemon = useDaemonStore()
    daemon.activeJobId = 'running'
    daemon.selectedLogJobId = 'job/2'
    const groups = [{ folder: 'run/2', label: 'Second', count: 1 }]
    const get = vi.spyOn(api, 'get').mockResolvedValue({ groups, items: [], matched_job_folder: null })
    const wrapper = mount(LiveConsoleDock, { attachTo: document.body })
    try {
      await wrapper.findAll('[role="tab"]')[3].trigger('click')
      await flushPromises()
      expect(get).toHaveBeenLastCalledWith('/api/samples?job_id=job%2F2&limit=24')
      expect(wrapper.text()).toContain('No samples yet for this job')
      get.mockResolvedValue({ groups, items: [{ path: 'run/2/a.png', name: 'a.png' }] })
      await wrapper.findAll('.kg-seg button')[1].trigger('click')
      await flushPromises()
      expect(get).toHaveBeenLastCalledWith('/api/samples?limit=24')
      await wrapper.get('.kg-bar .kg-select').trigger('click')
      await flushPromises()
      const opt = Array.from(document.body.querySelectorAll<HTMLButtonElement>('[role="listbox"] [role="option"]'))
        .find(b => b.textContent?.includes('Second'))!
      opt.click()
      await flushPromises()
      expect(get).toHaveBeenLastCalledWith('/api/samples?folder=run%2F2&limit=24')
      await wrapper.get('.wb-thumb').trigger('click')
      expect(wrapper.get('dialog').attributes('aria-label')).toBe('run/2/a.png')
    } finally {
      wrapper.unmount()
    }
  })

  it('patches individual assets and requires confirmation before creating a CLI link', async () => {
    const catalog = {
      models_root: '/weights', default_models_dir: '/work/models', effective_models_dir: '/weights',
      symlink_status: { path: '/work/models', is_symlink: false, points_to_custom: false, can_link: true },
      packs: [{ id: 'anima', title: 'Anima', missing_ids: [], installed_count: 1, total_count: 1,
        assets: [{ id: 'anima_dit', location: '/weights/dit', custom_path: '', is_custom: true, installed: true, size_bytes: 2048 }] }],
    }
    const get = vi.spyOn(api, 'get').mockResolvedValue(catalog)
    const post = vi.spyOn(api, 'post').mockResolvedValue(catalog)
    vi.spyOn(useAppStore(), 'refreshGpu').mockResolvedValue()
    const wrapper = mount(ModelsView, { global: { stubs: { DragonGirlCompanion: { template: '<div><slot /></div>' } } } })
    await flushPromises()
    await wrapper.get('.kg-i-edit').trigger('click')
    await wrapper.get('dialog input').setValue('/local/custom.safetensors')
    await wrapper.get('dialog .main').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/api/models/paths', { asset_paths: { anima_dit: '/local/custom.safetensors' } })
    expect(get).toHaveBeenCalledTimes(2)
    await wrapper.get('.wb-catalog .kg-i-connect').trigger('click')
    expect(post).toHaveBeenCalledTimes(1)
    await wrapper.get('dialog .main').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('/api/models/symlink', { confirm: true })
    wrapper.unmount()
  })
})

describe('V3-C workbench and FIFO pipelines', () => {
  const stubs = { DragonGirlCompanion: { template: '<div><slot /></div>' } }
  const preset = (id: string, values = {}, builtin = false) => ({ id, label: id, builtin, values, description: '' })
  const variants = {
    recipes: [{ id: 'lora_standard', base_variant: 'lora', overrides: { network_dim: 8 } }],
    families: { custom: [{ name: 'custom/ink', label: 'Ink' }] },
    easycontrol_tasks: 'colorize inpaint near_twins phash_edit region sanitize subject subject_edit'.split(' ').map(name => ({ name })),
  }
  const moss = () => ({
    recipes: ['lora', 'selective', 'selfdistill'].map(key => ({
      key, config: 'configs/moss/' + (key === 'selective' ? 'lora_selective' : key) + '.toml',
    })),
    teacher_cache_needed: true, active_recipe: 'lora',
    schemas: {
      cache: [{ name: 'text_encoder' }],
      train: [{ name: 'rank', type: 'int' }, { name: 'int8' }, { name: 'distill', advanced: true }],
      test: [{ name: 'int8' }, { name: 'prompt' }],
    },
    values: { cache: { text_encoder: 'bf16' }, train: { rank: 4, int8: 'off', distill: 'off' }, test: { int8: 'off', prompt: '' } },
    plans: { train: { int8: { int8: 'full' }, bf16: { int8: 'off' } } },
  })
  beforeEach(() => {
    setActivePinia(createPinia())
    const app = useAppStore()
    app.lang = 'en'
    app.hardwarePreset = 'default'
    app.mossHardwarePreset = 'basic'
    app.presetsByLine = {
      anima: [preset('default', {}, true), preset('desk')],
      moss: [preset('basic', { int8: 'full' }, true), preset('travel', { int8: 'off', text_encoder: 'fp8', unknown: 5 })],
      qwen: [preset('qwen_auto', {}, true), preset('qwen_custom', { blocks_to_swap: 12 })],
    }
  })
  afterEach(() => { vi.restoreAllMocks() })

  function memoryRouter() {
    return createRouter({ history: createMemoryHistory(), routes: workbenchRouter.options.routes })
  }
  function mountTrain() {
    return mount(MossTrainView, { global: { stubs, plugins: [memoryRouter()] } })
  }

  it('redirects bookmarked MOSS tabs and preserves unrelated query parameters and fragments', async () => {
    const router = memoryRouter()
    for (const [legacy, target, title] of [
      ['', '/moss/train', 'nav.config'], ['?tab=cache', '/moss/preprocess', 'nav.preprocess'],
      ['?tab=test', '/moss/test', 'nav.mossTest'], ['?tab=train', '/moss/train', 'nav.config'],
    ]) {
      await router.push('/moss/t2i' + legacy)
      expect(router.currentRoute.value.fullPath).toBe(target)
      expect(router.currentRoute.value.meta.titleKey).toBe(title)
    }
    await router.push('/moss/t2i?tab=test&mode=moss#output')
    expect(router.currentRoute.value.fullPath).toBe('/moss/test?mode=moss#output')
    expect(router.resolve('/moss/i2i').meta.titleKey).toBe('nav.mossI2i')
  })

  it('mirrors mobile and desktop workflow links across all three lines and switches symmetrically', async () => {
    const router = memoryRouter()
    const app = useAppStore()
    vi.spyOn(api, 'patch').mockResolvedValue({})
    await router.push('/preprocess')
    const view = mount(WorkbenchShell, { global: { plugins: [router], stubs: { RouterView: true } } })
    async function pickLine(idx: number, expectedPath?: string) {
      await view.findAll('.wb-head-mode-switch button')[idx].trigger('click')
      if (expectedPath) {
        await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(expectedPath))
      }
      await flushPromises()
    }
    app.modelMode = 'anima'
    await pickLine(1, '/moss/preprocess') // MOSS
    expect(view.findAll('a.kg-nav').slice(0, 6).map(a => a.attributes('href'))).toEqual([
      '/', '/curation', '/moss/preprocess', '/moss/train', '/moss/test', '/moss/i2i',
    ])
    expect(view.findAll('.kg-bottom a').map(a => a.attributes('href'))).toEqual([
      '/', '/moss/preprocess', '/moss/train', '/moss/test', '/queue',
    ])
    await pickLine(2, '/qwen/preprocess') // Qwen
    await router.push('/moss/i2i')
    await pickLine(0, '/easycontrol') // Anima
    await router.push('/merge')
    await pickLine(1, '/moss/train') // MOSS
    await router.push('/moss/test')
    await pickLine(0, '/test') // Anima now has symmetric /test!
    await pickLine(2, '/qwen/test') // Qwen symmetric /qwen/test!
    view.unmount()
  })

  it('mirrors the method card, updates origins and folds expert fields in shared group order', async () => {
    const app = useAppStore()
    const data = moss()
    const train = {
      epochs: 8, cache: 'folder', algo: 'lora', rank: 12, int8: 'off', distill: 'off',
      alpha: null, factor: -1, down_init: 'kaiming', model: 'base',
    }
    vi.spyOn(api, 'get').mockResolvedValue({
      ...data, values: { ...data.values, train },
      schemas: { ...data.schemas, train: Object.entries(train).map(([name, value]) => ({
        name, type: typeof value === 'number' ? 'int' : 'str', default: name === 'rank' ? 4 : value,
        advanced: name === 'distill',
      })) },
    })
    const post = vi.spyOn(api, 'post').mockResolvedValue({ patch: { rank: 32, int8: 'off', algo: 'lora' } })
    const view = mountTrain()
    await flushPromises()
    const card = view.get('section.kg-card.kg-stack.wb-methods')
    expect(card.get('header code').text()).toBe('configs/moss/lora.toml')
    const [adapters, recipes] = card.findAll('[role="radiogroup"]')
    expect(adapters.findAll('label.kg-pick b').map(b => b.text())).toEqual(['LoRA', 'LoKr', 'LoHa'])
    expect((adapters.get('input:checked').element as HTMLInputElement).value).toBe('lora')
    expect((recipes.get('input:checked').element as HTMLInputElement).value).toBe('lora')
    expect(card.find('.kg-badge').exists()).toBe(false)
    expect(view.findAll('.wb-field-group h3').slice(0, 3).map(h => h.text())).toEqual(
      ['network', 'files', 'training'].map(key => app.t('group.' + key)),
    )
    const field = (key: string) => view.findAllComponents(DynamicField).find(f => f.props('fieldKey') === key)!
    expect(field('rank').props('modelValue')).toBe(12)
    expect(field('rank').get('.kg-badge.iolite').text()).toBe(app.t('origin.recipe'))
    expect(field('int8').get('.kg-badge.amber').text()).toBe(app.t('origin.preset'))
    expect(field('algo')).toBeUndefined()
    expect(field('factor')).toBeUndefined()
    await adapters.findAll('input')[1].trigger('change')
    expect(post).toHaveBeenCalledTimes(1)
    expect(field('factor').props('modelValue')).toBe(-1)
    expect(view.get('.wb-sticky-bar .amber').text()).toBe(app.t('train.unsaved'))
    await card.get('.kg-i-renew').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('/api/moss/t2i/recipe', expect.objectContaining({ recipe: 'lora' }))
    expect(field('rank').props('modelValue')).toBe(32)
    expect(field('int8').props('origin')).toBe('')
    expect((adapters.get('input:checked').element as HTMLInputElement).value).toBe('lokr')
    await view.findAll('.wb-editor-toolbar [role=tab]')[1].trigger('click')
    const folds = view.findAll('.kg-card.flush details.kg-fold')
    expect(folds.map(f => f.element.hasAttribute('open'))).toEqual([true, false])
    expect(field('algo')).toBeUndefined()
    expect(field('down_init')).toBeUndefined()
    await view.get('[type=search]').setValue('cache')
    expect(field('cache').props('modelValue')).toBe('folder')
    await view.get('.wb-sticky-bar .kg-i-save').trigger('click')
    expect(post).toHaveBeenLastCalledWith('/api/moss/t2i/save', expect.objectContaining({
      train: expect.objectContaining({ algo: 'lokr', factor: -1, alpha: null }),
    }))
    view.unmount()
  })

  it('shows six localized cache facts and retains edits on rescan and navigation', async () => {
    const data = moss()
    const scan = { images: 1234, pairs: 50, text_cached: 6, latents_cached: 7, stale_text: 2, duplicates: 0 }
    const get = vi.spyOn(api, 'get').mockResolvedValue({
      ...data, scan, values: { ...data.values, cache: { src: 'source', out: 'cached', text_encoder: 'bf16' } },
    })
    vi.spyOn(api, 'post').mockResolvedValue({ patch: {} })
    const view = mount(MossPreprocessView, { global: { stubs } })
    await flushPromises()
    expect(view.findAll('.kg-facts dd').map(dd => dd.text())).toEqual(['source', 'cached', '1,234', '7', '6', '50'])
    expect(view.findAll('.kg-card header .kg-caption b').map(b => b.text())).toEqual(['2', '0'])
    expect(view.get('.kg-facts').text()).not.toMatch(/text_cached|stale_text|[{}]/)
    await view.get('.kg-form input').setValue('fp8')
    await view.get('.wb-sticky-bar .quiet').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenCalledTimes(2)
    expect(view.getComponent(DynamicField).props('modelValue')).toBe('fp8')
    view.unmount()
    const train = mountTrain()
    await flushPromises()
    await train.get('.wb-sticky-bar button').trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledWith('/api/moss/t2i/save', expect.objectContaining({
      cache: expect.objectContaining({ text_encoder: 'fp8' }),
    }))
    train.unmount()
  })

  it('keeps unapplied source edits separate when switching MOSS pages', async () => {
    vi.spyOn(api, 'get').mockImplementation(async () => moss())
    vi.spyOn(api, 'post').mockResolvedValue({ patch: {} })
    const first = mountTrain()
    await flushPromises()
    await first.findAll('.wb-editor-toolbar [role=tab]')[2].trigger('click')
    await first.get('textarea.wb-toml-editor').setValue('{"rank":')
    first.unmount()
    const prep = mount(MossPreprocessView, { global: { stubs } })
    await flushPromises()
    expect(prep.get('.wb-sticky-bar .main').attributes('disabled')).toBeUndefined()
    prep.unmount()
    const train = mountTrain()
    await flushPromises()
    expect((train.get('.wb-toml-editor').element as HTMLTextAreaElement).value).toBe('{"rank":')
    expect(train.get('.wb-sticky-bar .main').attributes('disabled')).toBeDefined()
    await train.get('.wb-source header .kg-acts .quiet').trigger('click')
    expect(train.get('.wb-sticky-bar .main').attributes('disabled')).toBeUndefined()
    train.unmount()
  })

  it('opens recent output in a lightbox and adapts int8 training presets to generation', async () => {
    const data = moss()
    vi.spyOn(api, 'get').mockResolvedValue({
      ...data, test_runs: [{ name: 'run', images: [{ output: 'run/out.png' }] }],
      schemas: { ...data.schemas, test: [...data.schemas.test, { name: 'blocks_to_swap', type: 'int' }] },
      values: { ...data.values, test: { ...data.values.test, blocks_to_swap: 20 } },
    })
    const view = mount(MossTestView, { global: { stubs } })
    await flushPromises()
    expect(view.findAllComponents(DynamicField).map(f => f.props('modelValue'))).toEqual(['', 'on', 0])
    await view.get('.wb-gallery button').trigger('click')
    expect(view.get('dialog[open] .wb-lightbox-img').attributes('src')).toBe('/api/media?path=run%2Fout.png')
    await view.get('dialog').trigger('cancel')
    expect(view.find('dialog').exists()).toBe(false)
    view.unmount()
  })

  it('partitions every field exactly once including new request keys', () => {
    const groups = {
      cache: ['files', 'image', 'text', 'options'],
      train: ['network', 'files', 'training', 'sampling', 'distill', 'engine'],
      test: ['files', 'sampling', 'accel'],
    }
    const names = Object.keys(WEB_I18N.en).filter(k => /^(field|mossField)\./.test(k)).map(k => k.split('.')[1])
    const schema = [...new Set([...names, 'teacher', 'new_schema_field'])].map(name => ({ name }))
    for (const stage of stages) {
      const cards = mossGroups(stage, schema)
      expect(cards.map(c => c.name)).toEqual([...groups[stage], 'other'])
      expect(cards.at(-1)?.fields).toContain(schema.at(-1))
      expect(cards.flatMap(c => c.fields.map(f => f.name)).sort()).toEqual(schema.map(f => f.name).sort())
    }
  })

  it('groups MOSS fields, searches help, validates JSON, and scopes topbar presets to each schema', async () => {
    const app = useAppStore()
    app.modelMode = 'moss'
    vi.spyOn(api, 'get').mockResolvedValue(moss())
    const post = vi.spyOn(api, 'post').mockResolvedValue({ jobs: [] })
    const view = mountTrain()
    await flushPromises()
    expect(view.findAll('.wb-editor .kg-form.two')).toHaveLength(2)
    expect(view.get('.wb-sticky-bar').text()).toContain('LoRA / basic')
    expect(view.find('.kg-note.waits').exists()).toBe(false)
    const modes = view.findAll('.wb-editor-toolbar [role=tab]')
    expect(modes.map(m => m.text())).toEqual([app.t('train.core'), app.t('train.advanced'), app.t('editor.source')])
    await modes[1].trigger('click')
    expect(view.findAllComponents(DynamicField).map(f => f.props('fieldKey'))).toEqual(['distill'])
    await view.get('[type=search]').setValue('teacher target')
    expect(view.getComponent(DynamicField).props('fieldKey')).toBe('distill')
    await modes[2].trigger('click')
    const editor = view.get('textarea')
    await editor.setValue('{')
    expect(view.find('[role=alert]').exists()).toBe(true)
    expect(view.get('.wb-sticky-bar button').attributes('disabled')).toBeDefined()
    await editor.setValue('{"rank":16}')
    app.mossHardwarePreset = 'travel'
    await flushPromises()
    expect(view.get('.wb-sticky-bar .amber').text()).toBe(app.t('train.unsaved'))
    await view.findAll('.wb-sticky-bar button')[1].trigger('click')
    await view.get('[name=not_before]').setValue('23:30')
    await view.get('dialog .main').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/api/moss/t2i/save', {
      cache: { text_encoder: 'fp8' }, train: { int8: 'off', rank: 16, distill: 'off' }, test: { int8: 'off', prompt: '' },
    })
    expect(post).toHaveBeenCalledWith('/api/moss/t2i/run', expect.objectContaining({
      action: 'chain', start: null, not_before: '23:30', train: { rank: 16, int8: 'off' },
    }))
    view.unmount()
  })

  it('updates the teacher notice on recipe changes and ignores a stale warning for off', async () => {
    vi.spyOn(api, 'get').mockResolvedValue(moss())
    vi.spyOn(api, 'post')
      .mockResolvedValueOnce({ patch: { distill: 'off' } })
      .mockResolvedValueOnce({ teacher_cache_needed: true, patch: { distill: 'teacher' } })
      .mockResolvedValueOnce({ teacher_cache_needed: true, patch: { distill: 'off' } })
    const view = mountTrain()
    await flushPromises()
    const recipes = view.findAll('.wb-methods [aria-label="Training recipe"] input')
    await recipes[2].trigger('change')
    await flushPromises()
    expect(view.find('.kg-note.waits').exists()).toBe(true)
    await recipes[1].trigger('change')
    await flushPromises()
    expect(view.get('.wb-methods code').text()).toBe('configs/moss/lora_selective.toml')
    await view.get('.wb-methods .kg-i-help').trigger('click')
    expect(useAppStore().explainDrawer.html).toContain('21–41')
    expect(view.find('.kg-note.waits').exists()).toBe(false)
    view.unmount()
  })

  it('localizes both MOSS i2i task choices when switching languages', async () => {
    const tasks = ['swap_text', 'character_ref']
    vi.spyOn(api, 'get').mockResolvedValue({ ...moss(), tasks, task: tasks[0] })
    const view = mount(MossI2IView, { global: { stubs }, attachTo: document.body })
    const app = useAppStore()
    try {
      for (const [lang, swap, ref] of [
        ['cn', '文字替换', '角色参考'],
        ['en', 'Swap Text', 'Character Ref'],
        ['ja', '文字置換', 'キャラクター参照'],
        ['ko', '텍스트 교체', '캐릭터 참조'],
      ] as const) {
        app.lang = lang
        await flushPromises()
        await view.get('.wb-methods .kg-select').trigger('click')
        await flushPromises()
        const labels = Array.from(document.body.querySelectorAll('[role="listbox"] [role="option"] .grow'))
          .map(el => el.firstChild?.textContent?.trim())
        expect(labels).toEqual([swap, ref])
        await view.get('.wb-methods .kg-select').trigger('click')
        await flushPromises()
      }
    } finally {
      view.unmount()
    }
  })

  it('separates i2i preparation, training and generation with staged pair facts', async () => {
    const daemon = useDaemonStore()
    daemon.activeJobId = 'stage-region'
    const get = vi.spyOn(api, 'get').mockResolvedValue({ ...moss(), tasks: ['region'], task: 'region', staged: { count: 7 } })
    const view = mount(MossI2IView, { global: { stubs } })
    await flushPromises()
    const stages = view.findAll('.wb-i2i-steps button')
    expect(stages).toHaveLength(3)
    expect(view.get('.wb-methods .kg-select').text()).toContain('Region editing')
    expect(view.get('.wb-methods header code').text()).toBe('configs/moss/i2i/region/cache.toml')
    expect(view.get('.wb-methods .kg-badge.sage').text()).toContain('7')
    await stages[2].trigger('click')
    expect(view.findAllComponents(DynamicField).map(f => f.props('fieldKey'))).toEqual(['prompt', 'int8'])
    expect(view.get('.wb-sticky-bar .main').text()).toBe(useAppStore().t('moss.runTest'))
    await view.get('.kg-form input').setValue('ink')
    get.mockResolvedValue({ task: 'region', staged: { count: 12 } })
    daemon.activeJobId = null
    await flushPromises()
    expect(view.get('.wb-methods').text()).toContain('12')
    expect(view.getComponent(DynamicField).props('modelValue')).toBe('ink')
    view.unmount()
  })

  it('shows Turbo and ΔW Soup together, syncs soup.toml target and stops if saving fails', async () => {
    vi.spyOn(api, 'get').mockResolvedValue({
      families: { experimental: [] },
      sections: [{ name: '', fields: [{ key: 'path_pattern', value: '*' }] }, { name: 'soup', fields: [{ key: 'no_uncond', value: true }] }],
    })
    const post = vi.spyOn(api, 'post').mockRejectedValue(new Error('save failed'))
    const view = mount(ExperimentalView, { global: { stubs } })
    await flushPromises()
    expect(view.findAll('.wb-methods label.kg-pick')).toHaveLength(2)
    const patternField = view.findAllComponents(DynamicField).find(f => f.props('fieldKey') === 'path_pattern')!
    expect(patternField.props('modelValue')).toBe('*')
    await patternField.get('input').setValue('artist/*')
    await view.get('.wb-sticky-bar .main').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledTimes(1)
    expect(post).toHaveBeenCalledWith('/api/toolkits/sectioned/soup/save', {
      sections: [{ name: '', fields: [{ key: 'path_pattern', value: 'artist/*' }] }, { name: 'soup', fields: [{ key: 'no_uncond', value: true }] }],
    })
    view.unmount()
  })

  it('updates ExplainFloat live when switching Anima adapters and recipes, and keeps origin badges visible', async () => {
    const app = useAppStore()
    app.showFieldHints = false
    const formsCss = readFileSync(resolve(__dirname, '../styles/forms.css'), 'utf8')
    expect(formsCss).not.toMatch(/\.wb-editor:not\(\.with-hints\)\s+\.wb-field\s*>\s*\.name\s*>\s*\.kg-badge\s*\{\s*display:\s*none/)
    const get = vi.spyOn(api, 'get').mockImplementation(async path => {
      if (path === '/api/anima/variants') return {
        ...variants,
        recipes: [
          { id: 'lora_standard', base_variant: 'lora', overrides: { network_dim: 8 } },
          { id: 'lora_repa', base_variant: 'lora', overrides: { use_repa: true } },
          { id: 'tlora', base_variant: 'tlora', overrides: { use_timestep_mask: true } },
        ],
      }
      if (path.startsWith('/api/explanations/method/')) {
        const name = path.split('/')[4].split('?')[0]
        return { html: `<p>Guide for ${name}</p>` }
      }
      return { path: 'method.toml', merged: { network_dim: 32 }, origins: { network_dim: 'preset' } }
    })
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/train', component: { template: '<div />' } }] })
    const view = mount(TrainConfigView, { global: { stubs, plugins: [router] } })
    await flushPromises()
    expect(view.findAll('.wb-methods label.kg-pick span').length).toBeGreaterThanOrEqual(2)
    await view.get('.wb-methods header .kg-btn.quiet.small:last-child').trigger('click')
    await flushPromises()
    expect(app.explainDrawer.open).toBe(true)
    expect(app.explainDrawer.source).toBe('method')
    expect(app.explainDrawer.html).toContain('Guide for lora')
    await view.findAll('.wb-methods .wb-picker')[1].findAll('input')[1].trigger('change')
    await flushPromises()
    await view.findAll('.wb-methods .wb-picker')[0].findAll('input')[1].trigger('change')
    await flushPromises()
    expect(app.explainDrawer.html).toContain('Guide for tlora')
    expect(get).toHaveBeenCalledWith(expect.stringContaining('/api/explanations/method/tlora'))
    view.unmount()
  })

  it('formats Unix epoch submitted_at timestamps cleanly in QueueView', async () => {
    const daemon = useDaemonStore()
    daemon.jobs = [{ id: 'j-ts', method: 'lora', state: 'stopped', submitted_at: 1798690647.320651 } as any]
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/queue', component: { template: '<div />' } }] })
    const view = mount(QueueView, { global: { stubs, plugins: [router] } })
    await flushPromises()
    expect(view.text()).not.toContain('1798690647')
    expect(view.get('.wb-jobs tbody td:nth-child(4)').text()).toMatch(/\d{2}:\d{2}/)
    view.unmount()
  })

  it('loads all eight EasyControl tasks alongside the general method', async () => {
    const get = vi.spyOn(api, 'get').mockImplementation(async path =>
      path === '/api/anima/variants' ? variants : { path: 'task.toml', sections: [
        { name: 'training', fields: [{ key: 'network_dim', value: 12 }] },
        { name: 'variant', fields: [{ key: 'label', value: 'example' }] },
      ], raw_toml: '' })
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<div />' } }] })
    const view = mount(EasyControlView, { global: { stubs, plugins: [router] }, attachTo: document.body })
    try {
      await flushPromises()
      await view.get('.wb-methods .kg-select').trigger('click')
      await flushPromises()
      expect(document.body.querySelectorAll('[role="listbox"] [role="option"]')).toHaveLength(9)
      await view.get('.wb-methods .kg-select').trigger('click')
      await flushPromises()
      for (const [idx, task] of variants.easycontrol_tasks.entries()) {
        await view.get('.wb-methods .kg-select').trigger('click')
        await flushPromises()
        const opts = document.body.querySelectorAll<HTMLButtonElement>('[role="listbox"] [role="option"]')
        opts[idx + 1].click()
        await flushPromises()
        expect(get).toHaveBeenCalledWith('/api/anima/easycontrol/tasks/' + task.name)
        expect(view.find('.wb-task-summary').exists()).toBe(false)
        expect(view.text()).toContain('i2i_tasks/')
        expect(view.findAll('[role=tab]')).toHaveLength(3)
      }
    } finally {
      view.unmount()
    }
  })

  it('renders Anima preprocess options as structured fields with help buttons and chain-train action', async () => {
    vi.spyOn(api, 'get').mockResolvedValue({
      source_dir: 'image_dataset',
      source_image_count: 0,
      cache_dir: 'post_image_dataset/lora',
      cache_counts: { latents: 0, te: 0, pe: 0 },
      knobs: [{ key: 'source_image_dir', section: 'files', kind: 'str', default: 'image_dataset', is_caption_step: false }],
      values: { source_image_dir: 'image_dataset' },
      stages: [{ id: 'resize', fields: [{ dest: 'target_res', kind: 'list' }], defaults: { target_res: [1024] }, values: { target_res: [1024] } }],
      stage_values: { resize: { target_res: [1024] } },
      crop_anchors: ['center'],
    })
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/preprocess', component: { template: '<div />' } }] })
    const view = mount(PreprocessView, { global: { stubs, plugins: [router] } })
    await flushPromises()
    const fieldKeys = view.findAll('.wb-field .wb-field-key').map(el => el.text())
    for (const key of ['skip_vae', 'skip_te', 'reconcile', 'delete']) {
      expect(fieldKeys).toContain(key)
      expect(view.find(`.wb-field-help[aria-label*="${key}"]`).exists()).toBe(true)
    }
    const rawCheckboxes = view.findAll('.wb-editor input[type="checkbox"]').filter(cb => !cb.element.closest('.wb-field'))
    expect(rawCheckboxes).toHaveLength(0)
    expect(view.find('.wb-sticky-bar').text()).toContain(useAppStore().t('train.chain'))
    view.unmount()
  })

  it('saves current Anima recipe overrides before quick submit', async () => {
    const config = { path: 'lora.toml', merged: { network_dim: 4 } }
    vi.spyOn(api, 'get').mockImplementation(async path => path === '/api/anima/variants' ? variants : config)
    const post = vi.spyOn(api, 'post').mockResolvedValue({ ...config, job_id: 'job1' })
    vi.spyOn(useDaemonStore(), 'watchJobLogs').mockResolvedValue()
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<div />' } }] })
    const view = mount(TrainConfigView, { global: { stubs, plugins: [router] } })
    await flushPromises()
    await view.findAll('.wb-sticky-bar button')[1].trigger('click')
    await view.get('[name=chain_preprocess]').setValue(false)
    await view.get('dialog[open] .main').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenNthCalledWith(1, '/api/anima/config/lora/save', expect.objectContaining({ values: { network_dim: 8 } }))
    expect(post).toHaveBeenNthCalledWith(2, '/api/anima/train', {
      variant: 'lora', preset: 'default', chain_preprocess: false, start: null, not_before: null,
    })
    view.unmount()
  })

  it.each(['anima', 'moss', 'qwen'] as const)('queues a scheduled %s pipeline with an independent custom preset', async line => {
    useAppStore().modelMode = line
    vi.spyOn(api, 'get').mockImplementation(async path => {
      if (path === '/api/anima/variants') return variants
      if (path === '/api/qwen/state') return {
        schemas: { train: [{ name: 'algo', choices: ['lora', 'lokr', 'loha'] }] },
        values: { train: { algo: 'lora' } },
      }
      return moss()
    })
    const post = vi.spyOn(api, 'post').mockResolvedValue(line === 'anima' ? { job_id: 'prep' } : { jobs: [{ job_id: 'cache' }] })
    const dialog = mount(QueuePipelineDialog, { props: { open: true } })
    await flushPromises()
    await dialog.get('[name=not_before]').setValue('2026-12-30 23:30')
    await dialog.get('[name=preset]').setValue(line === 'anima' ? 'desk' : line === 'qwen' ? 'qwen_custom' : 'travel')
    if (line === 'anima') {
      await dialog.get('[name=variant]').setValue('custom/ink')
      await dialog.get('[name=path_scope]').setValue('art')
      await dialog.get('[name=output_name]').setValue('Ink')
    } else if (line === 'qwen') {
      await dialog.get('[name=algo]').setValue('lokr')
      await dialog.get('[name=src]').setValue('art')
      await dialog.findAll('[name=gate]')[1].setValue()
    } else {
      await dialog.get('[name=recipe]').setValue('selective')
      await dialog.get('[name=src]').setValue('art')
      await dialog.findAll('[name=gate]')[1].setValue()
    }
    await dialog.get('.main').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/api/daemon/enqueue-pipeline', {
      line, not_before: '2026-12-30 23:30',
      ...(line === 'anima'
        ? { variant: 'custom/ink', preset: 'desk', path_scope: 'art', output_name: 'Ink', chain_preprocess: true, start: null }
        : line === 'qwen'
          ? { algo: 'lokr', preset: 'qwen_custom', src: 'art', cache: '', output: '', chain_cache: true, start: false }
          : { recipe: 'selective', preset: 'travel', src: 'art', cache: '', output: '', chain_cache: true, start: false }),
    })
    expect(dialog.emitted('close')).toHaveLength(1)
    dialog.unmount()
  })

  it('renders scheduled chains and both frozen snapshots, including the real preset', async () => {
    const daemon = useDaemonStore()
    daemon.selectedLogJobId = 'prep'
    vi.spyOn(api, 'get').mockResolvedValue({ jobs: [{
      id: 'prep', state: 'queued', not_before: Date.now() / 1000 + 3600,
      config_snapshot: { path_scope: 'ink-images' }, chained_job_id: 'job2',
      chain_train: { method: 'lora', preset: 'default', config_snapshot: { preset: 'Studio', network_dim: 64 } },
    }] })
    const view = mount(QueueView, { global: { stubs } })
    await flushPromises()
    expect(view.get('td .sapphire').text()).toContain('Preprocess → Train')
    expect(view.get('td .amber').text()).toMatch(/Scheduled \d\d:\d\d/)
    expect(view.get('td .sage').text()).toContain('job2')
    const snapshots = view.findAll('.kg-facts')
    expect(snapshots[0].text()).toContain('ink-images')
    expect(snapshots[1].text()).toContain('Studio')
    expect(snapshots[1].text()).not.toContain('default')
    view.unmount()
  })

  it('selects jobs inside LiveConsoleDock queue without hijacking tabs, and switches samples in place', async () => {
    const daemon = useDaemonStore()
    const watchSpy = vi.spyOn(daemon, 'watchJobLogs').mockResolvedValue()
    daemon.jobs = [
      { id: 'job-a', label: 'A', state: 'stopped' } as any,
      { id: 'job-b', label: 'B', state: 'stopped' } as any,
    ]
    daemon.selectedLogJobId = 'job-a'
    const get = vi.spyOn(api, 'get').mockResolvedValue({ groups: [], items: [], matched_job_folder: null })
    const dock = mount(LiveConsoleDock, { attachTo: document.body })
    try {
      await dock.findAll('[role="tab"]')[2].trigger('click')
      await flushPromises()
      await dock.findAll('.kg-list > li')[1].trigger('click')
      expect(watchSpy).toHaveBeenCalledWith('job-b')
      expect(dock.findAll('[role="tab"]')[2].attributes('aria-selected')).toBe('true')
      await dock.findAll('.wb-job-jump button')[2].trigger('click')
      await flushPromises()
      expect(dock.findAll('[role="tab"]')[3].attributes('aria-selected')).toBe('true')
      expect(get).toHaveBeenCalledWith(expect.stringContaining('/api/samples?'))
      await dock.get('.wb-console-job').trigger('click')
      await flushPromises()
      const opt = Array.from(document.body.querySelectorAll<HTMLButtonElement>('[role="listbox"] [role="option"]'))
        .find(b => b.textContent?.includes('B'))!
      opt.click()
      await flushPromises()
      expect(watchSpy).toHaveBeenLastCalledWith('job-b')
    } finally {
      dock.unmount()
    }
  })

  it('hides Anima family switcher without custom variants and keeps T-LoRA single recipe in a segmented box', async () => {
    vi.spyOn(api, 'get').mockImplementation(async path => {
      if (path === '/api/anima/variants') return {
        recipes: [
          { id: 'lora_standard', base_variant: 'lora', overrides: {} },
          { id: 'tlora', base_variant: 'tlora', overrides: { use_timestep_mask: true } },
        ],
        families: { custom: [] },
        easycontrol_tasks: [],
      }
      return { path: 'method.toml', merged: { network_dim: 32 }, origins: { network_dim: 'method' } }
    })
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/train', component: { template: '<div />' } }] })
    const view = mount(TrainConfigView, { global: { stubs, plugins: [router] } })
    await flushPromises()
    expect(view.find('.wb-method-family').exists()).toBe(false)
    await view.findAll('.wb-methods .wb-picker')[0].findAll('input')[1].trigger('change')
    await flushPromises()
    expect(view.findAll('.wb-methods .wb-picker')[1].find('.kg-seg.single').exists()).toBe(true)
    view.unmount()
  })

  it('renders MOSS resolution as clickable preset pills plus a custom integer input', async () => {
    const data = moss()
    vi.spyOn(api, 'get').mockResolvedValue({
      ...data,
      schemas: { ...data.schemas, cache: [{ name: 'resolution', type: 'int', default: 1024 }] },
      values: { ...data.values, cache: { resolution: 1024 } },
    })
    const view = mount(MossPreprocessView, { global: { stubs } })
    await flushPromises()
    const pills = view.findAll('.wb-tiers button.kg-choice')
    expect(pills.map(p => p.text())).toEqual(['512', '768', '896', '1024', '1280', '1536'])
    expect(view.find('.wb-tiers input.wb-tier-custom').exists()).toBe(true)
    await pills[1].trigger('click')
    expect(pills[1].attributes('aria-pressed')).toBe('true')
    expect((view.get('.wb-tier-custom').element as HTMLInputElement).value).toBe('768')
    view.unmount()
  })

  it('keeps only one FormActions footer bar in #wb-footer-slot when switching KeepAlive line pages', async () => {
    const makePage = (label: string) => defineComponent({
      components: { FormActions },
      template: `<FormActions :disabled="false" :save-label="'Save ' + '${label}'"><button type="button" class="kg-btn main">Run ${label}</button></FormActions>`,
    })
    const PageAnima = makePage('Anima')
    const PageMoss = makePage('MOSS')
    const PageQwen = makePage('Qwen')
    const Host = defineComponent({
      components: { PageAnima, PageMoss, PageQwen },
      setup() {
        const current = ref<'PageAnima' | 'PageMoss' | 'PageQwen'>('PageAnima')
        return { current }
      },
      template: `
        <div>
          <KeepAlive :max="3">
            <component :is="current" :key="current" />
          </KeepAlive>
          <div id="wb-footer-slot" />
        </div>
      `,
    })
    const wrapper = mount(Host, { attachTo: document.body })
    try {
      const slot = () => document.getElementById('wb-footer-slot')!
      await flushPromises()
      expect(slot().querySelectorAll('footer.wb-sticky-bar')).toHaveLength(1)
      expect(slot().textContent).toContain('Run Anima')

      ;(wrapper.vm as any).current = 'PageMoss'
      await flushPromises()
      expect(slot().querySelectorAll('footer.wb-sticky-bar')).toHaveLength(1)
      expect(slot().textContent).toContain('Run MOSS')
      expect(slot().textContent).not.toContain('Run Anima')

      ;(wrapper.vm as any).current = 'PageQwen'
      await flushPromises()
      expect(slot().querySelectorAll('footer.wb-sticky-bar')).toHaveLength(1)
      expect(slot().textContent).toContain('Run Qwen')
      expect(slot().textContent).not.toContain('Run MOSS')

      ;(wrapper.vm as any).current = 'PageAnima'
      await flushPromises()
      expect(slot().querySelectorAll('footer.wb-sticky-bar')).toHaveLength(1)
      expect(slot().textContent).toContain('Run Anima')
    } finally {
      wrapper.unmount()
    }
  })

  it.each([
    ['moss', MossPreprocessView, '/api/moss/t2i/preview', '/api/moss/t2i/run'],
    ['qwen', QwenPreprocessView, '/api/qwen/preview', '/api/qwen/run'],
  ] as const)(
    'supports size preview and non-mutating encode-text-only action on %s preprocess',
    async (_line, ViewComp, previewUrl, runUrl) => {
      const data = moss()
      vi.spyOn(api, 'get').mockResolvedValue({
        ...data,
        model_ready: true,
        model_dir_resolved: '/models/qwen',
        scan: { images: 4, pairs: 4, text_cached: 2, latents_cached: 4, stale_text: 0, duplicates: 0 },
        schemas: {
          ...data.schemas,
          cache: [
            { name: 'src', type: 'str', default: 'post_image_dataset/resized' },
            { name: 'out', type: 'str', default: 'post_image_dataset/cache' },
            { name: 'resolution', type: 'int', default: 1024 },
            { name: 'skip_latents', type: 'bool', default: false },
            { name: 'skip_text', type: 'bool', default: false },
            { name: 'overwrite', type: 'bool', default: false },
          ],
        },
        values: {
          ...data.values,
          cache: {
            src: 'post_image_dataset/resized',
            out: 'post_image_dataset/cache',
            resolution: 1024,
            skip_latents: false,
            skip_text: false,
            overwrite: false,
          },
        },
      })
      const post = vi.spyOn(api, 'post').mockImplementation(async url => {
        if (url === previewUrl) {
          return {
            ok: true,
            total_images: 1,
            buckets: { '1216x832': 1 },
            items: [{ name: 'a.png', rel_path: null, orig_w: 1500, orig_h: 1000, target_w: 1216, target_h: 832 }],
          }
        }
        return { ok: true, jobs: [{ job_id: 'job-text-1' }] }
      })
      vi.spyOn(useDaemonStore(), 'refresh').mockResolvedValue()
      vi.spyOn(useDaemonStore(), 'watchJobLogs').mockResolvedValue()

      const view = mount(ViewComp, { global: { stubs } })
      await flushPromises()
      expect(view.text()).toContain('Overwrite cache')

      // Trigger size preview right inside Image & Resolution group
      const previewBtn = view.findAll('button').find(b => b.text().includes('Preview sizes'))!
      expect(previewBtn).toBeTruthy()
      await previewBtn.trigger('click')
      await flushPromises()
      expect(post).toHaveBeenCalledWith(previewUrl, {
        source_dir: 'post_image_dataset/resized',
        resolution: 1024,
        limit: 24,
      })
      expect(view.text()).toContain('1216x832')
      expect(view.text()).toContain('1500×1000')

      // Trigger Encode text only without mutating saved skip_latents checkbox
      const encodeBtn = view.findAll('button').find(b => b.text().includes('Re-encode text cache'))!
      expect(encodeBtn).toBeTruthy()
      await encodeBtn.trigger('click')
      await flushPromises()
      const runCall = post.mock.calls.find(([url]) => url === runUrl)
      expect(runCall).toBeTruthy()
      expect((runCall![1] as any).action).toBe('cache')
      expect((runCall![1] as any).cache.skip_latents).toBe(true)
      expect((runCall![1] as any).cache.skip_text).toBe(false)
      // Saved snapshot still has skip_latents: false
      const saveCall = post.mock.calls.find(([url]) => url.endsWith('/save'))
      expect((saveCall![1] as any).cache.skip_latents).toBe(false)
      view.unmount()
    },
  )
})
