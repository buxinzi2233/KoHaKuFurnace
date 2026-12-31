<script setup lang="ts">
import { computed, ref } from 'vue'
import { useAppStore } from '@/stores/app'
import type { MetricPoint } from '@/stores/daemon'

const props = defineProps<{ points: Partial<MetricPoint>[] }>()
const app = useAppStore()
const showLr = ref(true)
const metrics = ['step', 'loss', 'lr', 'cmmd'] as const
type Metric = typeof metrics[number]
const numeric = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v)

function format(value: number | undefined) {
  if (!numeric(value)) return '—'
  return Number.isInteger(value) ? String(value) : String(Number(value.toPrecision(5)))
}

const chart = computed(() => {
  const points = props.points
  const first = points[0]?.step
  const last = points.at(-1)?.step
  const useSteps = numeric(first) && numeric(last) && last > first &&
    points.every((p, i) => numeric(p.step) && (!i || p.step >= points[i - 1].step!))
  function series(key: Metric) {
    const samples = points.flatMap((point, i) => {
      const value = point[key]
      if (!numeric(value)) return []
      const x = useSteps ? (point.step! - first) / (last - first) : i / Math.max(1, points.length - 1)
      return [{ x: (x * 600).toFixed(2), value }]
    })
    const values = samples.map(sample => sample.value)
    const min = Math.min(...values)
    const max = Math.max(...values)
    const stats = { key, min: format(min), max: format(max), latest: format(values.at(-1)) }
    if (samples.length < 2 || key === 'step' || key === 'cmmd') return { ...stats, line: '', area: '' }
    const line = samples.map(({ x, value }, i) => {
      const y = min === max ? 50 : 94 - 88 * (value - min) / (max - min)
      return (i ? 'L' : 'M') + x + ' ' + y.toFixed(2)
    }).join(' ')
    const area = line + ' L' + samples.at(-1)!.x + ' 100 L' + samples[0].x + ' 100 Z'
    return { ...stats, line, area }
  }
  return { step: series('step'), loss: series('loss'), lr: series('lr'), cmmd: series('cmmd') }
})
</script>

<template>
  <figure v-if="chart.loss.line || chart.lr.line" class="kg-chart">
    <figcaption>
      {{ app.t('metrics.title') }}
      <small>{{ app.t('metrics.scales') }}</small>
      <label v-if="chart.lr.line && chart.loss.line" class="kg-check kg-end">
        <input v-model="showLr" type="checkbox" role="switch" />{{ app.t('metrics.lr') }}
      </label>
    </figcaption>
    <div class="draw">
      <svg viewBox="0 0 600 100" height="100" preserveAspectRatio="none" role="img"
        :aria-label="app.t('metrics.title')">
        <line v-for="y in [0, 25, 50, 75]" :key="y" class="grid" x1="0" x2="600" :y1="y" :y2="y" />
        <line class="base" x1="0" x2="600" y1="100" y2="100" />
        <g v-if="chart.loss.line" class="t1">
          <path class="area" :d="chart.loss.area" />
          <path class="line" :d="chart.loss.line" vector-effect="non-scaling-stroke" />
        </g>
        <g v-if="chart.lr.line && (showLr || !chart.loss.line)" class="t2">
          <path class="line" :d="chart.lr.line" vector-effect="non-scaling-stroke" />
        </g>
      </svg>
    </div>
    <div class="kg-legend kg-num">
      <span v-for="key in metrics" :key="key" style="flex-wrap: wrap" :class="{ t1: key === 'loss', t2: key === 'lr' }">
        {{ app.t(key === 'step' ? 'train.step' : 'metrics.' + key) }}
        <b class="kg-mono">{{ chart[key].latest }}</b>
        <small class="kg-fact kg-mono">{{ app.t('metrics.range', undefined, { min: chart[key].min, max: chart[key].max }) }}</small>
      </span>
    </div>
  </figure>
  <div v-else class="kg-empty small">
    <i class="kg-i kg-i-activity" />
    <span>{{ app.t('metrics.empty') }}</span>
  </div>
</template>
