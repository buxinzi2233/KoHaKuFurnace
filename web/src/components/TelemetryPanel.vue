<script setup lang="ts">
import { computed } from 'vue'
import { useAppStore, type GpuInfo } from '@/stores/app'

defineProps<{ compact?: boolean }>()
const app = useAppStore()
const stats = computed(() => app.telemetry)
const summary = computed(() => stats.value?.summary)
const bar = (pct: number) => ({ '--at': Math.min(100, Math.max(0, pct)) + '%' })
const severity = (pct: number) => pct > 95 ? 'full' : pct > 85 ? 'high' : ''

function readings(g: GpuInfo) {
  const limit = Number.isFinite(g.power_limit_w) ? ' / ' + g.power_limit_w : ''
  return [
    ['core', g.util_pct, '%'], ['controller', g.mem_util_pct, '%'],
    ['temp', g.temp_c, ' °C'], ['power', g.power_draw_w, limit + ' W'],
    ['clock', g.clock_gr_mhz, ' MHz'], ['fan', g.fan_pct, '%'],
  ].filter(([, n]) => Number.isFinite(n)).map(([key, n, unit]) => ({
    label: app.t('telemetry.' + key), value: String(n) + unit,
  }))
}

const meters = computed(() => {
  if (!stats.value) return []
  const { cpu, memory: m, disks } = stats.value
  const cores = [
    cpu.cores_physical != null && cpu.cores_physical + 'C',
    cpu.cores_logical != null && cpu.cores_logical + 'T',
  ].filter(Boolean).join(' / ')
  const cpuInfo = [cores, cpu.freq_mhz != null && Math.round(cpu.freq_mhz) + ' MHz'].filter(Boolean).join(', ')
  function capacity(used: number, total: number) {
    return used + ' / ' + total + ' GB'
  }
  const rows = [
    { label: 'CPU', detail: cpuInfo, pct: cpu.pct },
    { label: 'RAM', detail: capacity(m.used_gb, m.total_gb), pct: m.pct },
  ]
  if (m.swap_total_gb > 0) {
    rows.push({ label: 'Swap', detail: capacity(m.swap_used_gb, m.swap_total_gb), pct: m.swap_pct })
  }
  const volumes = disks.models.same_mount ? ['workspace'] as const : ['workspace', 'models'] as const
  return [
    ...rows.map(row => ({ ...row, path: '', percent: row.pct + '%', tone: severity(row.pct) })),
    ...volumes.map(key => {
      const disk = disks[key]
      const usedGb = Math.max(0, disk.total_gb - disk.free_gb)
      return {
        label: app.t('telemetry.' + key),
        path: disk.path,
        detail: usedGb.toFixed(1) + ' / ' + disk.total_gb.toFixed(1) + ' GB',
        percent: app.t('telemetry.diskDetail', undefined, {
          free: disk.free_gb.toFixed(1),
          pct: disk.used_pct.toFixed(1),
        }),
        pct: disk.used_pct,
        tone: { high: disk.low_space, full: disk.used_pct >= 95 },
      }
    }),
  ]
})
</script>

<template>
  <section v-if="stats" class="kg-group wb-telemetry" :aria-label="app.t('telemetry.title')">
    <header v-if="!compact"><h2 class="kg-label">{{ app.t('telemetry.title') }}</h2></header>
    <div class="kg-stack" :class="{ close: compact }">
      <div class="kg-cols" :style="{ '--kg-min': compact ? '18rem' : '22rem' }">
        <div v-for="gpu in stats.gpus" :key="gpu.index" class="kg-card kg-stack" :class="{ close: compact }">
          <div class="kg-row">
            <i class="kg-i kg-i-chip kg-sapphire" />
            <b class="kg-parts wb-gpu-name" :title="gpu.name">
              <span>GPU {{ gpu.index }}</span>
              <span>{{ gpu.name }}</span>
            </b>
          </div>
          <div v-if="Number.isFinite(gpu.vram_pct) || Number.isFinite(gpu.vram_used_gb)"
            class="kg-meter" :class="severity(gpu.vram_pct ?? 0)">
            <span>VRAM</span>
            <span class="kg-fact kg-mono kg-num">
              <template v-if="Number.isFinite(gpu.vram_used_gb) && Number.isFinite(gpu.vram_total_gb)">
                {{ gpu.vram_used_gb }} / {{ gpu.vram_total_gb }} GB
              </template>
              <template v-if="Number.isFinite(gpu.vram_pct)"> ({{ gpu.vram_pct }}%)</template>
            </span>
            <i v-if="Number.isFinite(gpu.vram_pct)" :style="bar(gpu.vram_pct!)" />
          </div>
          <dl class="wb-gpu-metrics">
            <div v-for="metric in readings(gpu)" :key="metric.label">
              <dt class="kg-caption">{{ metric.label }}</dt>
              <dd class="kg-mono kg-num">{{ metric.value }}</dd>
            </div>
          </dl>
        </div>
        <div class="kg-card kg-stack" :class="{ close: compact }">
          <div class="kg-row"><i class="kg-i kg-i-laptop kg-sapphire" /><b>{{ app.t('telemetry.host') }}</b></div>
          <div v-for="meter in meters" :key="meter.label" class="kg-meter" :class="meter.tone" :title="meter.path">
            <span>{{ meter.label }}</span>
            <span class="kg-fact kg-mono kg-num">{{ meter.detail }} ({{ meter.percent }})</span>
            <i :style="bar(meter.pct)" />
          </div>
        </div>
      </div>
      <dl v-if="!compact && summary" class="kg-card kg-cols readiness">
        <div>
          <dt class="kg-caption">{{ app.t('telemetry.images') }}</dt>
          <dd class="kg-mono kg-num">{{ summary.dataset_images }}</dd>
        </div>
        <div>
          <dt class="kg-caption">{{ app.t('telemetry.anima') }}</dt>
          <dd class="kg-mono kg-num">{{ summary.anima_latents }} / {{ summary.anima_te }} / {{ summary.anima_pe }}</dd>
          <dd class="kg-caption">Latent / TE / PE</dd>
        </div>
        <div>
          <dt class="kg-caption">{{ app.t('telemetry.cache') }}</dt>
          <dd class="kg-mono kg-num">{{ summary.moss_cached }} / {{ summary.qwen_cached ?? 0 }}</dd>
          <dd class="kg-caption">MOSS / Qwen</dd>
        </div>
        <div>
          <dt class="kg-caption">{{ app.t('telemetry.installed') }}</dt>
          <dd class="kg-mono kg-num">{{ summary.installed_assets }} / {{ summary.total_assets }}</dd>
        </div>
      </dl>
    </div>
  </section>
  <section v-else class="kg-group wb-telemetry" :aria-label="app.t('telemetry.title')" aria-busy="true">
    <header v-if="!compact"><h2 class="kg-label">{{ app.t('telemetry.title') }}</h2></header>
    <div class="kg-card kg-bones kg-stack">
      <span class="kg-bone" style="--w: 44%; --h: 0.95rem" />
      <span class="kg-bone" style="--w: 100%; --h: 0.45rem" />
      <span class="kg-bone" style="--w: 82%; --h: 0.8rem" />
      <span class="kg-bone" style="--w: 68%; --h: 0.8rem" />
    </div>
  </section>
</template>

<style scoped>
.readiness > div {
  display: grid;
  grid-row: span 3;
  grid-template-rows: subgrid;
  row-gap: var(--kg-space-1);
}
.wb-telemetry { container-type: inline-size; }
.wb-gpu-name { overflow-wrap: anywhere; }
.wb-gpu-metrics {
  display: flex;
  flex-wrap: wrap;
  gap: var(--kg-space-2) var(--kg-space-4);
}
.wb-gpu-metrics > div {
  flex: 1 1 6.5rem;
  min-width: 0;
}
.readiness {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  row-gap: var(--kg-space-1);
}
.readiness .kg-mono {
  font-weight: 600;
  font-size: var(--kg-fs-emphasis);
  overflow-wrap: anywhere;
}
.readiness > div:nth-child(n+3) { margin-top: var(--kg-space-2); }
@container (min-width: 31rem) {
  .readiness { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .readiness > div:nth-child(n+3) { margin-top: 0; }
}
.wb-telemetry .kg-meter {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
}
.wb-telemetry .kg-meter > i { flex-basis: 100%; }
.wb-telemetry .kg-fact { white-space: normal; }
.wb-telemetry dd { margin: 0; font-variant-numeric: tabular-nums; }
</style>
