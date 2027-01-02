<script setup lang="ts">
import { computed, ref, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import EChartPanel from '@/components/EChartPanel.vue'
import ReviewEvidence from '@/components/ReviewEvidence.vue'
import { getApiErrorMessage, getApiErrorStatus } from '@/api/errors'
import { getReviewSummary, getTeachingClass } from '@/api/teaching'
import { issueLabels } from '@/types/submission'
import type { DetailKind, ReviewSummary } from '@/types/teaching'
import '@/styles/submission-work.css'

const route = useRoute()
const router = useRouter()
const classId = computed(() => Number(route.params.classId))
const className = ref('')
const batch = ref<ReviewSummary | null>(null)
const loading = ref(true)
const error = ref('')
const labels = { ...issueLabels, unclassified: '未分类' }
const outcomes = [
  ['accepted', '已通过'], ['same_issue', '同类问题仍在'], ['other_only', '仅其他问题'],
  ['pending', '待评阅'], ['outstanding', '未重交'], ['unknown', '无法判定'],
] as const
const changes = [['fixed','修复'], ['still_failed','持续失败'], ['regressed','新增失败'], ['kept_pass','持续通过'], ['incomparable','不可比']] as const
const assignment = computed(() => Number(route.query.assignment) || null)
const version = computed(() => Number(route.query.round) || null)
const unit = computed(() => version.value ? '份' : '次')
const versions = computed(() => {
  const numbers = new Set<number>()
  for (const row of batch.value?.evolution?.versions ?? batch.value?.metrics ?? []) {
    if (row.assignment_id === assignment.value && row.version_number) numbers.add(row.version_number)
  }
  return [...numbers].sort((a,b) => a-b)
})
function inScope(row: { assignment_id: number | null; version_number: number | null }) {
  return row.assignment_id === assignment.value && row.version_number === version.value
}
const rows = computed(() => batch.value?.metrics.map((row, index) => ({ ...row, index })).filter(inScope) ?? [])
const totals = computed(() => batch.value?.evolution?.versions.find(inScope))
const points = computed(() => batch.value?.evolution?.points.filter(inScope) ?? [])
// 跨题汇总归在修复完成版。V1 → V2 的修复要读取 V2 分组。
const repairedRound = computed(() => version.value ? version.value + 1 : null)
const transfers = computed(() => batch.value?.evolution?.transfers.filter(row =>
  row.assignment_id === assignment.value && row.version_number === repairedRound.value) ?? [])
const firstRound = computed(() => !!batch.value?.evolution && version.value === 1)
const repeatedLabel = computed(() => firstRound.value ? '同类问题仍在' : '连续两版')
function repeated(row: ReviewSummary['metrics'][number]) {
  return row.issue === 'unclassified' ? null : firstRound.value ? row.same_issue : row.repeated
}
const chosen = computed(() => rows.value.find(r => r.issue === route.query.category) ?? rows.value[0])
const selected = (kind: DetailKind, key: string) => route.query.kind === kind && route.query.item === key
const evidence = computed(() => ({ batch: batch.value!, assignment: assignment.value, round: version.value }))
function show(kind: DetailKind, key: string, outcome?: string) {
  const collapse = selected(kind, key) && (route.query.outcome || undefined) === outcome
  const category = kind === 'issues' ? key : chosen.value?.issue
  router.replace({query: { ...route.query, category, kind: collapse ? undefined : kind,
    item: collapse ? undefined : key, outcome: collapse ? undefined : outcome, page: undefined }})
}
function change(id: number | null, round: number | null) {
  router.replace({query: { assignment: id || undefined, round: round || 'all', job: batch.value?.job_id }})
}
function rate(value?: number | null) {
  return value == null ? '暂无样本' : (value * 100).toFixed(1) + '%'
}
function duration(seconds: number | null) {
  if (seconds === null) return '—'
  if (seconds < 60) return seconds === 0 ? '0 秒' : seconds < 1 ? '不足 1 秒' : Math.round(seconds) + ' 秒'
  if (seconds < 3600) return Math.round(seconds / 60) + ' 分钟'
  return Number((seconds / 3600).toFixed(1)) + ' 小时'
}
function bars(categories: string[], name: string, data: number[], left: number) {
  return {
    animation: false, aria: { enabled: true }, tooltip: { trigger: 'axis', renderMode: 'richText' },
    grid: { left, right: 33, top: 6, bottom: 22 },
    xAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#e6ede8' } } },
    yAxis: { type: 'category', inverse: true, data: categories, axisTick: {show:false}, axisLine:{show:false} },
    series: [{type:'bar', name, data, barMaxWidth: 16, itemStyle: {color:'#237457'}, label:{show:true, position:'right'}}],
  }
}
const peopleChart = computed(() => bars(rows.value.map(r => labels[r.issue]), '涉及学生（人）', rows.value.map(r => r.students), 64))
const outcomeChart = computed(() => bars(outcomes.map(o => o[1]), '去向（' + unit.value + '）',
  outcomes.map(([key]) => chosen.value?.[key] ?? 0), 87))
const revisionChart = computed(() => ({
  animation: false, aria: {enabled:true}, tooltip: {trigger:'axis',renderMode:'richText'},
  legend: {bottom:0, itemWidth:12, itemHeight:9, selectedMode:false},
  grid:{left:28,right:10,top:10,bottom:56},
  yAxis:{type:'value',minInterval:1,splitLine:{lineStyle:{color:'#e6ede8'}}},
  xAxis:{type:'category',data:rows.value.map(r=>labels[r.issue]),axisLabel:{interval:0,rotate:rows.value.length>3 ? 24 : 0}},
  series:[
    {name:repeatedLabel.value + '（份）',type:'bar',barMaxWidth:18,itemStyle:{color:'#237457'},data:rows.value.map(repeated)},
    {name:'未重交（'+unit.value+'）',type:'bar',barMaxWidth:18,itemStyle:{color:'#906330'},data:rows.value.map(r=>r.outstanding)},
  ],
}))
function pickIssue(index: number) {
  const row = rows.value[index]
  if (row) show('issues', row.issue)
}
function pickOutcome(index: number) {
  if (chosen.value) show('issues', chosen.value.issue, outcomes[index]?.[0])
}
let request = 0
async function load(latest = false, switched = false) {
  const token = ++request
  const id = classId.value
  const job = latest || switched ? undefined : String(route.query.job || '') || undefined
  loading.value = true
  error.value = ''
  batch.value = null
  if (switched) className.value = ''
  try {
    const [info, data] = await Promise.all([getTeachingClass(id), getReviewSummary(id, job)])
    if (request !== token || route.name !== 'class-review-metrics') return
    className.value = info.name
    batch.value = data
    if (data && !job) {
      await router.replace({query: {job:data.job_id, assignment:switched ? undefined : assignment.value || undefined,
        round: data.evolution ? (latest && version.value && versions.value.includes(version.value) ? version.value : '1') : 'all'}})
    }
  } catch (e) {
    if (token !== request) return
    error.value = [403,404].includes(getApiErrorStatus(e) ?? 0) ? '任教资格已失效，或本班没有该批次。' : getApiErrorMessage(e, '班级统计加载失败')
  } finally { if (token === request) loading.value = false }
}
watch(() => [route.params.classId, route.query.job] as const, ([id,job], old) => {
  if (route.name !== 'class-review-metrics') return
  const switched = !!old && old[0] !== id
  if (switched || !old || (job !== old[1] && job !== batch.value?.job_id)) void load(false,switched)
}, {immediate:true})
watch(() => [route.fullPath, loading.value], async () => {
  if (!route.query.kind || loading.value) return
  await nextTick()
  document.querySelector('.distribution .evidence')?.scrollIntoView({ block: 'nearest' })
})
</script>

<template>
  <div class="page-shell teaching-page">
    <nav class="work-heading">
      <RouterLink class="back-link" :to="`/campus/classes/${classId}`">← {{ className || '返回教学班' }}</RouterLink>
      <RouterLink to="/campus/submissions">作业列表与待评阅 →</RouterLink>
    </nav>
    <section class="work-sheet distribution">
      <header class="work-heading">
        <h1>{{ version === 1 && batch?.evolution ? '首次退回后的变化' : '退回问题分布' }}</h1>
        <button v-if="!loading" class="text-command" @click="load(true)">读取最新已发布批次</button>
      </header>
      <p v-if="loading" class="work-empty" role="status">正在读取班级统计…</p>
      <div v-else-if="error" class="inline-alert is-error" role="alert">{{ error }} <button type="button" @click="load()">重试</button></div>
      <p v-else-if="!batch" class="work-empty">本班尚未发布统计。请联系管理员运行班级 #{{ classId }} 的离线分析。</p>
      <template v-else>
        <p class="work-muted">离线统计 · {{ className }} · 截止 {{ new Date(batch.source_cutoff).toLocaleString('zh-CN') }} · 批次 {{ batch.job_id }} {{ batch.evolution?.metric_version }}</p>
        <div class="filters">
          <label>作业
            <select :value="assignment || ''" aria-label="作业" @change="change(Number(($event.target as HTMLSelectElement).value), batch.evolution ? 1 : null)">
              <option value="">全班作业</option>
              <option v-if="assignment && !batch.assignments[assignment]" :value="assignment">当前作业 #{{ assignment }}</option>
              <option v-for="(title,id) in batch.assignments" :key="id" :value="id">{{ title }} · #{{ id }}</option>
            </select>
          </label>
          <label>提交轮次
            <select :value="version || ''" aria-label="提交版本" @change="change(assignment, Number(($event.target as HTMLSelectElement).value))">
              <option value="">{{ batch.evolution ? '全部相邻版本' : '所有版本' }}</option>
              <option v-if="batch.evolution && !versions.includes(1)" value="1">首次退回 · V1 → V2</option>
              <option v-for="n in versions" :key="n" :value="n">{{ batch.evolution && n === 1 ? '首次退回 · ' : '' }}V{{ n }}{{ batch.evolution ? ' → V' + (n+1) : '' }}</option>
            </select>
          </label>
          <span v-if="totals" class="work-muted">{{ totals.submissions }} 份作业 · {{ totals.versions }} 个版本 · {{ totals.linked_saves }} 次保存被引用 · {{ totals.runs }} 次运行</span>
        </div>
        <p v-if="!batch.evolution" class="work-muted">旧批次仅保留问题分布与原评语，缺少下一版去向和判题变化。</p>
        <template v-if="chosen">
          <div class="charts" :class="{legacy: !batch.evolution}">
            <section>
              <h2>涉及学生 <small>按类别去重 · 人</small></h2>
              <EChartPanel :option="peopleChart" :empty="false" empty-text="" ariaLabel="退回问题涉及人数" @select-bar="pickIssue"/>
            </section>
            <section v-if="batch.evolution">
              <h2>{{ version === 1 ? '第二版' : '下一版' }}去向 <small>{{ labels[chosen.issue] }} · {{ unit }}</small></h2>
              <EChartPanel :option="outcomeChart" :empty="false" empty-text="" ariaLabel="退回后六种去向" @select-bar="pickOutcome"/>
            </section>
            <section>
              <h2>修改情况 <small v-if="firstRound">首版 → 第二版</small></h2>
              <EChartPanel :option="revisionChart" :empty="false" empty-text="" :ariaLabel="repeatedLabel + '及未重交'" @select-bar="pickIssue"/>
            </section>
          </div>
          <div v-if="batch.evolution" class="finding">
            <strong v-if="chosen.repeat_rate != null" class="repeat-rate">{{ rate(chosen.repeat_rate) }} <small>同类重复率</small></strong>
            <span><strong>{{ labels[chosen.issue] }}</strong>　<template v-if="chosen.comparable">已重交且完成有效评阅的 {{ chosen.comparable }} {{ unit }}中，{{ chosen.same_issue }} {{ unit }}仍有同类问题。</template>
              <template v-else>暂无可判定的下一版评阅。</template></span>
            <button v-if="chosen.same_issue" class="text-command" @click="show('issues',chosen.issue,'same_issue')">查看同类问题作业 →</button>
          </div>
          <div class="metric columns work-muted"><span>退回原因</span><span>涉及学生</span><span>退回次数</span><span>{{ repeatedLabel }}</span><span>重交中位数</span><span>未重交</span></div>
          <div v-for="row in rows" :key="row.issue">
            <button class="metric" :aria-expanded="selected('issues',row.issue)" @click="show('issues',row.issue)">
              <strong>{{ labels[row.issue] }} {{ selected('issues',row.issue) ? '−' : '＋' }}</strong>
              <span>{{ row.students }} 人</span><span><small>退回</small>{{ row.returns }} 次</span>
              <span><small>{{ repeatedLabel }}</small>{{ repeated(row) == null ? '—' : repeated(row) + ' 份' }}</span>
              <span><small>重交中位数</small>{{ duration(row.median_seconds) }}</span><span><small>未重交</small>{{ row.outstanding }} {{ unit }}</span>
            </button>
            <template v-if="batch.evolution">
              <div class="links">
                <button v-for="[key,label] in outcomes" :key="key" :disabled="!row[key]"
                  :aria-pressed="selected('issues',row.issue) && route.query.outcome === key" @click="show('issues',row.issue,key)">{{ label }} {{ row[key] }}</button>
              </div>
              <p class="rates">同类重复率 {{ rate(row.repeat_rate) }}　下一版通过率 {{ rate(row.accepted_rate) }}　原标签未再出现率 {{ rate(row.unmarked_rate) }}</p>
            </template>
            <ReviewEvidence v-if="selected('issues',row.issue)" :key="route.fullPath" v-bind="evidence" kind="issues" :dimension="row.issue" :legacy="batch.evolution ? undefined : row"/>
          </div>
          <p class="work-muted note">多选类别不可相加。连续两版归入后一版，未重交不计入耗时。比例只计有效评阅，未再标注不代表已掌握。</p>
        </template>
        <p v-else class="work-empty">当前作业和轮次没有退回记录。</p>
        <template v-if="totals">
          <h2 class="section-title">正式判题变化 <small>测试点对数</small></h2>
          <p class="work-muted">逐点记录 {{ totals.scored }} 版 · 未判 {{ totals.unjudged }} 版 · 编译失败 {{ totals.compile_error }} 版 · 平台异常 {{ totals.platform_error }} 版 · 结果不可比 {{ totals.incomparable }} 版 · 相邻不可比 {{ totals.incomparable_pairs }} 对</p>
          <div v-if="points.length" class="point-scroll">
            <table>
              <thead><tr><th>知识点</th><th v-for="[key,label] in changes" :key="key">{{ label }}</th><th>修复率</th></tr></thead>
              <tbody v-for="point in points" :key="point.knowledge_id">
                <tr>
                  <th><button class="text-command" :aria-expanded="selected('points',point.knowledge_id)" @click="show('points',point.knowledge_id)">{{ batch.knowledge?.[point.knowledge_id] ?? point.knowledge_id }}</button></th>
                  <td v-for="[key,label] in changes" :key="key">
                    <button :aria-label="label + point[key] + ' 对'" :disabled="!point[key]" @click="show('points',point.knowledge_id,key)">{{ point[key] }}</button>
                  </td>
                  <td>{{ rate(point.fix_rate) }}<small v-if="point.failed_pairs">（{{ point.fixed }}/{{ point.failed_pairs }}）</small></td>
                </tr>
                <tr v-if="selected('points',point.knowledge_id)"><td colspan="7" class="expanded">
                  <ReviewEvidence :key="route.fullPath" v-bind="evidence" kind="points" :dimension="point.knowledge_id"/>
                </td></tr>
              </tbody>
            </table>
          </div>
          <p v-else class="work-empty">缺少同题、同语言、同测试集的连续两版有效判题。</p>
          <h2 class="section-title">修复后的跨题表现</h2>
          <p class="work-muted">按修复所在版本{{ repairedRound ? ' V' + repairedRound : '' }}归组。在批次截止前，只看同一学生在不同题目、同语言和同知识点下的首次可比表现。</p>
          <div v-for="item in transfers" :key="item.knowledge_id">
            <div class="links">
              <button @click="show('transfers',item.knowledge_id)">{{ batch.knowledge?.[item.knowledge_id] ?? item.knowledge_id }} · 修复 {{ item.repairs }} 次</button>
              <span>{{ item.observed_students == null ? '旧批次缺少去重人数' : '可比较 ' + item.observed_students + ' 人' }}</span>
              <button :disabled="!item.failed_again" @click="show('transfers',item.knowledge_id,'failed_again')">再次失败 {{ item.failed_again }} 次</button>
              <button :disabled="!item.passed" @click="show('transfers',item.knowledge_id,'passed')">后续通过 {{ item.passed }} 次</button>
              <button :disabled="!item.no_followup" @click="show('transfers',item.knowledge_id,'no_followup')">无后续证据 {{ item.no_followup }} 次</button>
              <span>复现率 {{ rate(item.recurrence_rate) }}</span>
            </div>
            <p v-if="!item.observed" class="work-muted">暂无可比较的后续题目。</p>
            <ReviewEvidence v-if="selected('transfers',item.knowledge_id)" :key="route.fullPath" v-bind="evidence" :round="repairedRound" kind="transfers" :dimension="item.knowledge_id"/>
          </div>
          <p v-if="!transfers.length" class="work-empty">当前轮次缺少共通知识点的修复记录。可切换到全部相邻版本查看。</p>
        </template>
      </template>
    </section>
  </div>
</template>

<style scoped>
.distribution { margin-top: 12px; line-height: 1.65; }
.distribution h1 { font-size: 24px; }
.distribution h2 { font-size: 16px; }
.distribution small { font-size: 13px; color: var(--muted); font-weight: 400; }
.filters, .filters label, .finding, .links { display: flex; align-items: center; gap: 4px 18px; flex-wrap: wrap; }
.filters { margin: 16px 0; }
.filters label { font-weight: 600; gap: 6px; max-width: 100%; }
.filters select { max-width: min(360px,100%); min-width: 0; padding: 6px 10px; border: 1px solid var(--line); border-radius: 6px; color: inherit; background: white; }
.filters > span { margin-left: auto; }
.charts { display: grid; grid-template-columns: 1fr 1.15fr 1fr; gap: 24px; padding: 16px 0 8px; border-top: 1px solid var(--line); }
.charts.legacy { grid-template-columns: 1fr 1fr; }
.charts section { min-width: 0; padding: 14px; border: 1px solid var(--line); border-radius: 12px; }
.repeat-rate { color: var(--mint-strong); font-size: 24px; font-variant-numeric: tabular-nums; }
.repeat-rate small { display: block; font-size: 12px; }
.charts :deep(.analytics-chart), .charts :deep(.analytics-chart-wrap) { height: 184px; min-height: 184px; }
.finding { justify-content: space-between; background: var(--paper); padding: 9px 14px; }
.metric { display: grid; grid-template-columns: 1.25fr repeat(5, 1fr); gap: 8px; align-items: center; width: 100%; text-align: right; padding: 10px 8px; }
.metric > :first-child { text-align: left; }
.metric small { display: none; }
.metric, .links button, td button { font-variant-numeric: tabular-nums; }
button.metric, .links button, td button { background: transparent; border: none; color: inherit; cursor: pointer; }
button.metric { border-top: 1px solid var(--line); }
button.metric:hover, button.metric[aria-expanded=true] { background: var(--paper); }
.links { margin: 0 8px; }
.links button, td button { color: var(--mint-strong); font-weight: 600; padding: 6px 0; }
td button { min-width: 36px; text-align: right; }
.links button:disabled, td button:disabled { color: var(--muted); font-weight: 400; cursor: default; }
.links button[aria-pressed=true], .links button:hover:enabled, td button:hover:enabled { text-decoration: underline; text-underline-offset: 4px; }
.distribution .rates { color: var(--muted); font-size: 13px; margin: 0 8px 12px; }
.distribution .note { margin-top: 12px; }
.distribution .section-title { margin: 22px 0 4px; border-top: 1px solid var(--line); padding-top: 16px; }
.point-scroll { overflow-x: auto; margin-top: 12px; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { padding: 6px 8px; border-bottom: 1px solid var(--line); white-space: nowrap; text-align: right; }
thead { color: var(--muted); font-size: 13px; }
th:first-child, td.expanded { text-align: left; }
.expanded { white-space: normal; }
@media (max-width: 1000px) {
  .charts, .charts.legacy { grid-template-columns: 1fr 1fr; gap: 12px; }
  .charts:not(.legacy) section:last-child { grid-column: 1 / -1; }
  .filters > span { margin-left: 0; }
}
@media (max-width: 700px) {
  .charts, .charts.legacy { grid-template-columns: minmax(0,1fr); }
  .filters label { display: grid; grid-template-columns: 60px minmax(0,1fr); width: 100%; }
  .filters select { max-width: 100%; }
  .columns { display: none; }
  .metric { grid-template-columns: 1fr 1fr; padding-inline: 0; }
  .metric span:nth-child(n+3) { text-align: left; }
  .metric small { display: block; }
  .links button, td button, .filters select { min-height: 44px; }
  .point-scroll th:first-child { position: sticky; left: 0; background: white; }
  .expanded :deep(.evidence) { max-width: calc(100vw - 112px); position: sticky; left: 0; }
}
</style>
