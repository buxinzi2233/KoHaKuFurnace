<script setup lang="ts">
import { ref } from 'vue'
import { useAppStore } from '@/stores/app'
import { useDaemonStore, type JobRecord } from '@/stores/daemon'

defineProps<{ job: JobRecord; compact?: boolean }>()
const emit = defineEmits<{ error: [message: string] }>()
const app = useAppStore()
const daemon = useDaemonStore()
const busy = ref(false)

async function run(action: Promise<void>) {
  busy.value = true
  try {
    await action
  } catch (err) {
    const msg = err instanceof Error ? err.message : app.t('state.failed')
    emit('error', msg)
    app.shellError = msg
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <template v-if="job.state === 'running'">
    <button type="button" class="kg-btn small" :disabled="busy" @click="run(daemon.pauseJob(job.id, false))">
      <i class="kg-i kg-i-pause" />{{ app.t('queue.pauseJob') }}
    </button>
    <button
      v-if="!compact && job.kind === 'train'"
      type="button"
      class="kg-btn small"
      :disabled="busy"
      @click="run(daemon.pauseJob(job.id, true))"
    >
      {{ app.t('queue.freeVram') }}
    </button>
  </template>
  <button
    v-else-if="job.state === 'paused'"
    type="button"
    class="kg-btn small"
    :disabled="busy"
    @click="run(daemon.resumeJob(job.id))"
  >
    <i class="kg-i kg-i-play" />{{ app.t('queue.resumeJob') }}
  </button>
  <button
    v-if="['running', 'queued', 'paused'].includes(job.state)"
    type="button"
    class="kg-btn stop small"
    :disabled="busy"
    @click="run(daemon.stopJob(job.id))"
  >
    {{ app.t('common.stop') }}
  </button>
</template>
