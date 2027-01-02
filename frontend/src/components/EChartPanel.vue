<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import {
  AriaComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from 'echarts/components'
import { init, use, type EChartsCoreOption, type EChartsType } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'

use([
  BarChart,
  LineChart,
  PieChart,
  AriaComponent,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer,
])

const props = defineProps<{
  option: EChartsCoreOption
  empty: boolean
  emptyText: string
  ariaLabel: string
}>()

const emit = defineEmits<{ selectBar: [index: number] }>()
const chartElement = ref<HTMLDivElement | null>(null)
let chart: EChartsType | null = null
let resizeObserver: ResizeObserver | null = null
let rendered = false
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')

function renderChart(): void {
  if (!chartElement.value || props.empty) {
    chart?.clear()
    rendered = false
    return
  }
  if (!chart) {
    chart = init(chartElement.value, undefined, { renderer: 'canvas' })
    chart.on('click', 'series.bar', event => emit('selectBar', event.dataIndex))
  }
  // 保留全量替换以清除旧系列；已有图更新时直接显示最终值。
  const option = { ...props.option, animation: !reducedMotion.matches && !rendered && props.option.animation !== false }
  chart.setOption(option, { notMerge: true })
  rendered = true
}

onMounted(() => {
  renderChart()
  reducedMotion.addEventListener('change', renderChart)
  if (chartElement.value) {
    resizeObserver = new ResizeObserver(() => chart?.resize())
    resizeObserver.observe(chartElement.value)
  }
})

watch([() => props.option, () => props.empty], renderChart, { deep: true })

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  reducedMotion.removeEventListener('change', renderChart)
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div class="analytics-chart-wrap" :aria-label="ariaLabel">
    <div ref="chartElement" class="analytics-chart" :aria-hidden="empty" />
    <div v-if="empty" class="analytics-chart-empty">
      <strong>暂无可绘制数据</strong>
      <span>{{ emptyText }}</span>
    </div>
  </div>
</template>
