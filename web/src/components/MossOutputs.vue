<script setup lang="ts">
import { ref } from 'vue'
import { mediaUrl } from '@/api/client'
import { useAppStore } from '@/stores/app'
import type { TestImage, TestRun } from '@/stores/linePipeline'
import DragonGirlCompanion from './DragonGirlCompanion.vue'
import KgDialog from './KgDialog.vue'

defineProps<{ title: string; runs: TestRun[]; busy: boolean; pageKey?: string; hideMascot?: boolean }>()
defineEmits<{ refresh: [] }>()
const app = useAppStore()
const preview = ref<TestImage>()

function sources(image: TestImage) {
  if (image.variants?.length) {
    return image.variants.map((v, i) => ({
      path: v.path,
      label: v.label || (v.multiplier != null ? `×${v.multiplier}` : `#${i + 1}`),
    }))
  }
  const refPath = image.ref || image.cond
  const output = image.image || image.output
  const items: { path: string; label: string }[] = []
  if (refPath) items.push({ path: refPath, label: image.ref_label || app.t('i2i.reference') })
  if (output) items.push({ path: output, label: image.output_label || app.t('i2i.result') })
  return items
}

function isPaired(image: TestImage) {
  return Boolean(image.ref || image.cond || (image.variants && image.variants.length > 1))
}

function primaryPath(image: TestImage) {
  return image.image || image.output || image.variants?.[0]?.path || ''
}
</script>

<template>
  <DragonGirlCompanion v-if="!runs.length && !hideMascot" :page-key="pageKey || 'test'" mood="empty" :size="96">
    <section class="kg-card kg-stack">
      <header>
        <h3>{{ title }}</h3>
        <button type="button" class="kg-btn quiet small kg-end flush-end" :disabled="busy" @click="$emit('refresh')">
          <i class="kg-i kg-i-renew" />{{ app.t('common.refresh') }}
        </button>
      </header>
      <div class="kg-empty small">
        <i class="kg-i kg-i-image" />
        <b>{{ app.t('moss.noOutputs') }}</b>
      </div>
    </section>
  </DragonGirlCompanion>

  <section v-else-if="!runs.length" class="kg-card kg-stack">
    <header>
      <h3>{{ title }}</h3>
      <button type="button" class="kg-btn quiet small kg-end flush-end" :disabled="busy" @click="$emit('refresh')">
        <i class="kg-i kg-i-renew" />{{ app.t('common.refresh') }}
      </button>
    </header>
    <div class="kg-empty small">
      <i class="kg-i kg-i-image" />
      <b>{{ app.t('moss.noOutputs') }}</b>
    </div>
  </section>

  <section v-else class="kg-card kg-stack">
    <header>
      <h3>{{ title }}</h3>
      <button type="button" class="kg-btn quiet small kg-end flush-end" :disabled="busy" @click="$emit('refresh')">
        <i class="kg-i kg-i-renew" />{{ app.t('common.refresh') }}
      </button>
    </header>
    <div v-for="run in runs" :key="run.name" class="kg-stack close">
      <div class="kg-parts kg-mono">
        <span>{{ run.name }}</span>
        <span>{{ run.images.length }}</span>
      </div>
      <div class="wb-gallery" :class="{ paired: run.images.some(isPaired) }">
        <button
          v-for="(image, index) in run.images"
          :key="index"
          type="button"
          class="wb-thumb"
          :disabled="!primaryPath(image)"
          @click="preview = image"
        >
          <span class="wb-comparison">
            <span v-for="item in sources(image)" :key="item.label + item.path">
              <img :src="mediaUrl(item.path)" :alt="item.label" loading="lazy" decoding="async" />
              <span v-if="isPaired(image)" class="kg-caption kg-mono">{{ item.label }}</span>
            </span>
          </span>
          <span class="kg-caption kg-clip">{{ image.caption || image.prompt || '#' + (index + 1) }}</span>
        </button>
      </div>
    </div>
  </section>

  <KgDialog
    v-if="preview"
    :open="!!preview"
    :wide="isPaired(preview) ? '72rem' : '52rem'"
    :title="primaryPath(preview).split('/').pop()"
    :aria-label="primaryPath(preview)"
    @close="preview = undefined"
  >
    <div class="wb-comparison">
      <figure v-for="item in sources(preview)" :key="item.label + item.path">
        <img class="wb-lightbox-img" :src="mediaUrl(item.path)" :alt="item.label" decoding="async" />
        <figcaption v-if="isPaired(preview)" class="kg-caption kg-mono">{{ item.label }}</figcaption>
      </figure>
    </div>
    <p v-if="preview.caption || preview.prompt">{{ preview.caption || preview.prompt }}</p>
  </KgDialog>
</template>

<style scoped>
.kg-stack.close { overflow-wrap: anywhere; }
.wb-gallery.paired { grid-template-columns: repeat(auto-fill, minmax(min(100%, 22rem), 1fr)); }
.wb-thumb { align-content: start; }
.wb-thumb img { object-fit: contain; }
.wb-comparison {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(0, 1fr);
  gap: var(--kg-space-2);
  text-align: center;
}
@media (max-width: 767px) {
  .wb-comparison:has(figure) { grid-auto-flow: row; }
}
</style>
