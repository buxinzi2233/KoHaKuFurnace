import MarkdownIt from 'markdown-it'
import { sanitizeHtml } from './sanitizeHtml'

const md = new MarkdownIt({ html: false, linkify: true, typographer: true })
const diagramIds = ['anima-pipeline', 'moss-vs-anima', 'web-arch', 'queue-pipeline'] as const
export type DiagramId = typeof diagramIds[number]
export type Screenshot = { kind: 'image'; src: string; alt: string }
type Block =
  | Screenshot
  | { kind: 'diagram'; id: DiagramId }
  | { kind: 'code'; language: string; text: string }
  | { kind: 'callout'; tone: 'note' | 'tip' | 'warning'; html: string }
  | { kind: 'prose'; html: string }

export function parseGuide(source: string) {
  // MarkdownIt handles fences, nesting and escaping. Preserve fence labels separately
  // because the shared sanitizer deliberately discards all class attributes.
  const raw = new DOMParser().parseFromString(md.render(source), 'text/html')
  const labels = Array.from(raw.querySelectorAll('body > pre > code'), code =>
    code.className.replace(/^language-/, ''))
  const template = document.createElement('template')
  template.innerHTML = sanitizeHtml(raw.body.innerHTML)
  const root = template.content
  const toc = Array.from(root.querySelectorAll('h2,h3'), (heading, i) => {
    heading.id = 'sec-' + (i + 1)
    return { id: heading.id, text: heading.textContent, sub: heading.tagName === 'H3' }
  })
  for (const a of root.querySelectorAll('a[href^="/"]')) {
    const href = a.getAttribute('href')!
    if (!/^\/(?:[\\/]|guide\/)/.test(href)) a.className = 'wb-guide-jump'
  }
  for (const table of root.querySelectorAll('table')) {
    const wrap = document.createElement('div')
    wrap.className = 'kg-table-wrap'
    table.className = 'kg-table words'
    table.replaceWith(wrap)
    wrap.append(table)
  }

  const blocks: Block[] = []
  let prose = ''
  function flush() {
    if (prose) blocks.push({ kind: 'prose', html: prose })
    prose = ''
  }
  for (const el of root.children) {
    const code = el.querySelector(':scope > code')
    if (el.tagName === 'PRE' && code) {
      flush()
      const language = labels.shift() || ''
      const text = code.textContent || ''
      const id = language === 'diagram' && diagramIds.find(value => value === text.trim())
      if (id) {
        blocks.push({ kind: 'diagram', id })
      } else blocks.push({ kind: 'code', language, text })
      continue
    }
    const image = el.firstElementChild
    if (el.tagName === 'P' && el.childNodes.length === 1 && image instanceof HTMLImageElement) {
      const src = image.getAttribute('src') || ''
      if (/^\/guide\/[\w.-]+\.png$/.test(src)) {
        flush()
        blocks.push({ kind: 'image', src, alt: image.alt })
        continue
      }
    }
    if (el.tagName === 'BLOCKQUOTE') {
      const paragraph = el.firstElementChild
      const first = paragraph?.firstChild
      const marker = first?.textContent?.match(/^\[!(NOTE|TIP|WARNING)\](?:\s+|$)/)
      if (paragraph && first?.nodeType === Node.TEXT_NODE && marker) {
        flush()
        first.textContent = first.textContent!.slice(marker[0].length)
        if (!paragraph.textContent?.trim() && !paragraph.children.length) paragraph.remove()
        const tone = marker[1] === 'WARNING' ? 'warning' : marker[1] === 'TIP' ? 'tip' : 'note'
        blocks.push({ kind: 'callout', tone, html: el.innerHTML })
        continue
      }
    }
    prose += el.outerHTML
  }
  flush()
  return { toc, blocks }
}
