import { onScopeDispose, ref, watch, type ComputedRef } from 'vue'
import { api } from '@/api/client'
import type { SizePreviewResult } from '@/components/PreprocessPreview.vue'

/**
 * Shared debounced, race-safe size/bucket preview controller for Anima, MOSS, and Qwen preprocess views.
 */
export function useSizePreview(
  endpoint: string,
  params: ComputedRef<Record<string, unknown>>,
  onError?: (msg: string) => void,
) {
  const result = ref<SizePreviewResult | null>(null)
  const loading = ref(false)
  let seq = 0
  let timer: ReturnType<typeof setTimeout> | undefined

  async function run() {
    clearTimeout(timer)
    const request = ++seq
    loading.value = true
    onError?.('')
    try {
      const res = await api.post<SizePreviewResult>(endpoint, params.value)
      if (request === seq) result.value = res
    } catch (err: any) {
      if (request !== seq) return
      result.value = null
      onError?.(err?.message || 'Preview failed')
    } finally {
      if (request === seq) loading.value = false
    }
  }

  watch(params, (_, __, cleanup) => {
    if (!result.value && !loading.value) return
    seq++
    loading.value = true
    timer = setTimeout(run, 300)
    cleanup(() => clearTimeout(timer))
  })

  onScopeDispose(() => {
    clearTimeout(timer)
    seq++
  })

  return { result, loading, run }
}
