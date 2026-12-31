<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '@/api/client'
import { useAppStore } from '@/stores/app'
import { useDaemonStore } from '@/stores/daemon'
import DragonGirlCompanion from '@/components/DragonGirlCompanion.vue'
import FormActions from '@/components/FormActions.vue'
import InlineError from '@/components/InlineError.vue'
import PathInput from '@/components/PathInput.vue'

const app = useAppStore()
const daemon = useDaemonStore()

const mode = ref<'to_dit' | 'merge_loras' | 'extract_delta'>('to_dit')
const running = ref(false)
const error = ref('')
const adapters = ref<string[]>([])
const safetensors = ref<string[]>([])
const defaultDit = ref('models/diffusion_models/anima-base-v1.0.safetensors')
const defaultDitExists = ref(false)

// Mode 1: Bake to DiT
const ditPath = ref('')
const adapterPath = ref('')
const outDitPath = ref('output/merged_dit.safetensors')
const bakeDtype = ref('fp16')
const multiplier = ref(0.8)
const allowPartial = ref(false)
const inspectInfo = ref<any>(null)

// Mode 2: Merge LoRAs
const loraInputs = ref<Array<{ path: string; weight: number }>>([
  { path: '', weight: 0.7 },
  { path: '', weight: 0.7 },
])
const outMergedLora = ref('output/merged_lora.safetensors')
const mergeDtype = ref('bf16')
const normalize = ref('global')
const adaln = ref('average')
const analyze = ref(false)

// Mode 3: Extract Delta LoRA
const baseDit = ref('')
const tunedDit = ref('')
const outDeltaLora = ref('output/extracted_delta_lora.safetensors')
const deltaRank = ref(32)
const saveDtype = ref('bfloat16')
const includeAdaln = ref(false)
const includeFinal = ref(false)

function dtypeDisplay(option: string) {
  const key = option.toLowerCase()
  if (key === 'bf16' || key === 'bfloat16') return 'BF16'
  if (key === 'fp16' || key === 'float16') return 'FP16'
  if (key === 'fp32' || key === 'float32') return 'FP32'
  return option.toUpperCase()
}

async function scan() {
  error.value = ''
  try {
    const res = await api.get('/api/toolkits/merge/scan')
    adapters.value = res.adapter_dirs || []
    safetensors.value = res.safetensors || []
    defaultDit.value = res.default_dit
    defaultDitExists.value = Boolean(res.default_dit_exists)
    if (!ditPath.value) ditPath.value = defaultDit.value
    if (!baseDit.value) baseDit.value = defaultDit.value
    if (!adapterPath.value && adapters.value.length) adapterPath.value = adapters.value[0]
  } catch (err: any) {
    error.value = err.message
  }
}

async function inspectAdapter() {
  if (!adapterPath.value.trim()) return
  try {
    inspectInfo.value = await api.post('/api/toolkits/merge/inspect', {
      path: adapterPath.value.trim(),
    })
  } catch (err: any) {
    inspectInfo.value = { severity: 'unknown', verdict: err.message, details: [] }
  }
}

async function runMerge() {
  running.value = true
  error.value = ''
  try {
    let payload: any = { mode: mode.value }
    if (mode.value === 'to_dit') {
      payload = {
        mode: 'to_dit',
        dit: ditPath.value,
        adapter: adapterPath.value,
        output: outDitPath.value,
        dtype: bakeDtype.value,
        multiplier: multiplier.value,
        allow_partial: allowPartial.value,
      }
    } else if (mode.value === 'merge_loras') {
      payload = {
        mode: 'merge_loras',
        inputs: loraInputs.value.filter((i) => i.path.trim()),
        output: outMergedLora.value,
        dtype: mergeDtype.value,
        normalize: normalize.value,
        adaln: adaln.value,
        analyze: analyze.value,
      }
    } else {
      payload = {
        mode: 'extract_delta',
        base_dit: baseDit.value,
        tuned_dit: tunedDit.value,
        output: outDeltaLora.value,
        rank: deltaRank.value,
        save_dtype: saveDtype.value,
        include_adaln: includeAdaln.value,
        include_final: includeFinal.value,
      }
    }
    const res = await api.post('/api/toolkits/merge/run', payload)
    app.toast(app.t('queue.queued', undefined, { job: app.t('nav.merge'), id: res.job_id }), 'sage')
    await daemon.refresh()
    daemon.watchJobLogs(res.job_id)
    app.consoleOpen = true
  } catch (err: any) {
    error.value = err.message
  } finally {
    running.value = false
  }
}

onMounted(scan)
</script>

<template>
  <div class="kg-page narrow wb-merge">
    <InlineError :message="error" dismissible @dismiss="error = ''" />

    <DragonGirlCompanion page-key="merge" :size="88">
      <section class="kg-card flush wb-merge-card">
      <div class="kg-head fused wb-merge-head">
        <div class="kg-tabs on-card" role="tablist" :aria-label="app.t('merge.title')">
          <button type="button" class="kg-tab" role="tab" :aria-selected="mode === 'to_dit'" @click="mode = 'to_dit'">
            {{ app.t('merge.bake') }}
          </button>
          <button type="button" class="kg-tab" role="tab" :aria-selected="mode === 'merge_loras'" @click="mode = 'merge_loras'">
            {{ app.t('merge.loras') }}
          </button>
          <button type="button" class="kg-tab" role="tab" :aria-selected="mode === 'extract_delta'" @click="mode = 'extract_delta'">
            {{ app.t('merge.extract') }}
          </button>
        </div>
      </div>

      <div class="wb-merge-body">
        <datalist id="wb-adapters">
          <option v-for="a in adapters" :key="a" :value="a" />
          <option v-for="s in safetensors" :key="s" :value="s" />
        </datalist>

        <!-- Mode 1: Bake to DiT -->
        <div v-if="mode === 'to_dit'" class="kg-form two">
          <div class="kg-field all">
            <label for="merge-ditPath">{{ app.t('merge.checkpoint') }}</label>
            <PathInput id="merge-ditPath" v-model="ditPath" mode="file" :extensions="['safetensors']" />
            <span class="hint">
              {{ defaultDitExists ? app.t('merge.found') : app.t('merge.missing') }}
            </span>
          </div>

          <div class="kg-field all">
            <label for="merge-adapterPath">{{ app.t('merge.adapter') }}</label>
            <div class="kg-row">
              <div class="kg-grow">
                <PathInput
                  id="merge-adapterPath"
                  v-model="adapterPath"
                  list="wb-adapters"
                  mode="any"
                  :extensions="['safetensors']"
                />
              </div>
              <button type="button" class="kg-btn" @click="inspectAdapter">
                {{ app.t('merge.inspect') }}
              </button>
            </div>
          </div>

          <div v-if="inspectInfo" class="all">
            <div
              class="kg-note"
              :class="inspectInfo.severity === 'ok' ? 'done' : inspectInfo.severity === 'block' ? 'failed' : 'waits'"
            >
              <i class="kg-i" :class="inspectInfo.severity === 'ok' ? 'kg-i-checkmark-outline' : 'kg-i-warning-alt'" />
              <div class="words">
                <b>{{ inspectInfo.verdict }}</b>
                <div v-if="inspectInfo.details?.length" class="kg-parts kg-caption kg-mono">
                  <span v-for="detail in inspectInfo.details" :key="detail">{{ detail }}</span>
                </div>
              </div>
            </div>
          </div>

          <div class="kg-field">
            <label for="merge-multiplier">{{ app.t('merge.multiplier') }}</label>
            <input id="merge-multiplier" v-model.number="multiplier" type="number" step="0.05" class="kg-input mono" />
          </div>

          <div class="kg-field">
            <label for="merge-bakeDtype">{{ app.t('merge.dtype') }}</label>
            <select id="merge-bakeDtype" v-model="bakeDtype" class="kg-input">
              <option v-for="option in ['fp16', 'bf16', 'fp32']" :key="option" :value="option">
                {{ app.t('merge.precision', undefined, { dtype: dtypeDisplay(option) }) }}
              </option>
            </select>
          </div>

          <div class="kg-field all">
            <label for="merge-outDitPath">{{ app.t('merge.output') }}</label>
            <PathInput id="merge-outDitPath" v-model="outDitPath" mode="any" :extensions="['safetensors']" />
          </div>

          <div class="kg-field all">
            <label class="kg-check">
              <input v-model="allowPartial" type="checkbox" />
              <span>{{ app.t('merge.partial') }}</span>
            </label>
          </div>
        </div>

        <!-- Mode 2: Merge LoRAs -->
        <div v-else-if="mode === 'merge_loras'" class="kg-stack">
          <div v-for="(item, idx) in loraInputs" :key="idx" class="kg-row">
            <div class="kg-grow">
              <PathInput
                v-model="item.path"
                list="wb-adapters"
                mode="file"
                :extensions="['safetensors']"
                :aria-label="app.t('merge.path', undefined, { index: idx + 1 })"
                :placeholder="app.t('merge.path', undefined, { index: idx + 1 })"
              />
            </div>
            <input
              v-model.number="item.weight"
              :aria-label="app.t('merge.multiplier') + ' ' + (idx + 1)"
              type="number"
              step="0.05"
              class="kg-input mono wb-merge-weight"
            />
            <button
              v-if="loraInputs.length > 2"
              type="button"
              class="kg-btn icon quiet stop"
              :aria-label="app.t('common.remove') + ' ' + (idx + 1)"
              @click="loraInputs.splice(idx, 1)"
            >
              <i class="kg-i kg-i-close" />
            </button>
          </div>
          <div>
            <button
              type="button"
              class="kg-btn small"
              @click="loraInputs.push({ path: '', weight: 0.5 })"
            >
              <i class="kg-i kg-i-add" />
              {{ app.t('merge.add') }}
            </button>
          </div>

          <div class="kg-form two">
            <div class="kg-field all">
              <label for="merge-outMergedLora">{{ app.t('merge.outputLora') }}</label>
              <PathInput id="merge-outMergedLora" v-model="outMergedLora" mode="any" :extensions="['safetensors']" />
            </div>
            <div class="kg-field">
              <label for="merge-mergeDtype">{{ app.t('merge.dtype') }}</label>
              <select id="merge-mergeDtype" v-model="mergeDtype" class="kg-input">
                <option v-for="option in ['bf16', 'fp16', 'fp32']" :key="option" :value="option">
                  {{ app.t('merge.precision', undefined, { dtype: dtypeDisplay(option) }) }}
                </option>
              </select>
            </div>
            <div class="kg-field">
              <label for="merge-normalize">{{ app.t('merge.normalize') }}</label>
              <select id="merge-normalize" v-model="normalize" class="kg-input">
                <option v-for="option in ['global', 'per_module', 'off']" :key="option" :value="option">
                  {{ app.t('merge.' + option) }}
                </option>
              </select>
            </div>
            <div class="kg-field">
              <label for="merge-adaln">{{ app.t('merge.adaln') }}</label>
              <select id="merge-adaln" v-model="adaln" class="kg-input">
                <option v-for="option in ['average', 'sum']" :key="option" :value="option">
                  {{ app.t('merge.' + option) }}
                </option>
              </select>
            </div>
            <div class="kg-field all">
              <label class="kg-check">
                <input v-model="analyze" type="checkbox" />
                <span>{{ app.t('merge.analyze') }}</span>
              </label>
            </div>
          </div>
        </div>

        <!-- Mode 3: Extract Delta -->
        <div v-else class="kg-form two">
          <div class="kg-field all">
            <label for="merge-baseDit">{{ app.t('merge.base') }}</label>
            <PathInput id="merge-baseDit" v-model="baseDit" mode="file" :extensions="['safetensors']" />
          </div>
          <div class="kg-field all">
            <label for="merge-tunedDit">{{ app.t('merge.tuned') }}</label>
            <PathInput id="merge-tunedDit" v-model="tunedDit" list="wb-adapters" mode="file" :extensions="['safetensors']" />
          </div>
          <div class="kg-field all">
            <label for="merge-outDeltaLora">{{ app.t('merge.outputLora') }}</label>
            <PathInput id="merge-outDeltaLora" v-model="outDeltaLora" mode="any" :extensions="['safetensors']" />
          </div>
          <div class="kg-field">
            <label for="merge-deltaRank">{{ app.t('merge.rank') }}</label>
            <input id="merge-deltaRank" v-model.number="deltaRank" type="number" class="kg-input mono" />
          </div>
          <div class="kg-field">
            <label for="merge-saveDtype">{{ app.t('merge.saveDtype') }}</label>
            <select id="merge-saveDtype" v-model="saveDtype" class="kg-input">
              <option v-for="option in ['bfloat16', 'float16', 'float32']" :key="option" :value="option">
                {{ app.t('merge.precision', undefined, { dtype: dtypeDisplay(option) }) }}
              </option>
            </select>
          </div>
          <div class="kg-field all">
            <div class="kg-row wrap">
              <label class="kg-check">
                <input v-model="includeAdaln" type="checkbox" />
                <span>{{ app.t('merge.includeAdaln') }}</span>
              </label>
              <label class="kg-check">
                <input v-model="includeFinal" type="checkbox" />
                <span>{{ app.t('merge.includeFinal') }}</span>
              </label>
            </div>
          </div>
        </div>
      </div>
      </section>
    </DragonGirlCompanion>

    <FormActions hide-save :disabled="running">
      <template #leading>
        <button type="button" class="kg-btn quiet" :disabled="running" @click="scan">
          <i class="kg-i kg-i-renew" />
          {{ app.t('merge.rescan') }}
        </button>
      </template>
      <button type="button" class="kg-btn main" :disabled="running" :aria-busy="running" @click="runMerge">
        <i class="kg-i kg-i-play" />
        {{ app.t(mode === 'merge_loras' && analyze ? 'merge.runAnalysis' : 'merge.submit') }}
      </button>
    </FormActions>
  </div>
</template>

<style scoped>
.wb-merge-card { overflow: clip; }
.wb-merge-head { padding-inline: var(--kg-space-4); }
.wb-merge-body { padding: var(--kg-space-5); }
.wb-merge-weight { width: 6.5rem; flex: none; }
</style>
