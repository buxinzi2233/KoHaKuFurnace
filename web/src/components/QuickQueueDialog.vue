<script setup lang="ts">
import { ref } from 'vue'
import { useAppStore, type ModelMode } from '@/stores/app'
import KgDialog from './KgDialog.vue'
import QueueSchedule from './QueueSchedule.vue'

defineProps<{ line: ModelMode; busy: boolean }>()
const emit = defineEmits<{ close: []; submit: [chain: boolean, time: string | null] }>()
const app = useAppStore()
const chain = ref(true)
const time = ref('')
</script>

<template>
  <KgDialog :open="true" :title="app.t('queue.pipelineAdd')" @close="!busy && emit('close')">
    <QueueSchedule v-model="time" v-model:chain="chain" :line="line" />
    <template #footer>
      <div class="kg-acts end stack" style="width: 100%">
        <button type="button" class="kg-btn" :disabled="busy" @click="emit('close')">{{ app.t('common.cancel') }}</button>
        <button type="button" class="kg-btn main" :disabled="busy" :aria-busy="busy" @click="emit('submit', chain, time || null)">
          <i class="kg-i kg-i-add" />{{ app.t('queue.pipelineAdd') }}
        </button>
      </div>
    </template>
  </KgDialog>
</template>
