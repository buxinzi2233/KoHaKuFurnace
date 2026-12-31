import { onBeforeUnmount, onMounted, ref, type Ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { routeStage } from './workbenchRoutes'

const KEEP_ALIVE_STAGES = new Set(['preprocess', 'train', 'test', 'paired'])

interface PendingLeave {
  resolve: (allow: boolean) => void
}

// Single global prompt hosted by WorkbenchShell so every editable view gets an
// identical Kohaku Gems ConfirmDialog without duplicating modal boilerplate.
export const pendingRouteLeave = ref<PendingLeave | null>(null)

export function answerRouteLeave(discard: boolean) {
  const current = pendingRouteLeave.value
  pendingRouteLeave.value = null
  current?.resolve(discard)
}

export function requestLeaveConfirmation(): Promise<boolean> {
  if (pendingRouteLeave.value) {
    pendingRouteLeave.value.resolve(false)
    pendingRouteLeave.value = null
  }
  return new Promise<boolean>(resolve => {
    pendingRouteLeave.value = { resolve }
  })
}

export function useUnsavedGuard(
  dirty: Ref<boolean>,
  options?: { onDiscard?: () => void },
) {
  function onBeforeUnload(ev: BeforeUnloadEvent) {
    if (!dirty.value) return
    ev.preventDefault()
    ev.returnValue = ''
  }

  onMounted(() => {
    window.addEventListener('beforeunload', onBeforeUnload)
  })
  onBeforeUnmount(() => {
    window.removeEventListener('beforeunload', onBeforeUnload)
  })

  onBeforeRouteLeave(async (to, from) => {
    if (!dirty.value) return true
    // Same-stage line switches (e.g. /train <-> /moss/train <-> /qwen/train) are preserved
    // in WorkbenchShell's <KeepAlive>, so drafts stay intact without losing user edits.
    const fromStage = routeStage(from.path)
    if (fromStage && KEEP_ALIVE_STAGES.has(fromStage) && routeStage(to.path) === fromStage) {
      return true
    }
    const ok = await requestLeaveConfirmation()
    if (ok) options?.onDiscard?.()
    return ok
  })
}
