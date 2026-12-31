<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api/client'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import GuideDiagram from '@/components/GuideDiagram.vue'
import KgDialog from '@/components/KgDialog.vue'
import SearchInput from '@/components/SearchInput.vue'
import { useAppStore } from '@/stores/app'
import { routeMode } from '@/utils/workbenchRoutes'
import { parseGuide, type Screenshot } from '@/utils/guidebook'

const app = useAppStore()
const router = useRouter()
const books = ['quickstart', 'anima', 'moss', 'qwen', 'architecture'] as const
const docMode = computed({
  get: () => books.find(book => book === router.currentRoute.value.query.book) ?? 'quickstart',
  set: book => { void router.push({ path: '/guidebook', query: { book } }) },
})
const filter = ref('')
const expanded = ref(false)
const previous = computed(() => books[books.indexOf(docMode.value) - 1])
const next = computed(() => books[books.indexOf(docMode.value) + 1])
const contents = ref<HTMLElement>()
const article = ref<HTMLElement>()
const markdown = ref('')
const docPath = ref('')
const loading = ref(true)
const guide = computed(() => parseGuide(markdown.value))
const headings = computed(() => {
  const query = filter.value.trim().toLowerCase()
  return guide.value.toc.filter(item => item.text.toLowerCase().includes(query))
})
const active = ref('')
const photo = ref<Screenshot>()
const naturalSize = ref(false)
const copied = ref<number>()
const icons = { note: 'kg-i-information', tip: 'kg-i-idea', warning: 'kg-i-warning-alt' }
let timer: ReturnType<typeof setTimeout>
let scroll: HTMLElement | null = null
let resize: ResizeObserver | undefined

// The console splitter can shrink the reader without resizing the window.
watch([active, headings, expanded], () => {
  const nav = contents.value
  const link = nav?.querySelector<HTMLElement>('.is-active')
  if (!nav || !link) return
  if (link.offsetTop < nav.scrollTop) nav.scrollTop = link.offsetTop
  else if (link.offsetTop + link.offsetHeight > nav.scrollTop + nav.clientHeight) {
    nav.scrollTop = link.offsetTop + link.offsetHeight - nav.clientHeight
  }
}, { flush: 'post' })

function trackHeading() {
  if (!scroll || !article.value || loading.value) return
  const top = scroll.getBoundingClientRect().top + 32
  const bottom = scroll.clientHeight > 0 && scroll.scrollTop + scroll.clientHeight >= scroll.scrollHeight - 1
  let current = guide.value.toc[0]?.id
  for (const h of article.value.querySelectorAll('h2[id],h3[id]')) {
    if (!bottom && h.getBoundingClientRect().top > top) break
    current = h.id
  }
  active.value = current
}

async function jump(id: string) {
  const heading = article.value?.querySelector<HTMLElement>('#' + id)
  if (!scroll || !heading) return
  expanded.value = false
  await nextTick()
  if (!scroll) return
  heading.tabIndex = -1
  heading.focus({ preventScroll: true })
  const top = scroll.scrollTop + heading.getBoundingClientRect().top - scroll.getBoundingClientRect().top - 20
  const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  scroll.scrollTo({ top, behavior: reduce ? 'auto' : 'smooth' })
}

function follow(event: MouseEvent) {
  if (event.button || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return
  const href = (event.target as Element).closest('a.wb-guide-jump')?.getAttribute('href')
  if (!href) return
  event.preventDefault()
  const mode = routeMode(href.split(/[?#]/)[0])
  if (mode) void app.setModelMode(mode)
  void router.push(href)
}

async function copy(text: string, index: number) {
  try {
    await navigator.clipboard.writeText(text)
    clearTimeout(timer)
    copied.value = index
    timer = setTimeout(() => { copied.value = undefined }, 2000)
  } catch {
    app.toast(app.t('guide.copyError'), 'amber')
  }
}

onMounted(() => {
  scroll = article.value?.closest('.wb-scroll') ?? null
  scroll?.addEventListener('scroll', trackHeading, { passive: true })
  if (scroll && typeof ResizeObserver !== 'undefined') {
    resize = new ResizeObserver(([entry]) => {
      contents.value?.parentElement?.style.setProperty('--reader-height', entry.contentRect.height + 'px')
      trackHeading()
    })
    resize.observe(scroll)
  }
  watch([docMode, () => app.lang], async ([mode, lang], _, cleanup) => {
    let stale = false
    cleanup(() => { stale = true })
    filter.value = ''
    expanded.value = false
    loading.value = true
    photo.value = undefined
    copied.value = undefined
    markdown.value = docPath.value = active.value = ''
    if (scroll) scroll.scrollTop = 0
    try {
      const res = await api.get(`/api/guidebook?mode=${mode}&lang=${lang}`)
      if (stale) return
      markdown.value = res.markdown
      docPath.value = res.path
    } catch {
      if (stale) return
      markdown.value = '# ' + app.t('state.error')
    }
    loading.value = false
    active.value = guide.value.toc[0]?.id
    await nextTick()
    trackHeading()
  }, { immediate: true })
})
onBeforeUnmount(() => {
  clearTimeout(timer)
  scroll?.removeEventListener('scroll', trackHeading)
  resize?.disconnect()
})
</script>

<template>
  <div class="kg-read wb-guide">
    <nav :aria-label="app.t('guide.toc')">
      <header class="wb-guide-shelf">
        <div class="kg-seg wide wb-guide-books" role="group" :aria-label="app.t('nav.guide')">
          <button
            v-for="book in books"
            :key="book"
            type="button"
            :aria-pressed="docMode === book"
            @click="docMode = book"
          >
            {{ app.t('guide.book.' + book) }}
          </button>
        </div>
        <button type="button" class="kg-btn quiet wb-guide-mobile" :aria-expanded="expanded"
          aria-controls="guide-headings" @click="expanded = !expanded">
          <i class="kg-i kg-i-list" />{{ app.t('guide.toc') }}
        </button>
      </header>
      <div class="wb-guide-search" :class="{ expanded }">
        <SearchInput
          v-model="filter"
          :placeholder="app.t('guide.tocFilter')"
          :aria-label="app.t('guide.tocFilter')"
          aria-controls="guide-headings"
          @enter="headings.length && jump(headings[0].id)"
        />
      </div>
      <div id="guide-headings" ref="contents" class="wb-guide-contents" :class="{ expanded }">
        <span v-if="filter && !headings.length" class="kg-caption" role="status">{{ app.t('guide.noHeadings') }}</span>
        <a v-for="item in headings" :key="item.id" class="kg-toc"
          :class="{ 'is-active': active === item.id, sub: item.sub }"
          :aria-current="active === item.id ? 'location' : undefined"
          :href="'#' + item.id" @click.prevent="jump(item.id)">{{ item.text }}</a>
      </div>
    </nav>

    <article ref="article" class="kg-prose" :aria-busy="loading" @click="follow">
      <DragonGirlCompanion v-if="docPath" page-key="guidebook" :size="84">
        <header class="kg-card kg-row kg-caption wb-guide-docbar">
          <i class="kg-i kg-i-document" />
          <span class="kg-mono">{{ docPath }}</span>
        </header>
      </DragonGirlCompanion>
      <div v-if="loading" class="kg-bones">
        <span class="kg-bone" style="--w: 50%; --h: 1.5rem" />
        <span class="kg-bone" style="--w: 95%; --h: 0.9rem" />
      </div>
      <template v-for="(block, i) in guide.blocks" :key="i">
        <GuideDiagram v-if="block.kind === 'diagram'" :id="block.id" :lang="app.lang" />
        <figure v-else-if="block.kind === 'image'" class="wb-guide-fig" @click="photo = block; naturalSize = false">
          <button type="button" :aria-label="`${app.t('guide.zoom')}: ${block.alt}`">
            <img :src="block.src" :alt="block.alt" loading="lazy" decoding="async" />
            <span aria-hidden="true"><i class="kg-i kg-i-zoom-in" /></span>
          </button>
          <figcaption>{{ block.alt }}</figcaption>
        </figure>
        <div v-else-if="block.kind === 'code'" class="kg-pre">
          <header>
            {{ block.language || app.t('guide.code') }}
            <button type="button" class="kg-btn small quiet kg-end" aria-live="polite" @click="copy(block.text, i)">
              <i class="kg-i" :class="copied === i ? 'kg-i-checkmark' : 'kg-i-copy'" />
              {{ app.t(copied === i ? 'guide.copied' : 'guide.copy') }}
            </button>
          </header>
          <pre><code>{{ block.text }}</code></pre>
        </div>
        <aside v-else-if="block.kind === 'callout'" class="kg-note"
          :class="{ waits: block.tone === 'warning', done: block.tone === 'tip' }">
          <i class="kg-i" :class="icons[block.tone]" aria-hidden="true" />
          <div class="words">
            <b>{{ app.t('guide.' + block.tone) }}</b>
            <div v-html="block.html" />
          </div>
        </aside>
        <div v-else class="kg-prose" v-html="block.html" />
      </template>
      <footer v-if="!loading" class="wb-guide-footer">
        <button v-if="previous" type="button" class="kg-btn quiet" @click="docMode = previous">
          <i class="kg-i kg-i-arrow-left" />{{ app.t('guide.prev') }}: {{ app.t('guide.book.' + previous) }}
        </button>
        <button v-if="next" type="button" class="kg-btn quiet kg-end" @click="docMode = next">
          {{ app.t('guide.next') }}: {{ app.t('guide.book.' + next) }}<i class="kg-i kg-i-arrow-right" />
        </button>
      </footer>
    </article>

    <KgDialog :open="!!photo" :title="photo?.alt" class="wb-guide-lightbox" wide="1322px" @close="photo = undefined">
      <button v-if="photo" type="button" :aria-label="app.t('guide.zoom')" :aria-pressed="naturalSize"
        @click="naturalSize = !naturalSize">
        <img :src="photo.src" :alt="photo.alt" decoding="async" />
      </button>
    </KgDialog>
  </div>
</template>

<style>
/* Reading column and contents share the workbench scroller. */
.wb-guide {
  column-gap: var(--kg-space-7);
}
.wb-guide > article {
  width: 100%;
  max-width: var(--kg-measure);
  min-width: 0;
  margin-inline: auto;
  overflow-wrap: anywhere;
}
.wb-guide .kg-seg.wb-guide-books {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  width: 100%;
  min-width: 0;
}
.wb-guide .kg-seg.wb-guide-books > button {
  min-width: 0;
  padding-inline: var(--kg-space-2);
  overflow: hidden;
  text-overflow: ellipsis;
}
.wb-guide .kg-seg.wb-guide-books > button:first-child {
  grid-column: 1 / -1;
}
.wb-guide-docbar {
  padding: var(--kg-space-2) var(--kg-space-4);
}
.wb-guide > nav, .wb-guide-shelf {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
}
.wb-guide-contents { position: relative; overflow-y: auto; }
@media (max-width: 999.98px) {
  .wb-guide > nav > :is(.wb-guide-search, .wb-guide-contents):not(.expanded) { display: none; }
  .wb-guide-contents { max-height: 35dvh; }
  .wb-guide > .kg-prose > h1:first-of-type { font-size: var(--kg-fs-h2); }
  .wb-guide-mobile { justify-self: start; }
  .wb-guide .kg-seg.wb-guide-books { grid-template-columns: repeat(5, minmax(0, 1fr)); }
  .wb-guide .kg-seg.wb-guide-books > button:first-child { grid-column: auto; }
  .wb-guide .kg-prose .kg-table :is(th, td) {
    min-width: 5em;
    padding: var(--kg-space-2);
    font-size: var(--kg-fs-body);
    overflow-wrap: anywhere;
    white-space: normal;
  }
}
@media (max-width: 479.98px) {
  .wb-guide .kg-seg.wb-guide-books { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .wb-guide .kg-seg.wb-guide-books > button:first-child { grid-column: 1 / -1; }
}
@media (min-width: 1000px) {
  .wb-guide { grid-template-columns: 16rem minmax(0, 1fr); }
  .wb-guide .wb-guide-mobile { display: none; }
  .wb-guide > nav {
    max-height: calc(var(--reader-height, 90dvh) - 48px);
    grid-template-rows: auto auto minmax(4rem, 1fr);
    overflow-y: auto;
  }
}
.wb-guide .kg-toc { display: block; padding: 7px 10px; overflow-wrap: anywhere; }
.wb-guide .kg-toc.sub { padding-inline-start: 24px; font-size: var(--kg-fs-caption); }
.wb-guide .kg-toc.is-active {
  border-color: var(--kg-mark-iolite);
  background: var(--kg-wash-iolite);
  color: var(--kg-ink-iolite);
}
.wb-guide .kg-prose > :is(h1,h2,h3) { line-height: 1.35; text-wrap: balance; }
.wb-guide .kg-prose > h1 { font-size: var(--kg-fs-h1); margin-top: var(--kg-space-3); }
.wb-guide .kg-prose > h2 { border-top: 1px solid var(--kg-line); padding-top: 1em; margin-top: 1.6em; }
.wb-guide .kg-prose > h3 { margin-top: 1.3em; }
.wb-guide .kg-prose li + li { margin-top: 0.5em; }
.wb-guide :is(.kg-table-wrap, .kg-pre, .kg-note) { margin-block: 1.25em; }
.wb-guide .kg-table td { min-width: 8em; vertical-align: top; }
.wb-guide .kg-table code { white-space: normal; }
.wb-guide .kg-note .words p + p { margin-top: 0.5em; }
.wb-guide .kg-pre header { padding-block: 4px; }
.wb-guide-jump {
  font-weight: 500;
  color: var(--kg-ink-iolite);
  text-decoration: underline;
  text-underline-offset: 0.2em;
}
.wb-guide-jump:hover { background: var(--kg-wash-iolite); }
.wb-guide-fig, .wb-guide-diagram {
  background: var(--kg-card);
  border: 1px solid var(--kg-line);
  border-radius: var(--kg-radius-control);
  overflow: hidden;
  margin: 1.5em 0;
}
.wb-guide figcaption {
  border-top: 1px solid var(--kg-line);
  padding: 10px 14px;
  color: var(--kg-text-2);
  font-size: var(--kg-fs-body);
  line-height: 1.5;
}
.wb-guide-fig, .wb-guide-fig button { cursor: zoom-in; }
.wb-guide-fig button { position: relative; display: block; width: 100%; padding: 0; outline-offset: -4px; }
.wb-guide-fig:is(:hover,:focus-within) { border-color: var(--kg-mark-iolite); }
.wb-guide-fig img { display: block; width: 100%; aspect-ratio: auto 16 / 10; }
.wb-guide-fig button > span {
  display: grid;
  position: absolute;
  right: 12px;
  bottom: 12px;
  color: var(--kg-ink-iolite);
  background-color: var(--kg-card);
  border-radius: var(--kg-radius-control);
  padding: 8px;
  box-sizing: content-box;
}
.wb-guide-lightbox > .in { padding-block: 14px 20px; overflow: auto; }
.wb-guide-lightbox .in > button {
  width: max-content;
  max-width: 100%;
  margin-inline: auto;
  cursor: zoom-in;
}
.wb-guide-lightbox img { display: block; max-height: calc(100dvh - 10rem); object-fit: contain; }
.wb-guide-lightbox .in > button[aria-pressed="true"] { max-width: none; cursor: zoom-out; }
.wb-guide-lightbox [aria-pressed="true"] img { max-height: none; }
.wb-guide-footer {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 2.5em;
  padding-top: 1em;
  border-top: 1px solid var(--kg-line-strong);
}
</style>
