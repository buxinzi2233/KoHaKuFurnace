<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import InlineError from '@/components/InlineError.vue'

const app = useAppStore()
const daemon = useDaemonStore()

const loading = ref(true)
const status = ref<any>(null)
const updateInfo = ref<any>(null)
const checkingUpdate = ref(false)
const confirmInstall = ref(false)
const installing = ref(false)
const error = ref('')

async function probe() {
  loading.value = true
  error.value = ''
  try {
    status.value = await api.get('/api/kernels')
  } catch (err: any) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function checkUpdate() {
  checkingUpdate.value = true
  try {
    updateInfo.value = await api.get('/api/update/check')
  } catch (err: any) {
    error.value = err.message
  } finally {
    checkingUpdate.value = false
  }
}

async function installRecommended() {
  installing.value = true
  error.value = ''
  try {
    const res = await api.post('/api/kernels/install', {
      confirm: true,
      stack: status.value?.recommended_stack || '',
    })
    confirmInstall.value = false
    app.toast(app.t('queue.queued', undefined, { job: app.t('kernels.job'), id: res.job_id }), 'sage')
    await daemon.refresh()
    daemon.watchJobLogs(res.job_id)
    app.consoleOpen = true
  } catch (err: any) {
    error.value = err.message
  } finally {
    installing.value = false
  }
}

onMounted(() => {
  probe()
  checkUpdate()
})
</script>

<template>
  <div class="kg-page narrow wb-kernels">
    <InlineError :message="error" dismissible @dismiss="error = ''" />

    <DragonGirlCompanion page-key="kernels" :size="88">
      <section class="kg-card kg-stack">
      <header class="kg-row wrap">
        <span class="kg-label">{{ app.t('kernels.title') }}</span>
        <button type="button" class="kg-btn quiet small kg-end" @click="probe">
          <i class="kg-i kg-i-renew" />
          {{ app.t('kernels.probe') }}
        </button>
      </header>

      <div v-if="loading" class="kg-bones">
        <span class="kg-bone" style="--w: 45%; --h: 1rem" />
        <span class="kg-bone" style="--w: 80%; --h: 0.8rem" />
      </div>

      <template v-else-if="status">
        <div v-if="!status.has_torch" class="kg-note waits">
          <i class="kg-i kg-i-information" />
          <div class="words">
            <b>{{ app.t('kernels.light') }}</b>
            <div class="kg-caption">
              {{ app.t('kernels.recommended') }}: <code class="kg-code">{{ status.recommended_stack || 'default' }}</code>
              <p>{{ app.t('kernels.help') }}</p>
            </div>
          </div>
        </div>

        <dl class="kg-facts wb-kernel-facts">
          <dt>{{ app.t('kernels.platform') }}</dt>
          <dd class="kg-mono">{{ status.platform_tag }}</dd>
          <dt>{{ app.t('kernels.major') }}</dt>
          <dd class="kg-mono">{{ status.gpu_major ? `sm_${status.gpu_major}x` : '—' }}</dd>
          <dt>{{ app.t('kernels.saved') }}</dt>
          <dd class="kg-mono">{{ status.saved_stack || '—' }}</dd>
          <dt>{{ app.t('kernels.recommended') }}</dt>
          <dd class="kg-mono">{{ status.recommended_stack || '—' }}</dd>
        </dl>

        <div class="kg-table-wrap">
          <table class="kg-table folds wb-kernel-table">
            <thead>
              <tr>
                <th>{{ app.t('kernels.package') }}</th>
                <th class="num">{{ app.t('common.installed') }}</th>
                <th class="num">{{ app.t('kernels.expected') }}</th>
                <th>{{ app.t('common.status') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="k in status.kernels" :key="k.dist">
                <td class="name kg-mono">{{ k.dist }}</td>
                <td class="kg-mono num">
                  <span class="kg-only-phone kg-caption wb-phone-label">{{ app.t('common.installed') }}:</span>
                  {{ k.installed || '—' }}
                </td>
                <td class="kg-mono num">
                  <span class="kg-only-phone kg-caption wb-phone-label">{{ app.t('kernels.expected') }}:</span>
                  {{ k.expected || '—' }}
                </td>
                <td>
                  <span class="kg-badge" :class="k.current ? 'sage' : 'amber'">
                    {{ k.current ? app.t('kernels.current') : app.t('kernels.outdated') }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="kg-acts end">
          <button type="button" class="kg-btn main" @click="confirmInstall = true">
            <i class="kg-i kg-i-download" />
            {{ app.t('kernels.sync') }}
          </button>
        </div>
      </template>
      </section>
    </DragonGirlCompanion>

    <!-- Upstream Release Check -->
    <section class="kg-card kg-stack">
      <header class="kg-row wrap">
        <h3>{{ app.t('kernels.upstream') }}</h3>
        <button type="button" class="kg-btn quiet small kg-end" :aria-busy="checkingUpdate" @click="checkUpdate">
          <i class="kg-i kg-i-renew" />
          {{ app.t('kernels.check') }}
        </button>
      </header>
      <dl v-if="updateInfo" class="kg-facts">
        <dt>{{ app.t('kernels.commit') }}</dt>
        <dd class="kg-mono">{{ updateInfo.local_commit }}</dd>
        <dt>{{ app.t('kernels.latest') }}</dt>
        <dd class="kg-mono">
          <a v-if="updateInfo.url" class="kg-link" :href="updateInfo.url" target="_blank" rel="noopener">
            {{ updateInfo.latest_tag || updateInfo.latest_name }}
          </a>
          <span v-else class="kg-muted">{{ updateInfo.offline_note || '—' }}</span>
        </dd>
      </dl>
    </section>

    <ConfirmDialog
      :open="confirmInstall"
      :title="app.t('kernels.confirm')"
      :confirm-label="app.t('kernels.queue')"
      :cancel-label="app.t('common.cancel')"
      :busy="installing"
      @confirm="installRecommended"
      @cancel="confirmInstall = false"
    >
      <p class="kg-muted">
        <code class="kg-code">ANIMA_TORCH={{ status?.recommended_stack || 'default' }} tasks.py sync</code>
        {{ app.t('kernels.warning') }}
      </p>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.wb-phone-label { margin-inline-end: var(--kg-space-1); }
@media (min-width: 960px) {
  .wb-kernel-facts { grid-template-columns: repeat(2, fit-content(25%) minmax(0, 1fr)); }
}
@media (max-width: 767px) {
  .wb-kernel-table.folds tr { grid-template-columns: minmax(0, 1fr) auto; gap: var(--kg-space-1); }
  .wb-kernel-table.folds td { grid-column: 1 / -1; overflow-wrap: anywhere; text-align: start; }
  .wb-kernel-table.folds td:first-child { grid-area: 1 / 1; }
  .wb-kernel-table.folds td:last-child { grid-area: 1 / 2; }
}
</style>
