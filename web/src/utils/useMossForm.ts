import { computed, ref, watch } from 'vue'
import { useAppStore } from '@/stores/app'
import { stages, type MossStage, type MossField } from './mossGroups'

type Schemas = Record<MossStage, MossField[]>
type Values = Record<MossStage, Record<string, any>>

export function useMossForm(initial: MossStage) {
  const app = useAppStore()
  const activeTab = ref(initial)
  const schemas = ref<Schemas>({ cache: [], train: [], test: [] })
  const values = ref<Values>({ cache: {}, train: {}, test: {} })
  const pendingJson = ref(false)
  const saved = ref<Partial<Record<MossStage, string>>>({})
  const changedStages = computed(() => stages.filter(stage =>
    saved.value[stage] !== undefined && saved.value[stage] !== JSON.stringify(values.value[stage])))
  const dirty = computed(() => pendingJson.value || changedStages.value.length > 0)
  function markSaved(snapshot: Values) {
    for (const stage of stages) saved.value[stage] = JSON.stringify(snapshot[stage])
  }
  const preset = computed(() => app.presetsByLine.moss.find(item => item.id === app.mossHardwarePreset))
  const presetLabel = computed(() => preset.value ? app.presetLabel(preset.value) : app.mossHardwarePreset)
  const presetDescription = computed(() => preset.value ? app.presetDescription(preset.value) : undefined)

  const presetValues = computed(() => preset.value?.values ?? {})
  function applyPreset() {
    const patch = presetValues.value
    for (const stage of stages) {
      for (const { name } of schemas.value[stage]) {
        if (Object.hasOwn(patch, name)) values.value[stage][name] = patch[name]
      }
    }
    // Train accepts stream/full. Generate accepts only on/off and cannot swap int8 blocks.
    if (patch.int8 && schemas.value.test.some(f => f.name === 'int8')) {
      const test = values.value.test
      test.int8 = patch.int8 === 'off' ? 'off' : 'on'
      if (test.int8 === 'on' && 'blocks_to_swap' in test) test.blocks_to_swap = 0
    }
  }

  function initialize(nextSchemas: Schemas, nextValues: Values) {
    schemas.value = nextSchemas
    values.value = nextValues
    applyPreset()
    markSaved(values.value)
  }

  watch([() => app.mossHardwarePreset, preset], ([id], [previous, previousPreset]) => {
    const initialPreset = !previousPreset && !dirty.value
    applyPreset()
    if (initialPreset && saved.value.train !== undefined) markSaved(values.value)
    if (id !== previous && preset.value) {
      app.toast(app.t('moss.presetApplied', undefined, { name: presetLabel.value }), 'sage')
    }
  })
  return { activeTab, schemas, values, presetLabel, presetDescription, initialize, applyPreset, pendingJson, presetValues, changedStages, dirty, markSaved }
}
