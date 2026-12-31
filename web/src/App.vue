<script setup lang="ts">
import { onMounted, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { routeMode } from '@/utils/workbenchRoutes'
import WorkbenchShell from '@/layouts/WorkbenchShell.vue'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'

const app = useAppStore()
const daemon = useDaemonStore()

const route = useRoute()
// Settings can arrive after a deep link resolves. Keep the rail in sync on back/forward too.
watch([() => route.path, () => app.ready], ([path]) => {
  const mode = routeMode(path)
  if (mode) app.modelMode = mode
}, { immediate: true })

onMounted(async () => {
  await app.bootstrap()
  await daemon.refresh()
  daemon.connectEvents()
})

onUnmounted(() => {
  daemon.disconnectEvents()
})
</script>

<template>
  <WorkbenchShell />
</template>
