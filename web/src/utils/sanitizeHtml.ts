// Keep safe prose, tables, and whitelisted Kohaku Gems callout classes for guides and help.
const tags = new Set([
  'p', 'br', 'hr', 'div', 'span', 'strong', 'b', 'em', 'i', 's', 'del', 'u',
  'sup', 'sub', 'kbd', 'pre', 'code', 'blockquote', 'ul', 'ol', 'li',
  'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'table', 'thead', 'tbody', 'tfoot',
  'tr', 'th', 'td', 'a', 'img', 'details', 'summary', 'aside',
])

const safeClasses = new Set([
  'kg-note', 'waits', 'failed', 'done', 'words', 'kg-code', 'kg-i',
  'kg-i-warning-alt', 'kg-i-information', 'kg-i-error-outline', 'kg-i-checkmark',
])

function safeUrl(value: string, image: boolean) {
  if (image && /^data:image\/(?:png|gif|jpeg|webp|avif);base64,/i.test(value)) return true
  try {
    const { protocol } = new URL(value, 'https://localhost/')
    return protocol === 'https:' || protocol === 'http:' || (!image && protocol === 'mailto:')
  } catch {
    return false
  }
}

export function sanitizeHtml(raw: string): string {
  const doc = new DOMParser().parseFromString(raw, 'text/html')
  for (const el of doc.body.querySelectorAll('*')) {
    const tag = el.localName
    if (!tags.has(tag) || el.namespaceURI !== 'http://www.w3.org/1999/xhtml') {
      el.remove()
      continue
    }
    for (const { name, value } of Array.from(el.attributes)) {
      if (name === 'title' || (name === 'id' && /^sec-\d+$/.test(value))) continue
      if (name === 'class') {
        const kept = value.split(/\s+/).filter(token => safeClasses.has(token))
        if (kept.length) el.setAttribute('class', kept.join(' '))
        else el.removeAttribute('class')
        continue
      }
      if (tag === 'img' && (name === 'alt' || (name === 'src' && safeUrl(value, true)))) continue
      if (tag === 'a' && name === 'href' && safeUrl(value, false)) continue
      if (tag === 'a' && name === 'target' && value === '_blank') continue
      if (tag === 'ol' && name === 'start' && /^\d+$/.test(value)) continue
      el.removeAttribute(name)
    }
    if (el.getAttribute('target') === '_blank') el.setAttribute('rel', 'noopener noreferrer')
  }
  return doc.body.innerHTML
}
