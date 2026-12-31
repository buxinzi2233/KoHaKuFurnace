<script setup lang="ts">
import InlineError from './InlineError.vue'

defineProps<{ name: string; invalid?: string; busy: boolean }>()
const text = defineModel<string>({ required: true })
</script>

<template>
  <section class="wb-source kg-stack">
    <header class="kg-row wrap">
      <h3 class="kg-mono">{{ name }}</h3>
      <div class="kg-acts kg-end"><slot /></div>
    </header>
    <InlineError :message="invalid" />
    <textarea
      v-model="text"
      class="wb-toml-editor"
      spellcheck="false"
      :aria-label="name"
      :aria-invalid="invalid ? 'true' : undefined"
      :disabled="busy"
    />
  </section>
</template>
