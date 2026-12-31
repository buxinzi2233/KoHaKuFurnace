<script setup lang="ts">
import { useAppStore } from '@/stores/app'
import DragonGirlCompanion from './DragonGirlCompanion.vue'
import MethodCard from './MethodCard.vue'
import MethodPicker, { type PickerOption } from './MethodPicker.vue'

defineProps<{
  pageKey?: string
  title?: string
  path: string
  guide?: boolean
  adapters: PickerOption[]
  adapter: string
  adapterHint?: string
  recipes?: PickerOption[]
  recipe?: string
  recipeHint?: string
  disabled: boolean
}>()
defineEmits<{ adapter: [name: string]; recipe: [name: string]; explain: []; reset: [] }>()
const app = useAppStore()
</script>

<template>
  <DragonGirlCompanion :page-key="pageKey || 'train'" :size="88">
    <MethodCard :title="title || app.t('editor.method')" :path="path" :guide="!$slots.selection || guide" @explain="$emit('explain')">
      <template #actions>
        <slot name="actions" />
        <button v-if="!$slots.selection" type="button" class="kg-btn small quiet" :disabled="disabled" @click="$emit('reset')">
          <i class="kg-i kg-i-renew" />{{ app.t('editor.resetRecipe') }}
        </button>
      </template>
      <slot v-if="$slots.selection" name="selection" />
      <template v-else>
        <MethodPicker
          :label="app.t('editor.adapter')"
          :options="adapters"
          :selected="adapter"
          :hint="adapterHint"
          :disabled="disabled"
          @choose="$emit('adapter', $event)"
        />
        <MethodPicker
          v-if="recipes && recipes.length"
          :label="app.t('editor.recipe')"
          :options="recipes"
          :selected="recipe || ''"
          :hint="recipeHint"
          :disabled="disabled"
          @choose="$emit('recipe', $event)"
        />
      </template>
      <template #detail><slot /></template>
    </MethodCard>
  </DragonGirlCompanion>
</template>
