<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onDeactivated, ref, useId, watch } from 'vue'

export interface SelectOption {
  value: string
  label: string
  description?: string
  dot?: string
  badge?: string
  disabled?: boolean
}

const props = withDefaults(defineProps<{
  modelValue: string
  options: SelectOption[]
  placeholder?: string
  ariaLabel?: string
  disabled?: boolean
  bare?: boolean
  id?: string
  invalid?: boolean
  title?: string
}>(), {
  placeholder: '',
})

defineOptions({ inheritAttrs: false })

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const uid = useId()
const menuId = uid + '-menu'
const trigger = ref<HTMLButtonElement>()
const menu = ref<HTMLElement>()
const open = ref(false)
const activeIndex = ref(0)
const menuStyle = ref<Record<string, string>>({})

const selected = computed(() =>
  props.options.find(option => option.value === props.modelValue) ?? null,
)

function positionMenu() {
  const el = trigger.value
  if (!el || typeof window === 'undefined') return
  const rect = el.getBoundingClientRect()
  const width = Math.max(rect.width, 196)
  const maxWidth = Math.min(352, window.innerWidth - 16)
  const finalWidth = Math.min(width, maxWidth)
  const left = Math.max(8, Math.min(rect.left, window.innerWidth - finalWidth - 8))
  const spaceBelow = window.innerHeight - rect.bottom - 12
  const openAbove = spaceBelow < 180 && rect.top > spaceBelow
  const maxHeight = Math.max(120, Math.min(380, openAbove ? rect.top - 16 : spaceBelow))
  menuStyle.value = openAbove
    ? {
        position: 'fixed',
        left: `${left}px`,
        bottom: `${window.innerHeight - rect.top + 4}px`,
        minWidth: `${finalWidth}px`,
        maxHeight: `${maxHeight}px`,
        zIndex: '60',
      }
    : {
        position: 'fixed',
        left: `${left}px`,
        top: `${rect.bottom + 4}px`,
        minWidth: `${finalWidth}px`,
        maxHeight: `${maxHeight}px`,
        zIndex: '60',
      }
}

function focusOption(index: number) {
  const enabled = props.options.map((o, i) => ({ o, i })).filter(item => !item.o.disabled)
  if (!enabled.length) return
  const clamped = Math.max(0, Math.min(index, props.options.length - 1))
  activeIndex.value = clamped
  nextTick(() => {
    const buttons = menu.value?.querySelectorAll<HTMLButtonElement>('[role="option"]')
    buttons?.[clamped]?.focus()
  })
}

function openMenu() {
  if (props.disabled || !props.options.length) return
  open.value = true
  const current = props.options.findIndex(o => o.value === props.modelValue && !o.disabled)
  activeIndex.value = current >= 0 ? current : props.options.findIndex(o => !o.disabled)
  nextTick(() => {
    positionMenu()
    focusOption(Math.max(0, activeIndex.value))
  })
}

function closeMenu(restoreFocus = false) {
  if (!open.value) return
  open.value = false
  if (restoreFocus) trigger.value?.focus()
}

function toggle() {
  if (open.value) closeMenu(true)
  else openMenu()
}

function choose(option: SelectOption) {
  if (option.disabled) return
  emit('update:modelValue', option.value)
  closeMenu(true)
}

function move(delta: number) {
  const len = props.options.length
  if (!len) return
  let next = activeIndex.value
  for (let tries = 0; tries < len; tries++) {
    next = (next + delta + len) % len
    if (!props.options[next].disabled) {
      focusOption(next)
      return
    }
  }
}

function onTriggerKey(ev: KeyboardEvent) {
  if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp' || ev.key === 'Enter' || ev.key === ' ') {
    ev.preventDefault()
    openMenu()
  }
}

function onMenuKey(ev: KeyboardEvent) {
  if (ev.key === 'Escape') {
    ev.preventDefault()
    ev.stopPropagation()
    closeMenu(true)
  } else if (ev.key === 'ArrowDown') {
    ev.preventDefault()
    move(1)
  } else if (ev.key === 'ArrowUp') {
    ev.preventDefault()
    move(-1)
  } else if (ev.key === 'Home') {
    ev.preventDefault()
    focusOption(props.options.findIndex(o => !o.disabled))
  } else if (ev.key === 'End') {
    ev.preventDefault()
    const rev = [...props.options].reverse().findIndex(o => !o.disabled)
    if (rev >= 0) focusOption(props.options.length - 1 - rev)
  } else if (ev.key === 'Tab') {
    closeMenu(false)
  }
}

function onPointerDown(ev: Event) {
  const target = ev.target as Node | null
  if (!target) return
  if (trigger.value?.contains(target) || menu.value?.contains(target)) return
  closeMenu(false)
}

watch(open, isOpen => {
  if (typeof window === 'undefined') return
  if (isOpen) {
    window.addEventListener('pointerdown', onPointerDown, true)
    window.addEventListener('resize', positionMenu)
    window.addEventListener('scroll', positionMenu, true)
  } else {
    window.removeEventListener('pointerdown', onPointerDown, true)
    window.removeEventListener('resize', positionMenu)
    window.removeEventListener('scroll', positionMenu, true)
  }
})

onDeactivated(() => {
  closeMenu(false)
})

onBeforeUnmount(() => {
  if (typeof window === 'undefined') return
  window.removeEventListener('pointerdown', onPointerDown, true)
  window.removeEventListener('resize', positionMenu)
  window.removeEventListener('scroll', positionMenu, true)
})
</script>

<template>
  <button
    v-bind="$attrs"
    :id="id"
    ref="trigger"
    type="button"
    class="kg-select"
    :class="{ bare }"
    :disabled="disabled || !options.length"
    :aria-label="ariaLabel"
    :aria-expanded="open"
    :aria-controls="menuId"
    :aria-invalid="invalid ? 'true' : undefined"
    aria-haspopup="listbox"
    :title="title || selected?.description || selected?.label"
    @click="toggle"
    @keydown="onTriggerKey"
  >
    <span v-if="selected?.dot" class="kg-dot" :class="selected.dot" />
    <span class="grow" :class="{ 'kg-muted': !selected }">
      {{ selected ? selected.label : placeholder || '—' }}
    </span>
    <i class="kg-i kg-i-chevron-down" aria-hidden="true" />
  </button>

  <Teleport to="body">
    <Transition name="wb-menu">
      <div
        v-if="open"
        :id="menuId"
        ref="menu"
        class="kg-float kg-menu"
        role="listbox"
        :aria-label="ariaLabel"
        :style="menuStyle"
        @keydown="onMenuKey"
      >
        <button
          v-for="option in options"
          :key="option.value"
          type="button"
          role="option"
          :aria-selected="option.value === modelValue"
          :disabled="option.disabled"
          @click="choose(option)"
        >
          <span v-if="option.dot" class="kg-dot" :class="option.dot" />
          <span class="grow">
            {{ option.label }}
            <small v-if="option.description">{{ option.description }}</small>
          </span>
          <span v-if="option.badge" class="kg-badge">{{ option.badge }}</span>
        </button>
      </div>
    </Transition>
  </Teleport>
</template>
