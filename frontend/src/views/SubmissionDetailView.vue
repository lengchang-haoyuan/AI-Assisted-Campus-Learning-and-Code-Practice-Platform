<script setup lang="ts">
import { languageLabel } from '@/types/practice'
import JudgeSummary from '@/components/JudgeSummary.vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRoute } from 'vue-router'

import { getApiErrorMessage } from '@/api/errors'
import { createFeedback, detachProjectReference, getSubmission, listSubmissionVersions } from '@/api/submissions'
import '@/styles/submission-work.css'
import { issueLabels } from '@/types/submission'
import type { ReviewIssue, FeedbackDecision, SubmissionResponse, SubmissionVersionResponse } from '@/types/submission'

const route = useRoute()
const targetVersion = Number(route.query.version)
const submissionId = Number(route.params.submissionId)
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
  if (!Number.isInteger(submissionId) || submissionId < 1) {
    errorMessage.value = '提交地址无效'
    loading.value = false
    return
  }
  loading.value = true
  errorMessage.value = null
  try {
    const [detail, history] = await Promise.all([getSubmission(submissionId), listSubmissionVersions(submissionId, targetPage)])
    if (submission.value && submission.value.latest_version_number !== detail.latest_version_number) {
      comment.value = ''
      issues.value = []
    }
    submission.value = detail
    versions.value = history.items
    page.value = history.page
    totalPages.value = history.total_pages
  } catch (error: unknown) {
    errorMessage.value = getApiErrorMessage(error, '提交详情加载失败')
  } finally { loading.value = false }
}

async function review(decision: FeedbackDecision): Promise<void> {
  if (!submission.value?.can_review || !latest.value || saving.value || !comment.value.trim()) return
  const label = decision === 'accept' ? '确认通过' : '退回修改'
  try {
    await ElMessageBox.confirm(`评阅结论会固定到 V${latest.value.version_number}，确定${label}吗？`, label, { type: decision === 'accept' ? 'success' : 'warning' })
    saving.value = true
    await createFeedback(submissionId, latest.value.version_number, submission.value.revision,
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
    await detachProjectReference(submissionId, version.version_number)
    await loadPage()
    ElMessage.success('已解除项目来源关联')
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getApiErrorMessage(error, '解除关联失败'))
  } finally { saving.value = false }
}

onMounted(async () => {
  await loadPage()
  if (!Number.isInteger(targetVersion) || targetVersion < 1 || !latest.value) return
  const targetPage = Math.floor((latest.value.version_number - targetVersion) / 20) + 1
  if (targetPage > 1) await loadPage(targetPage)
  await nextTick()
  document.getElementById(`version-${targetVersion}`)?.focus()
})
</script>

<template>
  <div class="page-shell teaching-page">
    <nav class="work-heading review-nav">
      <RouterLink v-if="submission" :to="`/campus/assignments/${submission.assignment_id}`">← 返回教学任务</RouterLink>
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
      <div class="review-layout" :class="{ 'can-review': submission.can_review }">
        <section class="versions" aria-label="版本与反馈">
          <template v-for="(version, index) in visibleVersions" :key="version.id">
            <h2 v-if="index === 1" class="history-title">历次反馈</h2>
            <article :id="`version-${version.version_number}`" tabindex="-1" class="submission-version" :class="{ 'current-work': !index }">
              <div class="work-heading">
                <h2 v-if="!index">学生成果</h2>
                <strong class="work-status" :data-status="version.status">V{{ version.version_number }} · {{ statusLabels[version.status] }}</strong>
                <time :datetime="version.submitted_at">{{ formatDate(version.submitted_at) }} 提交</time>
              </div>
              <JudgeSummary v-if="version.judge" :judge="version.judge" />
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
        <aside v-if="submission.can_review" class="review-rail" aria-labelledby="review-title">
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
.review .feedback-result { margin-top: 8px; padding: 14px 16px; border: none; background: var(--paper); }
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
