<script setup lang="ts">
import { useAppStore, type ModelMode } from '@/stores/app'

defineProps<{ line: ModelMode }>()
const time = defineModel<string>({ required: true })
const chain = defineModel<boolean>('chain', { required: true })
const app = useAppStore()
</script>

<template>
  <label class="kg-check">
    <input v-model="chain" type="checkbox" :name="line === 'anima' ? 'chain_preprocess' : 'chain_cache'" />
    <span>{{ app.t(line === 'anima' ? 'queue.pipelinePrep' : 'queue.pipelineCache') }}</span>
  </label>
  <label class="kg-field">
    <span>{{ app.t('queue.schedule') }}</span>
    <input v-model.trim="time" name="not_before" class="kg-input mono" placeholder="23:30  /  YYYY-MM-DD HH:MM" />
    <span class="hint">{{ app.t('queue.scheduleHint') }}</span>
  </label>
</template>
