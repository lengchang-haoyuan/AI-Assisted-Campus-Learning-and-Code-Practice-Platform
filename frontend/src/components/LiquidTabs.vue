<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

export interface LiquidTabOption {
  value: string
  label: string
}

const props = defineProps<{
  modelValue: string
  options: LiquidTabOption[]
  ariaLabel: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const container = ref<HTMLDivElement | null>(null)
const indicator = ref<HTMLSpanElement | null>(null)
const indicatorReady = ref(false)
let observer: ResizeObserver | undefined
let movement: Animation | undefined
let disposed = false

async function positionIndicator(animate = false): Promise<void> {
  await nextTick()
  if (disposed || !container.value || !indicator.value) return
  const selected = container.value.querySelector<HTMLButtonElement>('[aria-pressed="true"]')
  const previous = indicatorReady.value ? indicator.value.getBoundingClientRect() : null
  movement?.cancel()
  if (!selected) {
    indicatorReady.value = false
    return
  }

  const target = selected.getBoundingClientRect()
  Object.assign(indicator.value.style, {
    left: `${selected.offsetLeft}px`, top: `${selected.offsetTop}px`,
    width: `${selected.offsetWidth}px`, height: `${selected.offsetHeight}px`,
  })
  indicatorReady.value = true
  // 从当前视觉位置继续，快速切换时不跳回上一个选项；尺寸变化只重新对齐。
  if (animate && previous && target.width > 0 && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    movement = indicator.value.animate([
      { transform: `translate(${previous.left - target.left}px, ${previous.top - target.top}px) scaleX(${previous.width / target.width})` },
      { transform: 'translate(0, 0) scaleX(1)' },
    ], { duration: 320, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' })
  }
}

watch(() => props.modelValue, () => { void positionIndicator(true) })
watch(() => props.options, () => { void positionIndicator() }, { deep: true })
onMounted(() => {
  observer = new ResizeObserver(() => { void positionIndicator() })
  if (container.value) observer.observe(container.value)
  void positionIndicator()
})
onBeforeUnmount(() => { disposed = true; observer?.disconnect(); movement?.cancel() })
</script>

<template>
  <div ref="container" class="liquid-tabs" :class="{ 'has-indicator': indicatorReady }" role="group" :aria-label="ariaLabel">
    <span ref="indicator" class="liquid-tabs__indicator" :hidden="!indicatorReady" aria-hidden="true" />
    <button
      v-for="option in options"
      :key="option.value"
      class="liquid-tabs__item"
      :class="{ 'is-active': modelValue === option.value }"
      type="button"
      :aria-pressed="modelValue === option.value"
      @click="emit('update:modelValue', option.value)"
    >
      <span>{{ option.label }}</span>
    </button>
  </div>
</template>
