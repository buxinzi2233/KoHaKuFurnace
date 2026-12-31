<script setup lang="ts">
import { computed } from 'vue'
import { mediaUrl } from '@/api/client'
import { useAppStore } from '@/stores/app'

export interface SizePreviewItem {
  name: string
  rel_path: string | null
  orig_w: number
  orig_h: number
  target_w: number
  target_h: number
  tier?: number
}

export interface SizePreviewResult {
  total_images: number
  buckets: Record<string, number>
  items: SizePreviewItem[]
}

const props = defineProps<{
  result: SizePreviewResult | null
  loading?: boolean
  showTier?: boolean
}>()

const app = useAppStore()

const maxBucketCount = computed(() => {
  if (!props.result) return 1
  const vals = Object.values(props.result.buckets)
  return Math.max(1, ...vals)
})
</script>

<template>
  <div v-if="result" class="wb-size-preview kg-in" :aria-busy="loading">
    <div v-if="result.total_images === 0" class="kg-empty small">
      <b>{{ app.t('prep.empty') }}</b>
      <span>{{ app.t('prep.place') }}</span>
    </div>
    <div v-else class="kg-stack">
      <div class="kg-bars">
        <template v-for="(cnt, bucket) in result.buckets" :key="bucket">
          <span class="kg-mono">{{ bucket }}</span>
          <i :style="{ '--at': `${Math.round((cnt / maxBucketCount) * 100)}%` }" />
          <b class="kg-mono">{{ cnt }}</b>
        </template>
      </div>

      <div class="kg-table-wrap">
        <table class="kg-table folds">
          <thead>
            <tr>
              <th>{{ app.t('prep.image') }}</th>
              <th class="num">{{ app.t('prep.original') }}</th>
              <th class="num">{{ app.t(showTier ? 'prep.bucket' : 'prep.targetSize') }}</th>
              <th v-if="showTier" class="num">{{ app.t('prep.tier') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="it in result.items" :key="it.name">
              <td class="name">
                <div class="kg-row">
                  <img
                    v-if="it.rel_path"
                    class="wb-preview-thumb"
                    :src="mediaUrl(it.rel_path)"
                    :alt="it.name"
                    width="32"
                    height="32"
                    loading="lazy"
                    decoding="async"
                  />
                  <span class="kg-mono kg-clip wb-preview-name">{{ it.name }}</span>
                </div>
              </td>
              <td class="num kg-mono">{{ it.orig_w }}×{{ it.orig_h }}</td>
              <td class="num kg-mono">{{ it.target_w }}×{{ it.target_h }}</td>
              <td v-if="showTier" class="num kg-mono">{{ it.tier }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.wb-preview-thumb {
  width: 32px;
  height: 32px;
  object-fit: cover;
  border-radius: 5px;
  background: var(--kg-code);
  flex: none;
}
.wb-preview-name {
  max-width: 18rem;
}
</style>
