<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'

import UiIcon from '@/components/UiIcon.vue'
import JudgeSummary from '@/components/JudgeSummary.vue'
import { issueLabels } from '@/types/submission'
import '@/styles/submission-work.css'
import { getCampusMe } from '@/api/campus'
import { getApiErrorMessage } from '@/api/errors'
import { getPracticeSession, launchAssignmentPractice } from '@/api/practice'
import { languageLabel, type PracticeAttempt } from '@/types/practice'
import { listProjects } from '@/api/projects'
import { listAssignmentSubmissions, submitAssignment } from '@/api/submissions'
import {
  archiveTeachingAssignment,
  closeTeachingAssignment,
  getTeachingAssignment,
  publishTeachingAssignment,
  updateTeachingAssignment,
} from '@/api/teaching'
import type { TeachingAssignmentResponse } from '@/types/teaching'
import type { ProjectResponse } from '@/types/project'
import type { SubmissionResponse } from '@/types/submission'

const route = useRoute()
const router = useRouter()
const attached = ref<PracticeAttempt | null>(null)
const exerciseId = computed(() => assignment.value?.source_project_snapshot?.practice_template_id)
const assignmentId = Number(route.params.assignmentId)
const assignment = ref<TeachingAssignmentResponse | null>(null)
const loading = ref(true)
const saving = ref(false)
const errorMessage = ref<string | null>(null)
const editing = ref(false)
const title = ref('')
const instructions = ref('')
const objectives = ref('')
const criteria = ref('')
const dueAt = ref('')
const campusRole = ref<'student' | 'teacher' | 'administrator' | null>(null)
const submissionTotal = ref(0)
const submissions = ref<SubmissionResponse[]>([])
const projects = ref<ProjectResponse[]>([])
const submissionSummary = ref('')
const repositoryUrl = ref('')
const repositoryRef = ref('')
const sourceProjectId = ref<number | null>(null)
const requestKey = ref(crypto.randomUUID().replaceAll('-', ''))

const isDraft = computed(() => assignment.value?.status === 'draft')
const ownSubmission = computed(() => submissions.value.find((item) => item.is_owner) ?? null)
const canSubmit = computed(() => {
  if (campusRole.value !== 'student' || assignment.value?.status !== 'published') return false
  if (!assignment.value.due_at || Date.now() >= new Date(assignment.value.due_at).getTime()) return false
  return !ownSubmission.value || ownSubmission.value.can_submit_next
})

function formatDate(value: string | null): string {
  if (!value) return '未设置'
  return new Intl.DateTimeFormat('zh-CN', { dateStyle: 'long', timeStyle: 'short' }).format(new Date(value))
}

function toLocalDateTime(value: string | null): string {
  if (!value) return ''
  const date = new Date(value)
  const offset = date.getTimezoneOffset() * 60_000
  return new Date(date.getTime() - offset).toISOString().slice(0, 16)
}

function fillForm(value: TeachingAssignmentResponse): void {
  title.value = value.title
  instructions.value = value.instructions
  objectives.value = value.learning_objectives.join('\n')
  criteria.value = value.acceptance_criteria.join('\n')
  dueAt.value = toLocalDateTime(value.due_at)
}

async function loadAssignment(): Promise<void> {
  loading.value = true
  errorMessage.value = null
  try {
    const [value, campus] = await Promise.all([getTeachingAssignment(assignmentId), getCampusMe()])
    assignment.value = value
    campusRole.value = campus.membership?.role ?? null
    fillForm(value)
    const result = await listAssignmentSubmissions(assignmentId)
    submissionTotal.value = result.total
    submissions.value = result.items
    if (campusRole.value === 'student') {
      if (!exerciseId.value) {
        projects.value = (await listProjects({ page: 1, pageSize: 100 })).items
      } else if (canSubmit.value && typeof route.query.session === 'string' && route.query.attempt) {
        const session = await getPracticeSession(route.query.session)
        if (session.template_id === exerciseId.value && session.template_version === value.source_project_snapshot?.template_version) {
          attached.value = session.attempts.find(item => item.id === route.query.attempt) ?? null
        }
        if (!attached.value) ElMessage.warning('未找到对应版本，请重新进入本题选择代码。')
      }
    }
  } catch (error: unknown) {
    errorMessage.value = getApiErrorMessage(error, '任务详情加载失败')
  } finally { loading.value = false }
}

async function openExercise(): Promise<void> {
  if (saving.value || !canSubmit.value) return
  saving.value = true
  try {
    const item = await launchAssignmentPractice(assignmentId)
    await router.push({ name: 'project-practice', params: { id: item.project_id },
      query: { session: item.session_id, assignment: assignmentId, edit: '1' } })
  } catch (error) {
    ElMessage.error(getApiErrorMessage(error, '无法打开作业练习'))
  } finally { saving.value = false }
}

async function submitWork(): Promise<void> {
  if (!assignment.value || !canSubmit.value || saving.value) return
  saving.value = true
  try {
    const saved = await submitAssignment(assignmentId, {
      practice_attempt_id: attached.value?.id,
      request_key: requestKey.value,
      expected_latest_version: ownSubmission.value?.latest_version_number ?? 0,
      summary: submissionSummary.value.trim() || (attached.value ? `已提交练习第 ${attached.value.attempt_no} 版代码（${languageLabel(attached.value.language)}）。` : ''),
      repository_url: repositoryUrl.value.trim() || null,
      repository_ref: repositoryRef.value.trim() || null,
      source_project_id: sourceProjectId.value,
    })
    submissions.value = [saved]
    if (attached.value) {
      attached.value = null
      await router.replace({ query: {} })
    }
    submissionSummary.value = ''
    repositoryUrl.value = ''
    repositoryRef.value = ''
    sourceProjectId.value = null
    requestKey.value = crypto.randomUUID().replaceAll('-', '')
    ElMessage.success(ownSubmission.value?.latest_version_number === 1 ? '成果已提交' : '新版本已提交')
  } catch (error: unknown) {
    ElMessage.error(getApiErrorMessage(error, '成果提交失败'))
  } finally { saving.value = false }
}

function lines(value: string): string[] {
  return value.split(/\r?\n/).map((item) => item.trim()).filter(Boolean)
}

async function saveAssignment(): Promise<void> {
  if (!assignment.value || saving.value || !dueAt.value) return
  saving.value = true
  try {
    const input = isDraft.value
      ? {
          expected_revision: assignment.value.revision,
          title: title.value.trim(),
          instructions: instructions.value.trim(),
          learning_objectives: lines(objectives.value),
          acceptance_criteria: lines(criteria.value),
          due_at: new Date(dueAt.value).toISOString(),
        }
      : { expected_revision: assignment.value.revision, due_at: new Date(dueAt.value).toISOString() }
    assignment.value = await updateTeachingAssignment(assignmentId, input)
    fillForm(assignment.value)
    editing.value = false
    ElMessage.success(isDraft.value ? '任务草稿已更新' : '截止时间已延长')
  } catch (error: unknown) {
    ElMessage.error(getApiErrorMessage(error, '任务保存失败'))
  } finally { saving.value = false }
}

async function transition(action: 'publish' | 'close' | 'archive'): Promise<void> {
  if (!assignment.value || saving.value) return
  const labels = { publish: '发布', close: '关闭', archive: '归档' }
  try {
    await ElMessageBox.confirm(`确定${labels[action]}这个教学任务吗？`, `${labels[action]}任务`, { type: action === 'publish' ? 'info' : 'warning' })
    saving.value = true
    const handlers = { publish: publishTeachingAssignment, close: closeTeachingAssignment, archive: archiveTeachingAssignment }
    assignment.value = await handlers[action](assignmentId, assignment.value.revision)
    fillForm(assignment.value)
    editing.value = false
    ElMessage.success(`任务已${labels[action]}`)
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getApiErrorMessage(error, `任务${labels[action]}失败`))
  } finally { saving.value = false }
}

onMounted(() => void loadAssignment())
</script>

<template>
  <div class="page-shell teaching-page">
    <RouterLink v-if="assignment" class="back-link" :to="`/campus/classes/${assignment.class_id}`">← 返回班级</RouterLink>
    <div v-if="errorMessage" class="inline-alert is-error" role="alert"><span>{{ errorMessage }}</span><button type="button" @click="loadAssignment">重试</button></div>
    <div v-if="loading" class="teaching-detail-loading"><span v-for="index in 3" :key="index" /></div>
    <article v-else-if="assignment" class="assignment-detail">
      <header class="assignment-detail__header">
        <div><span class="status-chip">{{ { draft: '草稿', published: '已发布', closed: '已关闭', archived: '已归档' }[assignment.status] }}</span><h1>{{ assignment.title }}</h1><p>修订 v{{ assignment.revision }} · 更新于 {{ formatDate(assignment.updated_at) }}</p></div>
        <div class="form-actions">
          <button v-if="assignment.can_edit" class="secondary-command" type="button" @click="editing = !editing">{{ editing ? '取消编辑' : assignment.status === 'draft' ? '编辑草稿' : '延长截止时间' }}</button>
          <button v-if="assignment.can_publish" class="primary-command" type="button" :disabled="saving" @click="transition('publish')">发布任务</button>
          <button v-if="assignment.can_close" class="danger-command" type="button" :disabled="saving" @click="transition('close')">关闭任务</button>
          <button v-if="assignment.can_archive" class="danger-command" type="button" :disabled="saving" @click="transition('archive')">归档任务</button>
        </div>
      </header>

      <form v-if="editing" class="teaching-panel form-grid" @submit.prevent="saveAssignment">
        <label v-if="isDraft" class="field field-span-2"><span>任务标题</span><input v-model.trim="title" :readonly="!!exerciseId" required minlength="2" maxlength="160" /></label>
        <label v-if="isDraft" class="field field-span-2"><span>任务说明</span><textarea v-model.trim="instructions" :readonly="!!exerciseId" required minlength="10" maxlength="20000" /></label>
        <label v-if="isDraft" class="field"><span>学习目标（每行一项）</span><textarea v-model="objectives" required /></label>
        <label v-if="isDraft" class="field"><span>交付要求（每行一项）</span><textarea v-model="criteria" required /></label>
        <label class="field"><span>截止时间（本地时区）</span><input v-model="dueAt" type="datetime-local" required /></label>
        <div class="form-actions field-span-2"><button class="primary-command" type="submit" :disabled="saving">{{ saving ? '正在保存' : '保存修改' }}</button></div>
      </form>

      <section class="work-sheet task-brief">
        <div class="work-heading">
          <h2>{{ exerciseId ? '项目库原题' : '任务说明' }}</h2>
          <span class="work-muted">截止时间（本地）　<strong>{{ formatDate(assignment.due_at) }}</strong></span>
        </div>
        <p>{{ assignment.instructions }}</p>
        <div class="requirements">
          <section v-if="assignment.learning_objectives.length">
            <strong>学习目标</strong>
            <ol><li v-for="item in assignment.learning_objectives" :key="item">{{ item }}</li></ol>
          </section>
          <section v-if="assignment.acceptance_criteria.length">
            <strong>交付要求</strong>
            <ol><li v-for="item in assignment.acceptance_criteria" :key="item">{{ item }}</li></ol>
          </section>
        </div>
        <details v-if="assignment.source_project_snapshot && !exerciseId" class="assignment-snapshot">
          <summary>项目模板快照 · {{ assignment.source_project_snapshot.name }}</summary>
          <p>{{ assignment.source_project_snapshot.description || '未填写项目说明。' }}</p>
          <small>采集于 {{ formatDate(String(assignment.source_project_snapshot.captured_at)) }}</small>
        </details>
      </section>

      <section v-if="campusRole === 'student'" class="work-sheet my-work">
        <div class="work-heading">
          <h2>{{ ownSubmission ? `我的成果 · V${ownSubmission.latest_version_number}` : '我的成果' }}</h2>
          <RouterLink v-if="ownSubmission" :to="`/campus/submissions/${ownSubmission.id}`">查看版本与反馈 →</RouterLink>
        </div>
        <div v-if="ownSubmission" class="submitted-copy">
          <div class="work-heading">
            <strong class="work-status" :data-status="ownSubmission.latest_version.status">{{ { submitted: '待教师评阅', returned: '已退回修改', accepted: '已通过' }[ownSubmission.latest_version.status] }}</strong>
            <time :datetime="ownSubmission.latest_version.submitted_at">{{ formatDate(ownSubmission.latest_version.submitted_at) }} 提交</time>
          </div>
          <p>{{ ownSubmission.latest_version.summary }}</p>
          <JudgeSummary v-if="ownSubmission.latest_version.judge" :judge="ownSubmission.latest_version.judge" />
          <p v-else-if="exerciseId" class="work-muted">该版本未进行正式判题</p>
          <aside v-if="ownSubmission.latest_version.feedback">
            <strong>教师意见</strong>
            <div v-if="ownSubmission.latest_version.feedback.decision === 'return'" class="work-tags">
              <span v-for="issue in ownSubmission.latest_version.feedback.issues" :key="issue">{{ issueLabels[issue] }}</span>
              <span v-if="!ownSubmission.latest_version.feedback.issues.length">未分类</span>
            </div>
            <p>{{ ownSubmission.latest_version.feedback.comment }}</p>
          </aside>
        </div>
        <div v-if="exerciseId && canSubmit" class="exercise-launch work-heading">
          <span>{{ attached ? '确认下方代码后提交，教师只会看到这一版。' : '在实践工作台完成原题，保存后选择要交的代码。' }}</span>
          <button type="button" :class="attached ? 'secondary-command' : 'primary-command'" :disabled="saving" @click="openExercise">
            {{ attached ? '继续编辑' : ownSubmission ? '修改代码' : '开始做题' }}
          </button>
        </div>
        <form v-if="canSubmit && (!exerciseId || attached)" class="form-grid submission-form" @submit.prevent="submitWork">
          <div v-if="attached" class="field-span-2">
            <strong>代码预览 · 练习第 {{ attached.attempt_no }} 版 · {{ languageLabel(attached.language) }}</strong>
            <pre class="work-code" tabindex="0"><code>{{ attached.code }}</code></pre>
          </div>
          <label class="field field-span-2"><span>V{{ (ownSubmission?.latest_version_number ?? 0) + 1 }} 成果说明{{ attached ? '（可选）' : '' }}</span><textarea v-model="submissionSummary" :required="!attached" minlength="1" maxlength="8000" placeholder="说明完成内容、运行方法和已知问题" /></label>
          <label v-if="!exerciseId" class="field"><span>仓库链接（可选）</span><input v-model.trim="repositoryUrl" type="url" maxlength="1024" placeholder="https://github.com/user/repository" /></label>
          <label v-if="!exerciseId" class="field"><span>代码版本（可选）</span><input v-model.trim="repositoryRef" maxlength="100" placeholder="main、标签或提交标识" /></label>
          <label v-if="!exerciseId" class="field field-span-2"><span>关联本人项目（可选）</span><select v-model="sourceProjectId"><option :value="null">不关联</option><option v-for="project in projects" :key="project.id" :value="project.id">{{ project.name }}</option></select></label>
          <div class="form-actions field-span-2"><button class="primary-command" type="submit" :disabled="saving">{{ saving ? '正在提交' : ownSubmission ? '提交新版本' : '提交成果' }}</button></div>
        </form>
        <div v-else-if="!ownSubmission && !canSubmit" class="teaching-note">任务尚未发布、已截止或当前不可提交。</div>
      </section>

      <section v-else-if="campusRole === 'teacher'" class="work-sheet">
        <header class="work-heading">
          <h2>学生成果 <small>共 {{ submissionTotal }} 份</small></h2>
          <div class="form-actions">
            <RouterLink :to="`/campus/classes/${assignment.class_id}/review-metrics?assignment=${assignment.id}`">退回问题分布</RouterLink>
            <RouterLink to="/campus/submissions">待评阅作业 →</RouterLink>
          </div>
        </header>
        <div v-if="submissions.length" class="work-list">
          <div class="work-line work-columns">
            <span>提交人与成果摘要</span><span>版本</span><span>评阅状态</span><span>提交时间</span>
          </div>
          <RouterLink v-for="item in submissions" :key="item.id" :to="`/campus/submissions/${item.id}`" class="work-line">
            <div><strong>{{ item.student_username }}</strong><p class="work-preview">{{ item.latest_version.summary }}</p></div>
            <b class="work-version">V{{ item.latest_version_number }}</b>
            <span class="work-status" :data-status="item.latest_version.status">{{ { submitted: '待评阅', returned: '已退回', accepted: '已通过' }[item.latest_version.status] }}</span>
            <time :datetime="item.latest_version.submitted_at">{{ new Date(item.latest_version.submitted_at).toLocaleString('sv-SE', { dateStyle: 'short', timeStyle: 'short' }) }}</time>
            <UiIcon name="arrow" />
          </RouterLink>
          <p v-if="submissionTotal > submissions.length" class="work-muted">仅显示前 {{ submissions.length }} 份，可在作业列表查看全部提交。</p>
        </div>
        <p v-else class="work-empty">还没有学生提交成果。</p>
      </section>
    </article>
  </div>
</template>

<style scoped>
.assignment-detail__header h1 { font-size: clamp(22px, 2.4vw, 32px); line-height: 1.35; overflow-wrap: anywhere; }
.assignment-detail__header p { font-size: 13px; }
.task-brief .work-muted strong { color: var(--ink); font-variant-numeric: tabular-nums; }
.task-brief p { margin-top: 12px; line-height: 1.85; white-space: pre-wrap; font-size: 16px; }
.requirements { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 310px), 1fr)); gap: 16px; margin-top: 16px; border-top: 1px solid var(--line); padding-top: 16px; }
.requirements ol { padding-left: 20px; line-height: 1.75; margin: 6px 0 0; }
.assignment-snapshot { margin-top: 16px; }
.assignment-snapshot summary { cursor: pointer; color: var(--mint-strong); }
.exercise-launch { margin-top: 18px; padding-top: 16px; border-top: 1px solid var(--line); }
.my-work .field-span-2 { min-width: 0; }
.my-work .submission-form, .submitted-copy { border-top: 1px solid var(--line); margin-top: 16px; padding-top: 16px; }
.submitted-copy p { line-height: 1.8; white-space: pre-wrap; margin-top: 8px; }
.submitted-copy aside { margin-top: 14px; padding: 14px; background: var(--paper); }
.submitted-copy .work-tags { margin-top: 8px; }
</style>
