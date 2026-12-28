<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import EChartPanel from '@/components/EChartPanel.vue'
import { getApiErrorMessage } from '@/api/errors'
import { getReviewExamples, getReviewSummary, getTeachingClass } from '@/api/teaching'
import { issueLabels } from '@/types/submission'
import type { ReviewExample, ReviewSummary } from '@/types/teaching'
import '@/styles/submission-work.css'

const route = useRoute()
const classId = Number(route.params.classId)
const className = ref('')
const assignment = ref<number | null>(Number(route.query.assignment) || null)
const version = ref<number | null>(null)
const batch = ref<ReviewSummary | null>(null)
const loading = ref(true)
const error = ref('')
const labels = { ...issueLabels, unclassified: '未分类' }
const selected = ref<number | null>(null)
const examples = ref<ReviewExample[]>([])
const page = ref(1)
const pending = ref(false)
const detailError = ref('')

const versions = computed(() => {
  const numbers = new Set<number>()
  for (const row of batch.value?.metrics ?? []) {
    if (row.assignment_id === assignment.value && row.version_number) numbers.add(row.version_number)
  }
  return [...numbers].sort((a, b) => a - b)
})
const rows = computed(() => batch.value?.metrics.map((row, index) => ({ ...row, index }))
  .filter(row => row.assignment_id === assignment.value && row.version_number === version.value) ?? [])
const peopleChart = computed(() => ({
  aria: { enabled: true },
  tooltip: { trigger: 'axis', renderMode: 'richText' },
  grid: { left: 76, right: 32, top: 22, bottom: 32 },
  xAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#e4ece6' } } },
  yAxis: { type: 'category', inverse: true, data: rows.value.map(row => labels[row.issue]),
    axisTick: { show: false }, axisLine: { show: false } },
  series: [{ type: 'bar', name: '涉及学生', barMaxWidth: 24, data: rows.value.map(row => row.students),
    itemStyle: { color: '#247559' }, label: { show: true, position: 'right' } }],
}))
const revisionChart = computed(() => ({
  aria: { enabled: true },
  tooltip: { trigger: 'axis', renderMode: 'richText' },
  legend: { bottom: 0, itemWidth: 12, itemHeight: 10 },
  grid: { left: 32, right: 12, top: 22, bottom: 58 },
  yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#e4ece6' } } },
  xAxis: { type: 'category', data: rows.value.map(row => labels[row.issue]), axisTick: { show: false } },
  series: [
    { name: '连续两版', type: 'bar', barMaxWidth: 20, itemStyle: { color: '#247559' },
      data: rows.value.map(row => row.issue === 'unclassified' ? null : row.repeated) },
    { name: '未重交', type: 'bar', barMaxWidth: 20, itemStyle: { color: '#b67d34' },
      data: rows.value.map(row => row.outstanding) },
  ],
}))

function duration(seconds: number | null): string {
  if (seconds === null) return '—'
  if (seconds < 60) return seconds === 0 ? '0 秒' : seconds < 1 ? '不足 1 秒' : Math.round(seconds) + ' 秒'
  if (seconds < 3600) return Math.round(seconds / 60) + ' 分钟'
  return Number((seconds / 3600).toFixed(1)) + ' 小时'
}

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const [info, data] = await Promise.all([getTeachingClass(classId), getReviewSummary(classId)])
    className.value = info.name
    batch.value = data
  } catch (e) {
    error.value = getApiErrorMessage(e, '无法读取班级退回统计')
  } finally { loading.value = false }
}

async function showExamples(index: number, target = 1): Promise<void> {
  if (!batch.value || pending.value) return
  pending.value = true
  selected.value = index
  detailError.value = ''
  page.value = target
  try {
    examples.value = await getReviewExamples(classId, batch.value.job_id, index, target)
  } catch (e) {
    detailError.value = getApiErrorMessage(e, '反馈加载失败')
  } finally { pending.value = false }
}

onMounted(load)
</script>

<template>
  <div class="page-shell teaching-page">
    <RouterLink class="back-link" :to="`/campus/classes/${classId}`">← 返回{{ className || '教学班' }}</RouterLink>
    <section class="work-sheet distribution">
      <header class="work-heading">
        <h1>退回问题分布</h1>
        <small v-if="batch">批次 {{ batch.job_id }} · 截止 {{ new Date(batch.source_cutoff).toLocaleString('zh-CN') }}</small>
      </header>
      <p v-if="loading" class="work-empty" role="status">正在读取班级统计…</p>
      <div v-else-if="error" class="inline-alert is-error" role="alert">{{ error }}<button type="button" @click="load">重试</button></div>
      <p v-else-if="!batch" class="work-empty">本班尚未发布统计。请联系管理员运行班级 #{{ classId }} 的离线分析。</p>
      <template v-else>
        <div class="filters">
          <label class="field">作业
            <select v-model="assignment" aria-label="作业" :disabled="pending" @change="version = null; selected = null">
              <option :value="null">全班作业</option>
              <option v-if="assignment && !batch.assignments[assignment]" :value="assignment">当前作业 #{{ assignment }}</option>
              <option v-for="(title, id) in batch.assignments" :key="id" :value="Number(id)">{{ title }} · #{{ id }}</option>
            </select>
          </label>
          <label v-if="assignment" class="field">提交版本
            <select v-model="version" aria-label="提交版本" :disabled="pending" @change="selected = null">
              <option :value="null">所有版本</option>
              <option v-for="number in versions" :key="number" :value="number">V{{ number }}</option>
            </select>
          </label>
        </div>
        <div v-if="rows.length">
          <div class="problem-charts">
            <section>
              <h2>涉及学生 <small>人</small></h2>
              <EChartPanel :option="peopleChart" :empty="false" empty-text="" ariaLabel="各类退回问题涉及的去重学生人数" />
            </section>
            <section>
              <h2>修改情况 <small>份</small></h2>
              <EChartPanel :option="revisionChart" :empty="false" empty-text="" ariaLabel="各类问题连续出现与未重交的作业份数" />
            </section>
          </div>
          <div class="metric-row columns work-muted">
            <span>退回原因</span><span>涉及学生</span><span>退回次数</span><span>连续两版</span><span>重交中位数</span><span>未重交</span>
          </div>
          <template v-for="row in rows" :key="row.index">
            <button class="metric-row" type="button" :aria-expanded="selected === row.index" :disabled="pending"
              @click="selected === row.index ? selected = null : showExamples(row.index)">
              <strong>{{ labels[row.issue] }} {{ selected === row.index ? '−' : '＋' }}</strong>
              <span class="measure"><span class="sr-only">涉及学生</span>{{ row.students }} 人</span>
              <span><small>退回</small>{{ row.returns }} 次</span>
              <span><small>连续两版</small>{{ row.issue === 'unclassified' ? '—' : row.repeated + ' 份' }}</span>
              <span><small>重交中位数</small>{{ duration(row.median_seconds) }}</span>
              <span><small>未重交</small>{{ row.outstanding }} 份</span>
            </button>
            <section v-if="selected === row.index" class="examples" :aria-label="labels[row.issue] + '反馈'">
              <p v-if="pending" role="status">正在读取反馈…</p>
              <div v-else-if="detailError" class="inline-alert is-error" role="alert">{{ detailError }}<button type="button" @click="showExamples(row.index, page)">重试</button></div>
              <template v-else>
                <RouterLink v-for="item in examples" :key="item.submission_id + '-' + item.version_number"
                  :to="`/campus/submissions/${item.submission_id}?version=${item.version_number}`">
                  <div class="work-heading"><strong>{{ item.student_username }} · {{ item.assignment_title }} · V{{ item.version_number }} ↗</strong>
                    <time :datetime="item.created_at">{{ new Date(item.created_at).toLocaleString('zh-CN') }}</time>
                  </div>
                  <p>{{ item.comment }}</p>
                </RouterLink>
                <nav v-if="row.returns > 20" class="teaching-pagination" aria-label="反馈分页">
                  <button class="text-command" type="button" :disabled="page === 1" @click="showExamples(row.index, page - 1)">上一页</button>
                  第 {{ page }} 页
                  <button class="text-command" type="button" :disabled="page * 20 >= row.returns" @click="showExamples(row.index, page + 1)">下一页</button>
                </nav>
              </template>
            </section>
          </template>
        </div>
        <p v-else class="work-empty">截至本批次，所选范围没有退回记录。</p>
        <p class="work-muted note">按类别去重统计学生，多选会分别计入。连续两版按同一份作业相邻两版出现相同问题计，归入后一版。重交耗时从退回算到下一版提交，未重交不计入中位数。旧反馈未分类，无法判断是否重复。</p>
      </template>
    </section>
  </div>
</template>

<style scoped>
.distribution { margin-top: 16px; }
.filters { display: flex; flex-wrap: wrap; gap: 12px; margin-block: 22px; }
.filters select { max-width: 100%; }
.metric-row { display: grid; grid-template-columns: 1.3fr 1.7fr repeat(4, 1fr); align-items: center; gap: 14px; width: 100%; padding: 10px 8px; text-align: right; }
button.metric-row { border: none; border-top: 1px solid var(--line); background: white; color: inherit; min-height: 60px; cursor: pointer; }
.metric-row > :first-child { text-align: left; }
.metric-row small { display: none; }
.measure { font-weight: 700; }
.problem-charts { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin-bottom: 16px; padding: 18px 0; border-block: 1px solid var(--line); }
.problem-charts section { min-width: 0; }
.problem-charts small { font-size: 13px; color: var(--muted); font-weight: 400; }
.problem-charts :deep(.analytics-chart), .problem-charts :deep(.analytics-chart-wrap) { min-height: 200px; height: 200px; }
button.metric-row:hover, button.metric-row[aria-expanded="true"], .examples { background: var(--paper); }
.examples { padding: 0 18px 10px; }
.examples a { display: block; padding-block: 12px; border-top: 1px solid var(--line); }
.examples a:hover strong { text-decoration: underline; }
.examples p { white-space: pre-wrap; margin-top: 6px; line-height: 1.75; }
.distribution .note { margin-top: 20px; line-height: 1.8; }
@media (max-width: 800px) {
  .columns { display: none; }
  .problem-charts { grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .filters label { max-width: 100%; }
  .metric-row { grid-template-columns: 1fr 1fr; gap: 8px; padding-inline: 0; }
  .metric-row span:not(.measure) { text-align: left; }
  .metric-row small { display: block; color: var(--muted); font-size: 12px; }
}
@media (prefers-reduced-motion: no-preference) {
  .examples { animation: expand 160ms ease-out; }
  .metric-row { transition: background-color 160ms; }
}
@keyframes expand { from { opacity: 0.4; transform: translateY(-3px); } }
</style>
