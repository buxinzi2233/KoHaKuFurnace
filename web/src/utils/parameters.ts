export type EditorMode = 'basic' | 'advanced' | 'source'

export interface Parameter {
  key: string
  value: any
  advanced?: boolean
  stage?: string
  label?: string
  help?: string
  origin?: string
  fieldType?: string
  nullable?: boolean
  choices?: string[] | null
  choiceLabels?: Record<string, string>
  multiline?: boolean
  levels?: number[]
  isPreprocess?: boolean
  mono?: boolean
  disabled?: boolean
  browseMode?: 'dir' | 'file' | 'any' | false
}

export interface ParameterGroup {
  name: string
  title: string
  fields: Parameter[]
}

// The two trainers keep their own request keys. Share field positions and search vocabulary only.
const trainingKeys = [
  ['network_dim', 'rank'], ['network_alpha', 'alpha'],
  ['path_scope', 'cache'], ['output_name', 'output'],
  ['learning_rate', 'lr'], ['max_train_epochs', 'epochs'],
  ['save_every_n_epochs', 'save_every_epochs'], ['caption_dropout_rate', 'caption_dropout'],
  ['sample_every_n_epochs', 'sample_every_epochs'], ['sample_at_first'], ['sample_prompts'],
  ['gradient_checkpointing', 'grad_checkpointing'], ['int8'], ['blocks_to_swap'],
]
const positions = new Map(trainingKeys.flatMap((keys, index) => keys.map(key => [key, index] as const)))

// Place the shared training settings on the same rows even when a backend groups
// them differently. Model-specific switches stay searchable in Advanced.
const specialized = new Set([
  'down_init', 'lora_dtype', 'model', 'max_steps', 'warmup_ratio', 'grad_accum',
  'plain_caption_rate', 'sample_ratio', 'artists_shard', 'masked_loss', 'checkpointing_epochs',
  'use_shuffled_caption_variants', 'use_shuffled_caption_variants_only', 'use_valid', 'validation_split_num', 'sample_decode_inline',
])

export function trainingAdvanced(key: string, fallback = false) {
  if (positions.has(key)) return false
  return specialized.has(key) || fallback
}

export function orderTrainingFields<T extends { key: string }>(fields: T[]) {
  return fields.sort((a, b) => (positions.get(a.key) ?? Infinity) - (positions.get(b.key) ?? Infinity))
}

export function aliasesFor(key: string) {
  // The two file rows share a position but contain different types of paths.
  if (['path_scope', 'cache', 'output_name', 'output'].includes(key)) return []
  return trainingKeys[positions.get(key) ?? -1] ?? []
}

export function resolutionLevels(selected: number[]) {
  return [...new Set([512, 768, 896, 1024, 1280, 1536, ...selected])].sort((a, b) => a - b)
}
