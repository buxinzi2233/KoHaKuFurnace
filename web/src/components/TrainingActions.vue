<script setup lang="ts">
import { useAppStore } from '@/stores/app'
import FormActions from './FormActions.vue'

defineProps<{
  context: string
  dirty: boolean
  saving: boolean
  disabled: boolean
  running: boolean
  standalone?: boolean
  startLabel?: string
  notice?: string
}>()
defineEmits<{ save: []; enqueue: []; start: [chain: boolean] }>()
const app = useAppStore()
</script>

<template>
  <FormActions :dirty="dirty" :saving="saving" :disabled="disabled" :context="notice || context" @save="$emit('save')">
    <template v-if="!standalone" #secondary>
      <button type="button" class="kg-btn" :disabled="disabled" @click="$emit('enqueue')">
        <i class="kg-i kg-i-add" />{{ app.t('queue.pipelineAdd') }}
      </button>
      <button type="button" class="kg-btn" :disabled="disabled" @click="$emit('start', true)">
        <i class="kg-i kg-i-flow-stream" />{{ app.t('train.chain') }}
      </button>
    </template>
    <button type="button" class="kg-btn main" :aria-busy="running" :disabled="disabled" @click="$emit('start', false)">
      <i class="kg-i kg-i-play" />{{ startLabel || app.t('train.start') }}
    </button>
  </FormActions>
</template>
