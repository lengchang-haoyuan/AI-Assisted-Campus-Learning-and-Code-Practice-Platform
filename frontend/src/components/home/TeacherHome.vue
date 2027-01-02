<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { getReviewSummary, listTeachingAssignments, listTeachingClasses } from '@/api/teaching'
import { listSubmissions } from '@/api/submissions'
import type { ReviewSummary, TeachingAssignmentResponse, TeachingClassResponse } from '@/types/teaching'
import { issueLabels, type SubmissionResponse } from '@/types/submission'

const classes = ref<TeachingClassResponse[]>([])
const classroom = ref<TeachingClassResponse>()
const assignments = ref<TeachingAssignmentResponse[]>([])
const queue = ref<SubmissionResponse[]>([])
const summary = ref<ReviewSummary | null>(null)
const error = ref('')
const queueLoading = ref(true)
const queueError = ref(false)
const loading = ref(true)
const outcomes = [
  ['same_issue', '同类问题仍在'], ['accepted', '已通过'], ['pending', '待评阅'],
  ['outstanding', '未重交'], ['other_only', '仅其他问题'], ['unknown', '无法判定'],
] as const
const first = computed(() => summary.value?.metrics
  .filter(row => row.assignment_id === null && row.version_number === 1 && row.issue !== 'unclassified')
  .sort((a, b) => b.students - a.students)[0])
const path = computed(() => `/campus/classes/${classroom.value?.id}`)
function report(outcome?: string) {
  const category = first.value?.issue
  return { path: path.value + '/review-metrics', query: {
    job: summary.value?.job_id, round: 1, category, outcome,
    ...(outcome ? { kind: 'issues', item: category } : {}),
  } }
}

onMounted(async () => {
  listSubmissions(1, true).then(page => {
    queue.value = page.items.filter(row => row.can_review && !row.is_owner).slice(0, 3)
  }).catch(() => { queueError.value = true }).finally(() => { queueLoading.value = false })
  try {
    const result = await listTeachingClasses()
    classes.value = result.items.filter(row => row.status === 'active' && row.viewer_role === 'teacher')
    classroom.value = classes.value[0]
    if (!classroom.value) loading.value = false
  } catch {
    error.value = '暂时无法读取任教班。'
    loading.value = false
  }
})
watch(classroom, async (selected, _, onCleanup) => {
  if (!selected) return
  let active = true
  onCleanup(() => { active = false })
  loading.value = true
  error.value = ''
  assignments.value = []
  summary.value = null
  try {
    const [batch, page] = await Promise.all([getReviewSummary(selected.id), listTeachingAssignments(selected.id)])
    if (!active) return
    summary.value = batch
    assignments.value = page.items.slice(0, 4)
  } catch {
    if (active) error.value = '班级统计或作业读取失败，请从教学班查看。'
  } finally {
    if (active) loading.value = false
  }
})
</script>

<template>
  <div class="hub-grid">
    <div class="hub-stack">
      <section class="hub-panel">
        <header>
          <h2>首次退回后的变化</h2>
          <RouterLink v-if="classroom" :to="report()">追溯到版本 →</RouterLink>
        </header>
        <p v-if="loading">正在读取班级数据…</p>
        <p v-else-if="error" role="alert">{{ error }}</p>
        <p v-else-if="!classroom">暂无有效任教班。</p>
        <p v-else-if="!summary">本班还没有已发布的离线统计。</p>
        <p v-else-if="!first">本批次没有带分类的首版退回记录。</p>
        <p v-else-if="first.same_issue == null">此批次尚未统计第二版去向。</p>
        <template v-else>
          <div class="hub-caption">
            <strong class="hub-stat">{{ first.repeat_rate == null ? '—' : (first.repeat_rate * 100).toFixed(1) + '%' }}</strong>
            <span>{{ first.issue === 'unclassified' ? '未分类' : issueLabels[first.issue] }} · {{ first.students }} 人<small>{{ first.comparable ? `已完成有效评阅的 ${first.comparable} 份重交中，${first.same_issue} 份仍有同类问题。` : '暂无已重交且评阅可判定的样本。' }}</small></span>
          </div>
          <component v-for="[key, title] in outcomes" :is="first[key] ? 'router-link' : 'div'" :key="key"
            v-bind="first[key] ? { to: report(key) } : {}" class="hub-outcome" :data-key="key">
            <span>{{ title }}</span><i><i :style="{ width: (first[key] ?? 0) / first.returns * 100 + '%' }"></i></i><b>{{ first[key] }} 份</b>
          </component>
        </template>
        <small v-if="summary" class="hub-note">{{ classroom?.name }} · 离线统计 · 截止 {{ new Date(summary.source_cutoff).toLocaleString('zh-CN') }}</small>
      </section>
      <section v-if="classroom" class="hub-panel">
        <header><h2>本班作业</h2><RouterLink :to="path">全部作业 →</RouterLink></header>
        <RouterLink v-for="item in assignments" :key="item.id" class="hub-row" :to="`/campus/assignments/${item.id}`">
          <span><b>{{ item.title }}</b><small>{{ item.due_at ? new Date(item.due_at).toLocaleString('zh-CN') + ' 截止' : '未设置截止时间' }}</small></span>查看作业 →
        </RouterLink>
        <p v-if="!loading && !error && !assignments.length">本班还没有作业。</p>
      </section>
    </div>
    <div class="hub-stack">
      <section class="hub-panel">
        <header><h2>评阅队列</h2><RouterLink to="/campus/submissions">全部任教班 →</RouterLink></header>
        <RouterLink v-for="row in queue" :key="row.id" class="hub-row" :to="`/campus/submissions/${row.id}`">
          <span><b>{{ row.student_username }} · V{{ row.latest_version_number }}</b><small>{{ row.assignment_title }}</small></span>评阅 →
        </RouterLink>
        <p v-if="queueError">暂时无法读取待评阅作业。</p>
        <p v-else-if="!queue.length && !queueLoading">暂无待评阅作业。</p>
      </section>
      <section class="hub-panel">
        <header><h2>教学班</h2><RouterLink to="/campus/classes">我的任教班 →</RouterLink></header>
        <template v-if="classroom">
          <select v-if="classes.length > 1" v-model="classroom" aria-label="切换统计班级">
            <option v-for="item in classes" :key="item.id" :value="item">{{ item.name }}</option>
          </select>
          <RouterLink class="hub-row" :to="path"><span><b>{{ classroom.name }}</b><small>{{ classroom.course_title }} · {{ classroom.term_label }}</small></span>班级详情 →</RouterLink>
        </template>
      </section>
    </div>
  </div>
</template>
