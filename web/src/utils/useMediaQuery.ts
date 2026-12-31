import { onScopeDispose, ref } from 'vue'

export function useMediaQuery(query: string) {
  const media = window.matchMedia?.(query)
  const matches = ref(Boolean(media?.matches))
  function sync() {
    matches.value = media.matches
  }
  media?.addEventListener?.('change', sync)
  onScopeDispose(() => media?.removeEventListener?.('change', sync))
  return matches
}
