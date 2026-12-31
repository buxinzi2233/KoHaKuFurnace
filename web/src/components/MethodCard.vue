<script setup lang="ts">
import { useAppStore } from '@/stores/app'

defineProps<{ title: string; path?: string; guide?: boolean }>()
defineEmits<{ explain: [] }>()
const app = useAppStore()
</script>

<template>
  <section class="kg-card kg-stack wb-methods">
    <header class="kg-row">
      <h2>{{ title }}</h2>
      <code v-if="path" class="kg-caption kg-clip" :title="path">{{ path }}</code>
      <div class="kg-acts kg-end">
        <slot name="actions" />
        <button v-if="guide" type="button" class="kg-btn quiet small flush-end" @click="$emit('explain')">
          <i class="kg-i kg-i-help" />{{ app.t('train.guide') }}
        </button>
      </div>
    </header>
    <div v-if="$slots.default" class="kg-form two"><slot /></div>
    <slot name="detail" />
  </section>
</template>

<style scoped>
header { flex-wrap: nowrap; }
header > h2 { flex: none; }
header > .kg-acts { flex: 0 0 auto; max-width: 75%; justify-content: flex-end; }
header > .kg-acts :deep(.kg-btn) { white-space: nowrap; }
.wb-methods > .kg-form:empty { display: none; }
header > code { flex: 0 1 auto; min-width: 0; }
@media (max-width: 767px) {
  header { flex-wrap: wrap; row-gap: var(--kg-space-1); }
  header > code { order: 3; flex: 1 0 100%; }
}
</style>
