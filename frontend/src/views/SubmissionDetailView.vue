<script setup lang="ts">
import { languageLabel } from '@/types/practice'
import JudgeSummary from '@/components/JudgeSummary.vue'
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRoute } from 'vue-router'
import { getReviewDetails, getReviewSummary } from '@/api/teaching'
import type { ReviewDetail, ReviewSummary } from '@/types/teaching'

import { getApiErrorMessage } from '@/api/errors'
import { createFeedback, detachProjectReference, getSubmission, listSubmissionVersions } from '@/api/submissions'
import '@/styles/submission-work.css'
import { issueLabels } from '@/types/submission'
import type { ReviewIssue, FeedbackDecision, SubmissionResponse, SubmissionVersionResponse } from '@/types/submission'


const route = useRoute()
const targetVersion = computed(() => Number(route.query.version))
const submissionId = computed(() => Number(route.params.submissionId))
const source = computed(() => Number(route.query.sourceClass))
const historyMode = computed(() => Boolean(source.value && route.query.job))
const batch = ref<ReviewSummary | null>(null)
const batchPoints = ref<ReviewDetail[]>([])
const cutoff = computed(() => batch.value && new Date(batch.value.source_cutoff))
const back = computed(() => {
  const { sourceClass, version, from, ...query } = route.query
  return { name: 'class-review-metrics', params: { classId: source.value }, query }
})
const compared = ref<SubmissionVersionResponse[]>([])
const pairLabels: Record<string,string> = {
  fixed: '修复', still_failed: '持续失败', regressed: '新增失败', kept_pass: '持续通过', incomparable: '不可比',
}
const resultLabels: Record<string,string> = {
  passed:'通过', wrong_answer:'答案错误', timeout:'超时', runtime_error:'运行错误', resource_limit:'资源超限',
}
const changes = computed(() => {
  const [a,b] = compared.value
  if (!a?.judge || !b?.judge || !a.practice_snapshot || !b.practice_snapshot ||
      a.practice_snapshot.language !== b.practice_snapshot.language ||
      a.practice_snapshot.template_id !== b.practice_snapshot.template_id ||
      a.practice_snapshot.template_version !== b.practice_snapshot.template_version ||
      a.judge.test_set_version !== b.judge.test_set_version) return []
  const after = b.judge.public_results
  return Object.entries(a.judge.public_results).flatMap(([id, before]) => {
    const now = after[id]
    return now ? [{ id, before, now }] : []
  })
})
const canReview = computed(() => submission.value?.can_review && !historyMode.value)
const comparisonError = ref('')
const liveTime = ref('')
let request = 0
const submission = ref<SubmissionResponse | null>(null)
const versions = ref<SubmissionVersionResponse[]>([])
const loading = ref(true)
const saving = ref(false)
const errorMessage = ref<string | null>(null)
const comment = ref('')
const page = ref(1)
const totalPages = ref(0)

const issues = ref<ReviewIssue[]>([])
const latest = computed(() => submission.value?.latest_version)
const visibleVersions = computed(() => latest.value
  ? [latest.value, ...versions.value.filter(item => item.id !== latest.value?.id)]
  : [])
const statusLabels = { submitted: '待评阅', returned: '已退回', accepted: '已通过' }

function formatDate(value: string | null): string {
  if (!value) return '未记录'
  return new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

async function loadPage(targetPage = page.value): Promise<void> {
  const token = ++request
  const id = submissionId.value
  const target = targetVersion.value
  if (!Number.isInteger(id) || id < 1) {
    errorMessage.value = '提交地址无效'
    loading.value = false
    return
  }
  loading.value = true
  errorMessage.value = null
  comparisonError.value = ''
  batchPoints.value = []
  batch.value = null
  compared.value = []
  try {
    const detail = await getSubmission(id)
    if (token !== request) return
    if (historyMode.value && source.value !== detail.class_id) throw new Error('班级不匹配')
    const historical = historyMode.value
    if (historical && (!Number.isInteger(target) || target < 1 || target > detail.latest_version_number)) {
      errorMessage.value = '找不到指定的历史版本。'
      return
    }
    const job = String(route.query.job || '')
    const first = Number(route.query.from) || target
    if (historical && first !== target && first !== target - 1) {
      errorMessage.value = '仅支持查看相邻版本。'
      return
    }
    const start = historical ? Math.floor((detail.latest_version_number - target) / 20) + 1 : targetPage
    const [history, report] = await Promise.all([
      listSubmissionVersions(id, start),
      historical ? getReviewSummary(detail.class_id, job) : null,
    ])
    if (token !== request) return
    let items = history.items
    if (historical) {
      if (!report) throw new Error('批次不存在')
      // 版本序号可能有缺口，也可能恰好跨页。
      let p = start
      while (p > 1 && !items.some(v => v.version_number === target)) {
        items = (await listSubmissionVersions(id, --p)).items
      }
      if (first !== target && !items.some(v => v.version_number === first) && p < history.total_pages) {
        items = [...items, ...(await listSubmissionVersions(id, p + 1)).items]
      }
      const pair = items.filter(v => [first, target].includes(v.version_number)).reverse()
      if (token !== request) return
      if (pair.length !== (first === target ? 1 : 2) || pair.some(v => new Date(v.submitted_at) > new Date(report.source_cutoff))) {
        errorMessage.value = '该批次没有指定版本或版本不连续。'
        return
      }
      if (first !== target && report.evolution) {
        const points = await getReviewDetails(detail.class_id, job, {kind:'points', submission_id:id, version_number:first})
        if (token !== request) return
        batchPoints.value = points.items
      }
      compared.value = pair
      batch.value = report
    }
    if (submission.value?.latest_version_number !== detail.latest_version_number) {
      comment.value = ''
      issues.value = []
    }
    submission.value = detail
    versions.value = items
    page.value = history.page
    totalPages.value = history.total_pages
    liveTime.value = new Date().toLocaleString('zh-CN')
    if (!historical && !target && detail.is_owner && start === 1 && items[1]?.version_number === detail.latest_version_number - 1) {
      compared.value = [items[1], detail.latest_version]
    }
  } catch (error: unknown) {
    if (token === request) errorMessage.value = getApiErrorMessage(error, '提交详情或对应批次不可用，请检查访问权限。')
  } finally { if (token === request) loading.value = false }
}

async function compare(version: SubmissionVersionResponse) {
  const id = submissionId.value
  const token = request
  comparisonError.value = ''
  try {
    let prior = versions.value.find(v => v.version_number === version.version_number - 1)
    if (!prior && page.value < totalPages.value && version === versions.value.at(-1)) {
      prior = (await listSubmissionVersions(id, page.value + 1)).items[0]
    }
    if (token !== request) return
    if (!prior || prior.version_number !== version.version_number - 1) {
      comparisonError.value = '缺少连续上一版，无法对照。'
      return
    }
    compared.value = [prior, version]
    await nextTick()
    document.getElementById('comparison')?.focus()
  } catch (e) {
    if (token === request) comparisonError.value = getApiErrorMessage(e, '上一版加载失败')
  }
}
async function review(decision: FeedbackDecision): Promise<void> {
  if (!canReview.value || !submission.value || !latest.value || saving.value || !comment.value.trim()) return
  const label = decision === 'accept' ? '确认通过' : '退回修改'
  try {
    await ElMessageBox.confirm(`评阅结论会固定到 V${latest.value.version_number}，确定${label}吗？`, label, { type: decision === 'accept' ? 'success' : 'warning' })
    saving.value = true
    await createFeedback(submissionId.value, latest.value.version_number, submission.value.revision,
      decision, comment.value.trim(), issues.value)
    issues.value = []
    comment.value = ''
    await loadPage(1)
    ElMessage.success(`已${label}`)
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getApiErrorMessage(error, '评阅失败'))
  } finally { saving.value = false }
}

async function detach(version: SubmissionVersionResponse): Promise<void> {
  if (saving.value) return
  try {
    await ElMessageBox.confirm('仅解除与私人项目的来源关联，已提交文字和项目标题快照仍会保留。', '解除项目关联', { type: 'warning' })
    saving.value = true
    await detachProjectReference(submissionId.value, version.version_number)
    await loadPage()
    ElMessage.success('已解除项目来源关联')
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getApiErrorMessage(error, '解除关联失败'))
  } finally { saving.value = false }
}

watch(() => route.fullPath, async () => {
  if (route.name !== 'campus-submission-detail') return
  submission.value = null
  comment.value = ''
  issues.value = []
  await loadPage(1)
  if (historyMode.value || !targetVersion.value || !latest.value) return
  const targetPage = Math.floor((latest.value.version_number - targetVersion.value) / 20) + 1
  if (targetPage > 1) await loadPage(targetPage)
  await nextTick()
  document.getElementById(`version-${targetVersion.value}`)?.focus()
}, {immediate:true})
</script>

<template>
  <div class="page-shell teaching-page">
    <nav class="work-heading review-nav">
      <RouterLink v-if="historyMode" :to="back">← 返回退回问题分布</RouterLink>
      <RouterLink v-else-if="submission" :to="`/campus/assignments/${submission.assignment_id}`">← 返回教学任务</RouterLink>
      <RouterLink to="/campus/submissions">{{ submission?.is_owner ? '我的提交' : '作业列表' }} →</RouterLink>
    </nav>
    <div v-if="errorMessage" class="inline-alert is-error" role="alert"><span>{{ errorMessage }}</span><button type="button" @click="loadPage()">重试</button></div>
    <div v-else-if="loading" class="teaching-detail-loading" role="status" aria-label="加载作业详情"><span /></div>
    <section v-else-if="submission && latest" class="work-sheet review">
      <header class="review-title">
        <h1>{{ submission.assignment_title }}</h1>
        <div class="work-heading">
          <strong>{{ submission.student_username }}</strong>
          <small>首次提交时的截止时间　{{ formatDate(submission.assignment_due_at) }}</small>
        </div>
      </header>
      <div v-if="historyMode && batch" class="case-info">
        <div>
          <strong>离线案例 · 只读</strong>　截止 {{ formatDate(batch.source_cutoff) }} · {{ batch.job_id }}
          <p>实时作业 · {{ liveTime }} 读取，最新 V{{ latest.version_number }} {{ statusLabels[latest.status] }}。下方判题和评语显示当前记录。</p>
        </div>
        <RouterLink v-if="submission.can_review" class="primary-command" :to="{ name:'campus-submission-detail', params:{submissionId} }">去评阅最新 V{{ latest.version_number }}</RouterLink>
      </div>
      <p v-if="comparisonError" class="inline-alert" role="alert">{{ comparisonError }}</p>
      <section v-if="compared.length" id="comparison" tabindex="-1" class="comparison" aria-label="版本对照">
        <div class="work-heading">
          <h2>{{ compared.length > 1 ? '相邻版本对照' : '原始提交' }}</h2>
          <button v-if="!historyMode" class="text-command" @click="compared = []">收起对照</button>
        </div>
        <p v-if="compared[0]?.practice_snapshot" class="task">{{ compared[0].practice_snapshot.task }}</p>
        <div v-if="historyMode && compared.length > 1" class="point-list">
          <strong>批次测试点</strong>
          <span v-if="!batchPoints.length">该批次没有可比较的同题测试点。</span>
          <span v-for="(point,i) in batchPoints" :key="i" :class="point.outcome">
            {{ point.test_id || '隐藏测试' }} · {{ batch?.knowledge?.[point.knowledge_id ?? ''] }} · {{ pairLabels[point.outcome ?? ''] }}
          </span>
        </div>
        <div v-else-if="compared.length > 1" class="point-list">
          <strong>公开测试点</strong>
          <span v-if="!changes.length">缺少同语言、同测试集的两版公开结果，暂时无法比较。</span>
          <span v-for="c in changes" :key="c.id" :class="{ fixed:c.before === 'wrong_answer' && c.now === 'passed' }">
            {{ c.id }} · {{ resultLabels[c.before] }} → {{ resultLabels[c.now] }}
          </span>
        </div>
        <div class="pair" :key="compared.at(-1)?.id">
          <article v-for="v in compared" :key="v.id">
            <div class="work-heading">
              <h3>V{{ v.version_number }} · {{ v.practice_snapshot ? languageLabel(v.practice_snapshot.language) : '成果说明' }}</h3>
              <time>{{ formatDate(v.submitted_at) }} 提交</time>
            </div>
            <pre v-if="v.practice_snapshot" class="work-code" tabindex="0" :aria-label="`V${v.version_number} 提交代码`"><code>{{ v.practice_snapshot.code }}</code></pre>
            <p>{{ v.summary }}</p>
            <p v-if="v.repository_url"><a :href="v.repository_url" target="_blank" rel="noopener noreferrer">{{ v.repository_url }} {{ v.repository_ref }}</a></p>
            <p v-if="cutoff && v.judge?.completed_at && new Date(v.judge.completed_at) > cutoff" class="work-muted">下方为批次截止后完成的判题，批次变化见上方。</p>
            <JudgeSummary v-if="v.judge" :judge="v.judge"/>
            <p v-else class="work-muted">该版本未进行正式判题</p>
            <aside v-if="v.feedback" class="feedback-result">
              <strong>{{ v.feedback.decision === 'return' ? '教师退回修改' : '教师确认通过' }}</strong>　
              <time>{{ formatDate(v.feedback.created_at) }}{{ cutoff && new Date(v.feedback.created_at) > cutoff ? ' · 批次截止后评阅' : '' }}</time>
              <div v-if="v.feedback.decision === 'return'" class="work-tags">
                <span v-for="issue in v.feedback.issues" :key="issue">{{ issueLabels[issue] }}</span>
                <span v-if="!v.feedback.issues.length">未分类</span>
              </div>
              <p>{{ v.feedback.comment }}</p>
            </aside>
            <p v-else class="work-muted">已提交，等待教师评阅</p>
          </article>
        </div>
      </section>
      <div v-if="submission.is_owner && compared.length" class="work-heading">
        <button v-if="latest.judge?.status === 'pending' || latest.judge?.status === 'running'" class="text-command" @click="loadPage()">刷新判题状态</button>
        <button class="text-command" @click="compared = []">查看全部提交与历次反馈</button>
        <RouterLink v-if="submission.can_submit_next" class="primary-command" :to="`/campus/assignments/${submission.assignment_id}`">返回任务提交新版本</RouterLink>
      </div>
      <div v-if="!historyMode && (!submission.is_owner || !compared.length)" class="review-layout" :class="{ 'can-review': canReview }">
        <section class="versions" aria-label="版本与反馈">
          <template v-for="(version, index) in visibleVersions" :key="version.id">
            <h2 v-if="index === 1" class="history-title">历次反馈</h2>
            <article :id="`version-${version.version_number}`" tabindex="-1" class="submission-version" :class="{ 'current-work': !index }">
              <div class="work-heading">
                <h2 v-if="!index">学生成果</h2>
                <strong class="work-status" :data-status="version.status">V{{ version.version_number }} · {{ statusLabels[version.status] }}</strong>
                <time :datetime="version.submitted_at">{{ formatDate(version.submitted_at) }} 提交</time>
              </div>
              <button v-if="version.version_number > 1 && (index || page === 1)" class="text-command" @click="compare(version)">与 V{{ version.version_number - 1 }} 对照</button>
              <JudgeSummary v-if="version.judge" :judge="version.judge" />
              <p v-else class="work-muted">该版本未进行正式判题</p>
              <button v-if="version.judge?.status === 'pending' || version.judge?.status === 'running'"
                class="text-command" :disabled="loading || saving" @click="loadPage()">刷新判题状态</button>
              <details :open="!index || version.version_number === targetVersion" class="version-copy">
                <summary v-if="index">查看 V{{ version.version_number }} 提交内容</summary>
                <summary v-else>{{ version.practice_snapshot ? '项目库原题与提交代码' : '成果说明' }}</summary>
                <div class="version-text">
                  <div v-if="version.practice_snapshot">
                    <p v-if="!index">{{ version.practice_snapshot.task }}</p>
                    <p>{{ languageLabel(version.practice_snapshot.language) }}<span v-if="version.practice_snapshot.attempt_no"> · 练习第 {{ version.practice_snapshot.attempt_no }} 版</span> · <code>{{ version.practice_snapshot.signature }}</code></p>
                    <pre class="work-code" tabindex="0" :aria-label="`V${version.version_number} 提交代码`"><code>{{ version.practice_snapshot.code }}</code></pre>
                  </div>
                  <p>{{ version.summary }}</p>
                  <dl v-if="version.repository_url || version.repository_ref || version.source_project_title">
                    <div v-if="version.repository_url"><dt>代码仓库</dt><dd><a :href="version.repository_url" target="_blank" rel="noopener noreferrer">{{ version.repository_url }} ↗</a></dd></div>
                    <div v-if="version.repository_ref"><dt>版本标识</dt><dd>{{ version.repository_ref }}</dd></div>
                    <div v-if="version.source_project_title"><dt>项目标题快照</dt><dd>{{ version.source_project_title }}</dd></div>
                  </dl>
                  <button v-if="submission.is_owner && version.has_project_reference" class="text-command danger-text-command" type="button" :disabled="saving" @click="detach(version)">解除项目关联</button>
                </div>
              </details>
              <aside v-if="version.feedback" class="feedback-result">
                <div class="work-heading">
                  <strong>{{ version.feedback.decision === 'accept' ? '教师确认通过' : '教师退回修改' }}</strong>
                  <time :datetime="version.feedback.created_at">{{ formatDate(version.feedback.created_at) }}</time>
                </div>
                <div v-if="version.feedback.decision === 'return'" class="work-tags">
                  <span v-for="issue in version.feedback.issues" :key="issue">{{ issueLabels[issue] }}</span>
                  <span v-if="!version.feedback.issues.length">未分类</span>
                </div>
                <p>{{ version.feedback.comment }}</p>
              </aside>
              <RouterLink v-if="!index && submission.is_owner && submission.can_submit_next" class="primary-command" :to="`/campus/assignments/${submission.assignment_id}`">返回任务提交新版本</RouterLink>
            </article>
          </template>
          <nav v-if="totalPages > 1" class="teaching-pagination" aria-label="提交版本分页">
            <button class="secondary-command compact-command" type="button" :disabled="page <= 1 || loading" @click="loadPage(page - 1)">上一页</button>
            <span>第 {{ page }} / {{ totalPages }} 页</span>
            <button class="secondary-command compact-command" type="button" :disabled="page >= totalPages || loading" @click="loadPage(page + 1)">下一页</button>
          </nav>
        </section>
        <aside v-if="canReview" class="review-rail" aria-labelledby="review-title">
          <h2 id="review-title">评阅 V{{ latest.version_number }}</h2>
          <p class="work-muted">意见与结论仅记入本版，提交后无法修改。</p>
          <label class="field">
            <span class="work-heading">反馈意见 <small aria-hidden="true">{{ comment.length }} / 4000</small></span>
            <textarea v-model="comment" required maxlength="4000" :disabled="saving" placeholder="写明通过依据，或指出需要修改的位置和建议" />
          </label>
          <fieldset :disabled="saving">
            <legend>退回原因 <span class="work-muted">退回时必选，可多选</span></legend>
            <div class="issue-grid">
              <label v-for="(name, key) in issueLabels" :key="key">
                <input v-model="issues" type="checkbox" :value="key" />{{ name }}
              </label>
            </div>
          </fieldset>
          <div class="form-actions">
            <button class="danger-command" type="button" :disabled="saving || !comment.trim() || !issues.length" @click="review('return')">退回修改</button>
            <button class="primary-command" type="button" :disabled="saving || !comment.trim() || !!issues.length" @click="review('accept')">确认通过</button>
          </div>
          <p class="work-muted" role="status">{{ saving ? '正在提交评阅…' : issues.length ? '如要通过，请取消所选退回原因。' : comment.trim() ? '选择问题可退回修改，未选择时可通过。' : '请填写意见后选择结论。' }}</p>
        </aside>
      </div>
    </section>
  </div>
</template>

<style scoped>
.case-info, .point-list { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 16px; padding: 12px 0; }
.case-info { justify-content: space-between; border-bottom: 1px solid var(--line); font-size: 13px; line-height: 1.8; }
.comparison { padding: 18px 0; border-bottom: 1px solid var(--line); scroll-margin-top: 96px; }
.comparison .task { margin-top: 8px; }
.comparison p { line-height: 1.7; white-space: pre-wrap; }
.point-list { font-size: 13px; }
.point-list span { padding: 4px 8px; background: var(--paper); border-radius: 4px; }
.point-list .fixed { color: #115138; background: #ddf3e8; }
.point-list .still_failed, .point-list .regressed { background: #fcf0dd; color: #7b430e; }
.pair { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 22px; margin-top: 10px; }
.pair article { min-width: 0; }
.pair article:only-child { grid-column: 1/-1; }
.pair h3 { font-size: 16px; }
.pair .work-code { min-height: 182px; }
.review .work-code, .pair .work-code { background: #14202c; color: #eef4fc; padding: 20px; border-radius: 9px; }
.pair .feedback-result { padding: 16px; margin-top: 12px; border-radius: 9px; background: #ebf5ef; }
@media (max-width: 800px) { .pair { grid-template-columns: minmax(0,1fr); } }
@media (prefers-reduced-motion: no-preference) {
  .pair { animation: reveal-copy 150ms ease-out; }
}

.review-nav { margin-bottom: 10px; font-size: 14px; }
.review-title { border-bottom: 1px solid var(--line); padding-bottom: 18px; }
.review-title .work-heading { justify-content: start; margin-top: 10px; gap: 6px 18px; }
.review-layout.can-review { display: grid; grid-template-columns: minmax(0, 1fr) minmax(340px, 35%); }
.review-rail { align-self: start; padding: 24px 0 0 var(--pad); display: grid; gap: 16px; }
.review-rail h2 + p { margin-top: -10px; }
.review-rail textarea { min-height: 170px; }
.review-rail fieldset { margin: 0; padding: 0; border: 0; min-width: 0; }
.review-rail legend { padding: 0; margin-bottom: 8px; font-weight: 700; }
.review-rail legend span { font-weight: 400; margin-left: 6px; }
.issue-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.issue-grid label { display: flex; gap: 8px; align-items: center; min-height: 40px; cursor: pointer; border: 1px solid var(--line); padding: 6px 10px; border-radius: 6px; }
.issue-grid input { margin: 0; width: 15px; height: 15px; accent-color: var(--mint-strong); }
.issue-grid label:has(:checked) { background: var(--blue-soft); border-color: var(--mint-strong); }
.review-rail button { flex: 1; padding-inline: 6px; }
.can-review .versions { min-width: 0; border-right: 1px solid var(--line); padding-right: var(--pad); }
.review .submission-version { scroll-margin-block: 104px; margin: 0; padding: 18px 0; }
.review .current-work { padding-top: 24px; }
.submission-version time { margin-left: auto; }
.submission-version .work-heading { gap: 6px 14px; }
.history-title, .submission-version + .submission-version { border-top: 1px solid var(--line); }
.history-title { padding-top: 22px; }
.version-copy { margin-top: 6px; }
.version-copy summary { cursor: pointer; padding: 9px 0; color: var(--mint-strong); width: fit-content; font-size: 13px; }
.version-text p, .feedback-result p { line-height: 1.9; white-space: pre-wrap; font-size: 15px; }
.version-text dl { margin: 16px 0 0; padding: 12px 0; border-top: 1px solid var(--line); font-size: 13px; }
.review .feedback-result { margin-top: 8px; padding: 14px 16px; border: none; border-radius: 9px; background: #ebf5ef; }
.feedback-result .work-tags, .review .feedback-result p { margin-top: 8px; }
.current-work .primary-command { margin-top: 16px; }
@media (min-width: 921px) and (min-height: 710px) {
  .review-rail { position: sticky; top: 86px; }
}
@media (max-width: 920px) {
  .review-layout.can-review { grid-template-columns: minmax(0, 1fr); }
  .can-review .versions { display: contents; }
  .can-review .current-work { order: -2; }
  .review-rail { order: -1; padding: 20px 0; border-top: 1px solid var(--line); }
  .issue-grid label, .version-copy summary { min-height: 44px; }
  .submission-version time { margin-left: 0; }
}
@media (prefers-reduced-motion: no-preference) {
  .issue-grid label { transition: background-color 150ms, border-color 150ms; }
  .version-copy[open] .version-text { animation: reveal-copy 180ms ease-out; }
  .current-work .version-text { animation: none; }
}
@keyframes reveal-copy { from { opacity: 0.45; transform: translateY(-3px); } }
</style>
