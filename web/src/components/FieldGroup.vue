<script setup lang="ts">
defineProps<{ title: string; foldable?: boolean; expanded?: boolean }>()
</script>

<template>
  <component :is="foldable ? 'details' : 'section'" class="wb-field-group" :class="{ 'kg-fold': foldable }"
    :open="foldable ? expanded : undefined">
    <summary v-if="foldable">{{ title }}</summary>
    <header v-else>
      <h3>{{ title }}</h3>
      <slot name="actions" />
    </header>
    <div class="kg-form two"><slot /></div>
    <slot name="after" />
  </component>
</template>
