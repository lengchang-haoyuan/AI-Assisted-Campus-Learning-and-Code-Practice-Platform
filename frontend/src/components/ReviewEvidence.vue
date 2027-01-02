<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getReviewDetails, getReviewExamples } from '@/api/teaching'
import { getApiErrorMessage, getApiErrorStatus } from '@/api/errors'
import type { DetailKind, ReviewDetail, ReviewExample, ReviewSummary } from '@/types/teaching'

const props = defineProps<{
  batch: ReviewSummary
  kind: DetailKind
  dimension: string
  assignment: number | null
  round: number | null
  legacy?: { index: number; returns: number }
}>()
const route = useRoute()
const router = useRouter()
const rows = ref<ReviewDetail[]>([])
const examples = ref<ReviewExample[]>([])
const total = ref(0)
const error = ref('')
const loading = ref(true)
const page = Number(route.query.page) || 1
const outcome = String(route.query.outcome || '')
const names: Record<string, string> = {
  same_issue: '同类问题仍在', accepted: '已通过', pending: '待评阅', outstanding: '未重交',
  other_only: '仅其他问题', unknown: '无法判定', fixed: '修复', still_failed: '持续失败',
  regressed: '新增失败', kept_pass: '持续通过', incomparable: '不可比',
  failed_again: '再次失败', passed: '后续通过', no_followup: '无后续证据',
}
const classId = Number(route.params.classId)
function open(id: number, version: number, from?: number) {
  return { name: 'campus-submission-detail', params: { submissionId: id },
    query: { ...route.query, sourceClass: classId, version, from } }
}
function turn(target: number) {
  router.replace({ query: { ...route.query, page: target } })
}
async function load() {
  const { batch, kind, dimension, assignment, round, legacy } = props
  loading.value = true
  error.value = ''
  try {
    if (legacy) {
      examples.value = await getReviewExamples(classId, batch.job_id, legacy.index, page)
      total.value = legacy.returns
    } else {
      const data = await getReviewDetails(classId, batch.job_id, {
        kind, page, assignment_id: assignment, version_number: round,
        issue: kind === 'issues' ? dimension : undefined,
        knowledge_id: kind !== 'issues' ? dimension : undefined, outcome: outcome || undefined,
      })
      rows.value = data.items
      total.value = data.total
    }
  } catch (e) {
    error.value = [403, 404].includes(getApiErrorStatus(e) ?? 0) ? '批次不可用或任教资格已失效。' : getApiErrorMessage(e, '明细加载失败')
  } finally { loading.value = false }
}
onMounted(load)
</script>

<template>
  <section class="evidence" aria-label="批次明细" aria-live="polite">
    <div class="work-heading">
      <strong>{{ outcome ? names[outcome] : '全部明细' }}<template v-if="!loading && !error"> · {{ total }} {{ kind === 'points' ? '对' : kind === 'issues' && round ? '份' : '次' }}</template></strong>
      <span v-if="outcome" class="work-muted">{{ { same_issue: '适合集中讲评', pending: '有新提交待评阅', outstanding: '可提醒学生重交' }[outcome] }}</span>
    </div>
    <p v-if="loading" role="status">正在查找对应版本…</p>
    <p v-else-if="error" role="alert">{{ error }} <button class="text-command" @click="load">重试</button></p>
    <template v-else>
      <p v-if="!rows.length && !examples.length">当前筛选没有对应记录。</p>
      <RouterLink v-for="item in examples" :key="item.submission_id + '-' + item.version_number" class="record"
        :to="open(item.submission_id, item.version_number)">
        <strong>{{ item.student_username }} · {{ item.assignment_title }} · V{{ item.version_number }}</strong>
        <p>{{ item.comment }}</p>
      </RouterLink>
      <div v-for="(item, index) in rows" :key="index" class="record">
        <div>
          <strong>{{ item.student_username }}</strong>　{{ batch.assignments[item.version.assignment_id] }}
          <span v-if="kind === 'points'"> · {{ item.test_id || '隐藏测试' }}</span>
          <small>{{ names[item.outcome ?? ''] }} · 作业 #{{ item.version.submission_id }}</small>
        </div>
        <div class="actions">
          <RouterLink v-if="kind === 'transfers'" :to="open(item.version.submission_id, item.version.version_number, item.previous?.version_number)">
            修复 V{{ item.previous?.version_number }} → V{{ item.version.version_number }}
          </RouterLink>
          <RouterLink v-if="kind === 'transfers' && item.following" :to="open(item.following.submission_id, item.following.version_number)">
            后续题目 · {{ batch.assignments[item.following.assignment_id] }} V{{ item.following.version_number }} ↗
          </RouterLink>
          <span v-else-if="kind === 'transfers'">暂无可比较的后续题目</span>
          <RouterLink v-else :to="open(item.version.submission_id, item.following?.version_number ?? item.version.version_number, item.version.version_number)">
            {{ item.following ? '对照' : '查看' }} V{{ item.version.version_number }}<template v-if="item.following"> → V{{ item.following.version_number }}</template> ↗
          </RouterLink>
        </div>
      </div>
      <nav v-if="total > 20" class="teaching-pagination" aria-label="明细分页">
        <button class="text-command" :disabled="page <= 1" @click="turn(page - 1)">上一页</button>
        第 {{ page }} 页
        <button class="text-command" :disabled="page * 20 >= total" @click="turn(page + 1)">下一页</button>
      </nav>
    </template>
  </section>
</template>

<style scoped>
.evidence { background: var(--paper); padding: 12px 16px; line-height: 1.7; scroll-margin-top: 95px; }
.record, .actions { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 16px; }
.record { padding: 10px 0; border-top: 1px solid var(--line); margin-top: 8px; justify-content: space-between; }
.record small { display: block; color: var(--muted); font-size: 13px; }
.record a { color: var(--mint-strong); font-weight: 700; padding: 8px 0; }
.record a:hover { text-decoration: underline; }
@media (prefers-reduced-motion: no-preference) {
  .record { animation: arrived 150ms ease-out; }
  @keyframes arrived { from { opacity: .4; transform: translateY(-2px); } }
}
</style>
