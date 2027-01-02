<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import '@/styles/home.css'
import { listLearningRecords } from '@/api/learning'

const days = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
const minutes = ref<number[]>([])
const total = computed(() => minutes.value.reduce((sum, value) => sum + value, 0))
const max = computed(() => Math.max(1, ...minutes.value))
const failed = ref(false)
const now = new Date()
const today = (now.getDay() + 6) % 7

onMounted(async () => {
  const monday = new Date(now)
  monday.setDate(now.getDate() - today)
  monday.setHours(0, 0, 0, 0)
  const values = days.map(() => 0)
  try {
    // 记录按发生时间倒序，遇到上周的记录即可停止翻页。
    for (let page = 1; ; page++) {
      const result = await listLearningRecords({ page, pageSize: 100 })
      for (const record of result.items) {
        const date = new Date(record.occurred_at)
        if (date < monday) break
        if (date <= now) values[(date.getDay() + 6) % 7] += record.duration_minutes ?? 0
      }
      if (page >= result.total_pages || result.items.some(row => new Date(row.occurred_at) < monday)) break
    }
    minutes.value = values
  } catch {
    failed.value = true
  }
})
</script>

<template>
  <section class="hub-panel">
    <header><h2>本周学习</h2><RouterLink to="/offline-analytics">学习洞察 →</RouterLink></header>
    <p v-if="failed">学习记录暂时无法读取。</p>
    <p v-else-if="!minutes.length">正在读取学习记录…</p>
    <template v-else>
      <p><strong class="hub-stat">{{ total }}</strong> 分钟</p>
      <div class="hub-week">
        <div v-for="(day, i) in days" :key="day" :aria-current="i === today ? 'date' : undefined">
          {{ i > today ? '—' : minutes[i] }}
          <i :style="{ height: minutes[i] * 76 / max + 'px' }"></i>{{ day }}
        </div>
      </div>
      <RouterLink v-if="!total" to="/learning">本周暂无学习时长，去记录 →</RouterLink>
    </template>
  </section>
</template>
