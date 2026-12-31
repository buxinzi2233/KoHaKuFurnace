import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'
import BrowseButton from '@/components/BrowseButton.vue'
import MossOutputs from '@/components/MossOutputs.vue'
import WorkbenchShell from '@/layouts/WorkbenchShell.vue'
import { router as workbench } from '@/router'
import { useAppStore } from '@/stores/app'
import PreprocessView from '@/views/PreprocessView.vue'

function mockViewport(width: number) {
  vi.stubGlobal('matchMedia', (query: string) => {
    const min = Number(query.match(/min-width:\s*(\d+)/)?.[1] ?? 0)
    const max = Number(query.match(/max-width:\s*(\d+)/)?.[1] ?? Infinity)
    return Object.assign(new EventTarget(), {
      media: query, matches: query.includes('width') && width >= min && width <= max,
    })
  })
}

async function mountTraining(width = 1440) {
  mockViewport(width)
  const router = createRouter({ history: createMemoryHistory(), routes: workbench.options.routes })
  vi.spyOn(api, 'get').mockImplementation(async url => {
    if (url === '/api/anima/variants') {
      return { recipes: [{ id: 'lora_standard', base_variant: 'lora', overrides: {} }] }
    }
    return {
      path: 'lora.toml', merged: { network_dim: 16, advanced_only: 55 },
      group_order: ['Architecture'], basic_groups: { Architecture: { network_dim: 16 } },
      advanced_groups: { Architecture: { advanced_only: 55 } },
    }
  })
  await router.push('/train')
  const view = mount(WorkbenchShell, { global: { plugins: [router] } })
  await flushPromises()
  return view
}

describe('Workbench layouts and editing', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    const app = useAppStore()
    app.mascotsEnabled = false
    app.lang = 'en'
  })
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it.each([375, 1440])('preserves the live editor and dirty state across console changes at %ipx', async width => {
    const view = await mountTraining(width)
    try {
      const field = view.get('.wb-field input')
      expect(field.attributes('aria-label')).toBeTruthy()
      await field.setValue('97')
      await view.get('.wb-console-toggle').trigger('click')
      await flushPromises()
      expect(view.find('.wb-console').exists()).toBe(true)
      expect(view.get('.wb-workspace').classes('console-only')).toBe(width === 375)
      await view.get('.wb-console-toggle').trigger('click')
      await flushPromises()
      expect(view.get('.wb-field input').element).toBe(field.element)
      expect((field.element as HTMLInputElement).value).toBe('97')
      expect(view.get('.wb-sticky-bar [role=status]').text()).toBe(useAppStore().t('train.unsaved'))
    } finally {
      view.unmount()
    }
  })

  it('provides every route in the phone drawer and keeps secondary actions reachable', async () => {
    const view = await mountTraining(375)
    try {
      await view.get('.wb-topbar [aria-haspopup=dialog]').trigger('click')
      expect(view.findAll('.wb-nav-drawer .kg-nav').map(a => a.attributes('href'))).toEqual([
        '/', '/curation', '/preprocess', '/train', '/test', '/easycontrol', '/merge', '/experimental',
        '/queue', '/tensorboard', '/models', '/kernels', '/guidebook', '/settings',
      ])
      await view.get('.wb-nav-drawer').trigger('cancel')
      await view.get('.wb-sticky-bar [aria-haspopup=dialog]').trigger('click')
      await view.get('dialog.kg-sheet .kg-i-add').trigger('click')
      await flushPromises()
      expect(view.find('.wb-sticky-bar dialog[open]').exists()).toBe(false)
      expect(view.findAll('dialog[open]')).toHaveLength(1)
      expect(view.get('dialog[open]').find('[name=not_before]').exists()).toBe(true)
    } finally {
      view.unmount()
    }
  })

  it('searches across parameter levels, restores the original group and supports keyboard tabs', async () => {
    const view = await mountTraining()
    try {
      const search = view.get('.wb-editor-toolbar input')
      await search.setValue('advanced_only')
      expect(view.get('.wb-field').text()).toContain('advanced_only')
      await search.setValue('no-such-field')
      expect(view.get('.kg-empty').text()).toContain(useAppStore().t('moss.noFields'))
      await view.get('.kg-empty button').trigger('click')
      expect(view.get('.wb-field').text()).toContain('network_dim')
      await view.get('.wb-editor-toolbar [role=tab]').trigger('keydown', { key: 'ArrowRight' })
      expect(view.get('details[open]').text()).toContain('advanced_only')
    } finally {
      view.unmount()
    }
  })

  it('keeps the same controls and independent live drafts when comparing training lines', async () => {
    const app = useAppStore()
    const router = createRouter({ history: createMemoryHistory(), routes: workbench.options.routes })
    const mock = {
      recipes: ['lora', 'selective', 'selfdistill'].map(key => ({ key, config: key + '.toml' })),
      schemas: {
        train: ['alpha', 'rank', 'algo', 'factor', 'down_init'].map(name => ({ name })),
        cache: [], test: [],
      },
      values: { train: { algo: 'lora', rank: 32, alpha: 16, factor: -1, down_init: 'kaiming' }, cache: {}, test: {} },
    }
    vi.spyOn(api, 'patch').mockResolvedValue({})
    vi.spyOn(api, 'post').mockResolvedValue({ patch: { algo: 'lora', rank: 32 } })
    vi.spyOn(api, 'get').mockImplementation(async url => {
      if (url === '/api/anima/variants') return {
        recipes: [
          { id: 'lora_standard', base_variant: 'lora', overrides: {} },
          { id: 'tlora', base_variant: 'tlora', overrides: {} },
        ],
      }
      if (url === '/api/moss/t2i/state') return mock
      return {
        path: 'method.toml', merged: { network_alpha: 16, network_dim: 32, optimizer_type: 'adamw' },
        group_order: ['Architecture'], basic_groups: { Architecture: { network_alpha: 16, network_dim: 32 } },
        advanced_groups: { Architecture: { optimizer_type: 'adamw' } },
      }
    })
    await router.push('/train')
    const view = mount(WorkbenchShell, { global: { plugins: [router] } })
    const swap = async (index: number) => {
      const previous = router.currentRoute.value.path
      await view.findAll('.wb-head-mode-switch button')[index].trigger('click')
      // Unlike the initial route, the counterpart may still be loading its dynamic import.
      await vi.waitFor(() => expect(router.currentRoute.value.path).not.toBe(previous))
      await flushPromises()
    }
    const shape = () => view.findAll(
      '.wb-methods .wb-picker .name, .wb-editor-toolbar .kg-tab, .wb-field-group h3, .wb-field label[for], .wb-sticky-bar button',
    ).map(el => el.text())
    try {
      await flushPromises()
      const anima = shape()
      expect(anima.slice(0, 2)).toEqual([app.t('editor.adapter'), app.t('editor.recipe')])
      expect(anima.slice(6, 8)).toEqual([app.fieldLabel('network_dim'), app.fieldLabel('network_alpha')])
      await view.get('.wb-field input').setValue('127')
      await view.get('input[type=search]').setValue('network_dim')
      await swap(1)
      expect(router.currentRoute.value.path).toBe('/moss/train')
      expect(shape()).toEqual(anima)
      await view.findAll('.wb-methods .wb-picker')[0].findAll('input')[1].trigger('change')
      expect(view.text()).toContain('factor')
      await swap(0)
      expect((view.get('.wb-field input').element as HTMLInputElement).value).toBe('127')
      expect((view.get('input[type=search]').element as HTMLInputElement).value).toBe('network_dim')
      await swap(1)
      expect((view.get('.wb-methods .wb-picker input:checked').element as HTMLInputElement).value).toBe('lokr')
      expect(view.find('.wb-sticky-bar .amber').exists()).toBe(true)
    } finally {
      view.unmount()
    }
  })

  it('validates nested preprocessing JSON before updating fields or saving the stage snapshot', async () => {
    const router = createRouter({ history: createMemoryHistory(), routes: workbench.options.routes })
    vi.spyOn(api, 'get').mockResolvedValue({
      knobs: [{ key: 'source_image_dir', kind: 'str' }, { key: 'preprocess_path_pattern', kind: 'str' }],
      values: { source_image_dir: 'images', preprocess_path_pattern: '*' },
      stages: [{ id: 'resize', fields: [{ dest: 'target_res', kind: 'list' }], defaults: { target_res: [1024] } }],
    })
    const post = vi.spyOn(api, 'post').mockResolvedValue({})
    const view = mount(PreprocessView, { global: { plugins: [router] } })
    try {
      await flushPromises()
      const tabs = view.findAll('.wb-editor-toolbar .kg-tab')
      await tabs[2].trigger('click')
      const code = view.get('.wb-source textarea')
      for (const patch of [{ typo: 1 }, { stages: { resize: { target_res: [] } } }, { values: { extra: 2 } }]) {
        await code.setValue(JSON.stringify(patch))
        expect(view.find('[role=alert]').exists()).toBe(true)
        expect(view.get('.wb-sticky-bar .main').attributes('disabled')).toBeDefined()
      }
      await code.setValue('{"stages":{"resize":{"target_res":[768]}}}')
      expect(view.find('[role=alert]').exists()).toBe(false)
      await tabs[0].trigger('click')
      expect(view.get('.wb-tiers [aria-pressed=true]').text()).toBe('768')
      await view.get('.wb-tiers [aria-pressed=true]').trigger('click')
      expect(view.get('.wb-tiers [aria-pressed=true]').text()).toBe('768')
      expect(post).not.toHaveBeenCalled()
      await view.get('.wb-sticky-bar .kg-i-save').trigger('click')
      expect(post).toHaveBeenCalledWith('/api/preprocess/save', {
        values: { source_image_dir: 'images', preprocess_path_pattern: '*' },
        stages: { resize: { target_res: [768], resize_crop_anchor: 'center' } },
      })
    } finally {
      view.unmount()
    }
  })

  it('passes disabled to the browse button without opening the picker', () => {
    const view = mount(BrowseButton, { props: { mode: 'dir', disabled: true } })
    expect(view.get('button').attributes('disabled')).toBeDefined()
    expect(view.find('dialog').exists()).toBe(false)
    view.unmount()
  })

  it('refreshes Anima file counts without replacing edits and rescans a new source after saving', async () => {
    let source = 'original'
    let count = 1
    vi.spyOn(api, 'get').mockImplementation(async () => ({
      source_dir: source, source_image_count: count++, cache_dir: 'cache',
      knobs: [{ key: 'source_image_dir' }, { key: 'path_scope' }],
      values: { source_image_dir: source, path_scope: 'default' },
    }))
    const save = vi.spyOn(api, 'post').mockImplementation(async (_, body) => {
      source = (body as { values: { source_image_dir: string } }).values.source_image_dir
      return {}
    })
    const router = createRouter({ history: createMemoryHistory(), routes: workbench.options.routes })
    const view = mount(PreprocessView, { global: { plugins: [router] } })
    try {
      await flushPromises()
      const [folder, scope] = view.findAll('.wb-field input')
      await scope.setValue('ink')
      await view.get('.wb-sticky-bar .quiet').trigger('click')
      await flushPromises()
      expect(view.get('.wb-counts dd').text()).toBe('2')
      expect((scope.element as HTMLInputElement).value).toBe('ink')
      expect(view.find('.wb-sticky-bar .amber').exists()).toBe(true)
      expect(save).not.toHaveBeenCalled()
      await folder.setValue('new-folder')
      expect(view.findAll('.wb-counts dd').map(d => d.text())).toEqual(['—', '—', '—', '—'])
      expect(view.get('.wb-sticky-bar .quiet').attributes('disabled')).toBeDefined()
      await view.get('.wb-sticky-bar .kg-i-save').trigger('click')
      await flushPromises()
      expect(source).toBe('new-folder')
      expect(view.get('.wb-counts dd').text()).toBe('3')
      expect(view.find('.wb-sticky-bar .amber').exists()).toBe(false)
    } finally {
      view.unmount()
    }
  })

  it('shows a paired MOSS reference and output in one preview, with output-only fallbacks', async () => {
    const view = mount(MossOutputs, { props: {
      title: 'Test', busy: false, runs: [{ name: 'run', images: [
        { ref: 'ref.webp', image: 'generated.png' }, { output: 'single.png' },
      ] }],
    } })
    const buttons = view.findAll('.wb-gallery button')
    await buttons[0].trigger('click')
    expect(view.findAll('dialog img').map(img => img.attributes('src'))).toEqual([
      '/api/media?path=ref.webp', '/api/media?path=generated.png',
    ])
    await view.get('dialog').trigger('cancel')
    await buttons[1].trigger('click')
    expect(view.findAll('dialog img')).toHaveLength(1)
    view.unmount()
  })

  it('keeps touch fields at reading size and prevents a scrollable dialog from shrinking its controls', () => {
    const css = readFileSync(resolve(__dirname, '../styles/workbench.css'), 'utf8')
    expect(css).toMatch(/@media \(pointer: coarse\)\s*{[^}]*font-size:\s*max\(16px, 1rem\)/)
    expect(css).toMatch(/\.kg-dialog > \.in\s*{[^}]*grid-auto-rows: max-content/)
  })
})
