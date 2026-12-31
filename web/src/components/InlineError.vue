<script setup lang="ts">
import { useAppStore } from '@/stores/app'

defineProps<{
  message?: string | null
  title?: string
  retryLabel?: string
  dismissible?: boolean
}>()

defineEmits<{
  retry: []
  dismiss: []
}>()

const app = useAppStore()
</script>

<template>
  <div v-if="message" class="kg-note failed" role="alert">
    <i class="kg-i kg-i-error-outline" aria-hidden="true" />
    <div class="words">
      <b v-if="title">{{ title }}</b>
      <p>{{ message }}</p>
    </div>
    <div v-if="retryLabel || dismissible" class="kg-acts">
      <button v-if="retryLabel" type="button" class="kg-btn small" @click="$emit('retry')">
        {{ retryLabel }}
      </button>
      <button
        v-if="dismissible"
        type="button"
        class="kg-btn icon quiet small flush-end"
        :aria-label="app.t('common.close')"
        @click="$emit('dismiss')"
      >
        <i class="kg-i kg-i-close" />
      </button>
    </div>
  </div>
</template>
