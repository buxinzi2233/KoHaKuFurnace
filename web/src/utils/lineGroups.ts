export const stages = ['cache', 'train', 'test'] as const
export type LineStage = typeof stages[number]
export type MossStage = LineStage

export interface LineField {
  name: string
  type: string
  default?: unknown
  nullable?: boolean
  help?: string
  choices?: string[] | null
  advanced?: boolean
  multiline?: boolean
}
export type MossField = LineField

// Curated unified field ordering shared by MOSS-Image, Qwen-Image-2.1, and Anima Test
// so identical concepts always land in the exact same group and row across all three lines.
const groups: Record<LineStage, Record<string, string>> = {
  cache: {
    files: 'src cache out out_dir model_dir resized staging pairs train_json manga_dir data_dir source_image_dir resized_image_dir holdout_json',
    image: 'resolution target_res width height vae_dtype recursive batch_size vae save_crops resize_crop_margins ref_aspect ref_scale ref_scale_alt n manga holdout manga_holdout seed target_drop_sat target_wb_max_gain target_wb_strength',
    text: 'text_encoder te_file text_batch_size te_blocks_to_swap caption_format prompt_format prompt_tail captions fixed_caption max_text_tokens text_shuffle_variants text_tag_dropout_rate text_boxes text_keep_comic text_keep_copyright text_box_hw clause_centres clause_header clause_hw token_split tag_dropout variants caption_variants',
    options: 'skip_latents skip_text overwrite skip_cache_check distill_teacher distill teacher vision ref_vision tail repa_pe_root pe_encoder',
  },
  train: {
    network: 'algo rank alpha factor min_rank targets blocks train_blocks down_init up_init mod_rank mod_alpha delta_rows ref_adapters ref_rank ref_pos ref_isolate ref_gate ref_timestep grad_init_samples svd_drop_loud svd_slice svd_slice_count lora_dtype train_adaln train_final adaln_rank adaln_alpha',
    files: 'src cache out out_dir output output_dir output_name model model_dir dit vae data_dir staging pairs train_json holdout_json log_dir resume init_lora network_weights repa_pe_root',
    training: 'epochs max_steps max_train_epochs batch_size lr learning_rate lr_scheduler lr_schedule lr_warmup_steps warmup_ratio optimizer weight_decay seed grad_accum grad_clip max_grad_norm save_every save_every_steps save_every_epochs checkpointing_epochs ema_window ema_extra clip_k clip_mode clip_per_micro clip_sigma_bands sigma_cutoff sigma_min sigma_mu sigma_s sigma_uniform logit_mean logit_std shift clause_hw clause_centres clause_header text_box_hw tag_dropout caption_dropout caption_variant_rate plain_caption_rate',
    sampling: 'trigger sample_at_first sample_every_epochs sample_every_n_epochs sample_prompts sample_prompt_format sample_seed sample_width sample_height sample_steps sample_cfg sample_ratio sample_decode_inline holdout manga_holdout caption_format prompt_tail fixed_caption ref_prompts ref_scale ref_scale_alt gate_holes gate_rate',
    distill: 'distill distill_add distill_balance distill_ema_decay distill_extra_sigma distill_extra_weight distill_gate distill_mix distill_sigma_min distill_sigma_ramp region_detail_weight region_dilate region_min_tokens region_threshold region_weight region_weight_end rest_weight outline_loss_schedule outline_loss_weight preserve_weight repa_layer repa_mode repa_weight tone_b_start tone_b_weight tone_dilate tone_dirs tone_log tone_pool tone_start tone_weight',
    engine: 'vae_dtype int8 int8_file int8_mean int8_save stream text_encoder compile torch_compile compile_seq compile_mode compile_dynamic_seq grad_checkpointing gradient_checkpointing blocks_to_swap activation_reserve_gb swap_h2d_only act_offload_blocks ema_card expandable_segments fit_report channel_mean channel_stats attn_mode block_dtype mixed_precision activation_memory_budget',
  },
  test: {
    files: 'lora lora_weight lora_multiplier multipliers out_dir output model model_dir dit vae text_encoder vocab_pack no_vocab_pack pixel_head cache src out ref ref_image prompts_file pairs staging manga_dir',
    sampling: 'prompt prompts negative_prompt width height resolution steps infer_steps cfg guidance_scale true_cfg_scale flow_shift sampler seed seeds n example prompt_format prompt_tail caption_format max_text_tokens token_split uncond_skip shift ref_scale ref_aspect ref_gate ref_isolate ref_pos ref_timestep ref_prompts ref_scale_alt ref_vision text_boxes clause_header clause_hw text_box_hw',
    accel: 'stream int8 int8_file int8_mean decoder text_encoder te_file vae_dtype compile compile_dynamic_seq batched decode_only blocks_to_swap te_blocks_to_swap act_offload_blocks expandable_segments channel_mean channel_stats spectrum spectrum_flex_window spectrum_lam spectrum_low_hold spectrum_m spectrum_remove_noise spectrum_stop_caching_step spectrum_w spectrum_warmup spectrum_window_size dave dave_strength dave_tau cns cns_strength smc_cfg',
  },
}

export function lineGroups<T extends { name: string }>(stage: LineStage, schema: T[]) {
  const cards = Object.entries(groups[stage]).map(([name, keys]) => {
    const order = keys.split(' ')
    return {
      name,
      keys: new Set(order),
      rank: new Map(order.map((key, index) => [key, index])),
      fields: [] as T[],
    }
  })
  const other = { name: 'other', rank: new Map<string, number>(), fields: [] as T[] }
  for (const field of schema) {
    const card = cards.find(c => c.keys.has(field.name)) ?? other
    card.fields.push(field)
  }
  for (const card of cards) {
    card.fields.sort((a, b) => (card.rank.get(a.name) ?? 0) - (card.rank.get(b.name) ?? 0))
  }
  return [...cards, other].filter(card => card.fields.length)
}

export const mossGroups = lineGroups

export function adapterOptions(schema: LineField[], describe?: (key: string) => string) {
  const labels: Record<string, string> = { lora: 'LoRA', lokr: 'LoKr', loha: 'LoHa' }
  const choices = schema.find(field => field.name === 'algo')?.choices ?? Object.keys(labels)
  return choices.map(key => ({
    key,
    label: labels[key] ?? key,
    description: describe?.(key) || undefined,
  }))
}
