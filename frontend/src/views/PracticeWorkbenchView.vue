<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { usePracticeWorkbench } from '@/composables/usePracticeWorkbench'
import { availableActions, canSubmit, isGuidance, parseSubmission, PRACTICE_STATUS } from '@/domain/practice'
import { listAssignmentSubmissions } from '@/api/submissions'
import type { SubmissionResponse } from '@/types/submission'
import DraftComparison from '@/components/DraftComparison.vue'
import PracticePythonEditor from '@/components/PracticePythonEditor.vue'
import PracticeFeedbackPanel from '@/components/PracticeFeedbackPanel.vue'
import { languageLabel, type PracticeAction, type PracticeLanguage } from '@/types/practice'
import '@/styles/practice-workbench.css'

const route = useRoute(), router = useRouter(), auth = useAuthStore()
const w = usePracticeWorkbench()
const CodeEditor = defineAsyncComponent(() => import('@/components/PythonCodeEditor.vue'))
const assignmentId = computed(() => Number(route.query.assignment) || null)
const { project, context, templates, session, history, page, loading, localBusy, modelBusy, error, notice, selectedAttemptId, selectedAttempt, selectedCurrent } = w
const previous = ref<SubmissionResponse>()
const historyUnavailable = ref(false)
watch([assignmentId, () => session.value?.id], async ([id, sessionId], _, onCleanup) => {
  previous.value = undefined
  historyUnavailable.value = false
  if (!id || !sessionId) return
  let active = true
  onCleanup(() => { active = false })
  try {
    const page = await listAssignmentSubmissions(id)
    if (!active) return
    const task = session.value?.template
    previous.value = page.items.find(row => {
      const snapshot = row.latest_version.practice_snapshot
      return row.is_owner && row.assignment_id === id && snapshot && task &&
        snapshot.template_id === task.template_id && snapshot.template_version === task.template_version
    })
  } catch {
    if (active) historyUnavailable.value = true
  }
}, { immediate: true })
const code = ref(''), output = ref(''), selfStatement = ref('unset'), editing = ref(false), reviewed = ref(false)
const formError = ref<string | null>(null), copyNotice = ref<string | null>(null)
const declarationReset = ref(false)
const language = ref<PracticeLanguage>('python')
const drafts = ref<Partial<Record<PracticeLanguage, string>>>({})
const displayLanguage = computed(() => editing.value ? language.value : selectedAttempt.value?.language ?? 'python')
function originalCode(lang: PracticeLanguage) {
  const current = session.value?.current_attempt
  if (current && (current.language ?? 'python') === lang) return current.code
  const task = session.value?.template
  return task?.languages?.[lang].starter_code ?? task?.starter_code ?? ''
}
const dirty = computed(() => Object.keys(drafts.value).length > 0 || (editing.value &&
  (code.value !== originalCode(language.value) || Boolean(output.value.trim()) || selfStatement.value !== 'unset')))
const actions = computed(() => session.value ? availableActions(session.value) : [])
const busy = computed(() => localBusy.value || modelBusy.value || loading.value)
const oldContext = computed(() => session.value && context.value && session.value.context_version !== context.value.version)
// 保留与历史实验逐字对应的 1.0 模板，只更新页面上的运行说明。
const taskText = computed(() => session.value?.template.task.replace(
  '平台仅静态评审，不运行学生代码。', '可在浏览器自测，服务端仅做静态评审。',
))
const helpResult = computed(() => {
  if (session.value?.model_request?.status !== 'completed') return null
  const value = session.value.current_step_key === 'understand' || selectedCurrent.value ? session.value.active_result : null
  return isGuidance(value) ? value : null
})
const fakeAdvice = computed(() => Boolean(session.value?.model_request?.provider === 'fake' && selectedAttempt.value?.feedback.ai_static_review?.ai_request_id === session.value.model_request.id))
const selectedIndex = ref(0)
const selectedTemplate = computed(() => templates.value[selectedIndex.value])
watch(templates, () => {
  selectedIndex.value = Math.max(0, templates.value.findIndex(t => t.template_id === project.value?.practice_template_id))
})
watch(() => session.value?.id, () => {
  const index = templates.value.findIndex(t => t.template_id === session.value?.template_id && t.template_version === session.value.template_version)
  if (index >= 0) selectedIndex.value = index
  if (session.value && route.query.edit === '1' && canSubmit(session.value)) edit()
})
const canCreate = computed(() => selectedTemplate.value && context.value && !context.value.is_stale && !busy.value && !editing.value)
function time(value: string): string { return new Date(value).toLocaleString('zh-CN', { hour12: false }) }
function resetEditor(): void {
  editing.value = false
  code.value = ''
  output.value = ''
  selfStatement.value = 'unset'
  declarationReset.value = false
  reviewed.value = false
  formError.value = copyNotice.value = null
}
watch(code, () => {
  if (!editing.value) return
  formError.value = null
  if (!output.value && selfStatement.value === 'unset') return
  output.value = ''
  selfStatement.value = 'unset'
  declarationReset.value = true
}, { flush: 'sync' })
watch([() => route.params.id, () => route.query.session, () => auth.token], () => {
  drafts.value = {}
  resetEditor()
  void w.load(auth.token ? Number(route.params.id) : 0, typeof route.query.session === 'string' ? route.query.session : undefined)
}, { immediate: true })
watch(() => session.value?.current_attempt?.id, () => { reviewed.value = false })
watch(selectedAttemptId, () => { reviewed.value = false; copyNotice.value = null })
function allowLeave(): boolean { return !dirty.value || window.confirm('这份代码草稿尚未提交。离开会丢弃本页草稿，已保存的提交和会话会保留。继续离开？') }
onBeforeRouteLeave(allowLeave)
onBeforeRouteUpdate((to, from) => (to.params.id === from.params.id && to.query.session === from.query.session) || allowLeave())
async function create(): Promise<void> {
  if (!canCreate.value) return
  const value = await w.create(selectedTemplate.value)
  if (value) await router.replace({ query: { ...route.query, session: value.id, edit: '1' } })
}
function switchLanguage(event: Event): void {
  const select = event.target as HTMLSelectElement
  if (code.value !== originalCode(language.value)) drafts.value[language.value] = code.value
  language.value = select.value === 'java' ? 'java' : 'python'
  code.value = drafts.value[language.value] ?? originalCode(language.value)
  delete drafts.value[language.value]
  output.value = ''
  selfStatement.value = 'unset'
  declarationReset.value = false
}
function edit(): void {
  language.value = session.value?.current_attempt?.language ?? 'python'
  code.value = drafts.value[language.value] ?? originalCode(language.value)
  delete drafts.value[language.value]
  output.value = ''
  selfStatement.value = 'unset'
  declarationReset.value = false
  editing.value = true; reviewed.value = false; formError.value = null
}
async function submit(): Promise<void> {
  formError.value = null
  try {
    const declared = parseSubmission(code.value, output.value)
    if (await w.submit({ language: language.value, code: code.value, declared_output: declared, self_statement: selfStatement.value === 'unset' ? null : selfStatement.value === 'true' })) {
      resetEditor()
      if (route.query.edit) await router.replace({ query: { ...route.query, edit: undefined } })
    }
  } catch (cause: unknown) { formError.value = cause instanceof Error ? cause.message : '提交材料格式无效。' }
}
async function act(kind: PracticeAction): Promise<void> {
  if (kind === 'confirm' && !reviewed.value) return
  if (['start', 'hint', 'explain', 'review', 'continue'].includes(kind) && !window.confirm('这会明确请求一次 AI 帮助，并可能产生模型用量。继续？')) return
  await w.action(kind)
  if (kind === 'confirm') reviewed.value = false
}
async function copy(): Promise<void> {
  const item = selectedAttempt.value
  if (!item) return
  try { await navigator.clipboard.writeText(item.code); if (selectedAttempt.value?.id === item.id) copyNotice.value = `已复制提交 ${item.attempt_no} 的代码。` }
  catch { copyNotice.value = '复制失败，请在代码区域选择文本后手动复制。' }
}
</script>

<template>
  <section class="page-shell practice-page" :class="{ 'is-editing': editing }">
    <RouterLink v-if="assignmentId" class="back-link" :to="`/campus/assignments/${assignmentId}`">← 返回班级作业</RouterLink>
    <RouterLink v-else class="back-link" :to="`/projects/${route.params.id}/ai`">练习资料</RouterLink>
    <RouterLink v-if="project?.practice_template_id" class="back-link" to="/projects">返回项目库</RouterLink>
    <header class="page-header"><div><h1>{{ editing && session ? session.template.title : (project?.name ?? '项目') + ' · 实践工作台' }}</h1><p>Python 本地自测只运行公开样例。保存后选定一版，回到作业确认提交，再查看正式判题和教师评阅。</p></div></header>
    <div v-if="loading && !project" class="practice-loading" role="status">正在载入本人实践记录…</div>
    <p v-if="error" class="inline-alert is-error" role="alert">{{ error }}<button type="button" class="text-command" @click="w.load(Number(route.params.id), typeof route.query.session === 'string' ? route.query.session : undefined)">重新载入</button></p>
    <p v-if="notice" class="practice-notice" role="status">{{ notice }}</p>
    <template v-if="project">
      <details class="session-fold" :open="!editing">
        <summary>实践历史与会话</summary>
        <section class="practice-session-bar" aria-label="实践会话选择">
        <label class="field"><span>实践历史</span><select :value="session?.id ?? ''" :disabled="busy" @change="router.push({ query: { assignment: route.query.assignment, session: ($event.target as HTMLSelectElement).value } })"><option v-if="!history.length && !session" value="">暂无会话</option><option v-if="session && !history.some(item => item.id === session?.id)" :value="session.id">当前打开的会话（不在本页）</option><option v-for="item in history" :key="item.id" :value="item.id">{{ item.template.title }} v{{ item.template_version }} · {{ time(item.created_at) }} · {{ PRACTICE_STATUS[item.status] }} · 资料 v{{ item.context_version }}</option></select></label>
        <div class="practice-actions"><button class="secondary-command" :disabled="busy || page === 1" @click="w.historyPage(page - 1)">上一页</button><button class="secondary-command" :disabled="busy || history.length < 20" @click="w.historyPage(page + 1)">下一页</button></div>
        </section>
      </details>
      <section v-if="!project.practice_template_id || !session || session.status === 'completed' || session.status === 'cancelled'" class="practice-session-bar" aria-label="新建实践">
        <label v-if="!project.practice_template_id" class="field"><span>选择新实践题目</span>
          <select v-model="selectedIndex" :disabled="busy || editing">
            <option v-for="(task, index) in templates" :key="task.template_id + task.template_version" :value="index">
              {{ task.title }} · v{{ task.template_version }}
            </option>
          </select>
        </label>
        <button class="primary-command" :disabled="!canCreate" @click="create">创建新实践</button>
      </section>
      <p v-if="!context || context.is_stale" class="practice-notice">新实践需要已保存、与项目一致的资料。<RouterLink :to="`/projects/${project.id}/ai`">前往项目准备</RouterLink>。已有实践保留原快照。</p>
      <p v-if="oldContext" class="practice-notice">本次实践使用资料 v{{ session?.context_version }}，项目最新为 v{{ context?.version }}。可以继续原任务，或另建会话；原提交不会重置。</p>
      <section v-if="!session" class="practice-paper practice-empty">
        <template v-if="selectedTemplate">
          <h2>{{ selectedTemplate.title }}</h2><code>{{ selectedTemplate.function_signature }}</code>
          <p>{{ selectedTemplate.task.replace('平台仅静态评审，不运行学生代码。', '') }}</p>
        </template>
        <p v-else>暂无可选题目。</p>
      </section>
      <template v-else>
        <section v-if="!editing" class="practice-target" aria-label="当前目标与下一动作"><div><h2>{{ session.template.title }}</h2><p>{{ session.template.steps.find(item => item.step_key === session?.current_step_key)?.goal }}</p></div><span class="practice-status">{{ PRACTICE_STATUS[session.status] }}</span></section>
        <ol v-if="!editing" class="practice-steps" aria-label="操作步骤"><li :aria-current="session.current_step_key === 'understand' ? 'step' : undefined">理解题目</li><li :aria-current="session.current_step_key === 'implement' && session.status !== 'completed' ? 'step' : undefined">自行实现与审阅</li><li :aria-current="session.status === 'completed' ? 'step' : undefined">本次实践结束</li></ol>
        <div class="practice-layout">
          <section class="practice-task practice-paper" aria-labelledby="practice-task-title">
            <h2 id="practice-task-title">题目要求</h2>
            <code>{{ session.template.languages?.[displayLanguage].signature ?? session.template.function_signature }}</code>
            <p>{{ taskText }}</p>
            <div v-if="previous" class="last-review">
              <RouterLink :to="`/campus/submissions/${previous.id}`">上次提交 V{{ previous.latest_version_number }} · {{ previous.latest_version.status === 'returned' ? '退回修改' : previous.latest_version.status === 'accepted' ? '已通过' : '待评阅' }} →</RouterLink>
              <p v-if="previous.latest_version.feedback">教师评语 · {{ previous.latest_version.feedback.comment }}</p>
              <small v-if="previous.latest_version.judge?.status === 'completed'">正式判题 · 通过 {{ previous.latest_version.judge.passed }} / {{ previous.latest_version.judge.total }}</small>
              <small v-else-if="previous.latest_version.judge">{{ previous.latest_version.judge.status === 'failed' ? '正式判题异常' : '等待正式判题结果' }}</small>
              <small v-else>该版本未进行正式判题</small>
            </div>
            <p v-else-if="historyUnavailable" role="alert">暂时无法读取上次班级提交。</p>
            <details :open="!editing"><summary>输入输出约定</summary>
            <dl>
              <div v-for="(description, name) in session.template.output_contract" :key="name">
                <dt>{{ name }}</dt><dd>{{ description }}</dd>
              </div>
            </dl></details>
            <details v-if="session.template.hint"><summary>查看提示</summary><p>{{ session.template.hint }}</p></details>
            <details :open="!editing && !!session.template.public_output_vectors[0]?.args">
              <summary>公开自测参考 {{ session.template.public_output_vectors.map(v => v.test_id).join(' / ') }}</summary>
              <p v-if="displayLanguage === 'python'">编写代码后选择「测试公开样例」，即可对照实际返回值。</p>
              <section v-for="vector in session.template.public_output_vectors" :key="vector.test_id">
                <h3>{{ vector.test_id }}</h3>
                <pre v-if="vector.args" tabindex="0">{{ displayLanguage === 'java' ? vector.java_call : vector.call }}</pre>
                <pre v-else tabindex="0">{{ vector.input_csv }}</pre>
                <pre tabindex="0">{{ displayLanguage === 'java' ? JSON.stringify(vector.expected) : vector.expected_repr ?? JSON.stringify(vector.expected, null, 2) }}</pre>
              </section>
            </details>
          </section>
          <div class="practice-main">
            <section v-if="!editing" class="practice-paper practice-next" aria-labelledby="practice-next-title">
              <h2 id="practice-next-title">下一动作</h2>
              <template v-if="session.status === 'completed'"><p>本人已审阅，本次实践已结束。此状态不代表代码测试通过；可以查看和复制历史提交。</p></template>
              <template v-else-if="session.status === 'cancelled'"><p>当前会话已取消。恢复会回到安全等待点，不自动重发 AI。</p></template>
              <template v-else-if="session.status === 'running'"><p>AI 请求正在运行。可以刷新已有记录或取消本次会话。</p></template>
              <template v-else-if="session.current_step_key === 'understand'"><p>{{ session.status === 'ready' ? '阅读左侧任务后，勾选已阅读即可开始实现；也可以按需请求 AI 说明。' : '阅读本步说明后，可以确认并开始自行实现。' }}</p></template>
              <template v-else><p>{{ session.current_attempt ? '已有提交。可以直接审阅结束，或自行选择修改、请求建议。' : '打开编辑器编写函数，可先运行代码，再保存为新的提交。' }}</p></template>
              <p v-if="session.status === 'failed'" class="practice-notice">AI 请求未完成，原错误已保留。可以恢复安全等待；已有代码也可以直接审阅结束。</p>
              <div class="practice-actions"><button class="secondary-command" :disabled="localBusy" @click="w.refresh">刷新当前记录</button><button v-if="actions.includes('cancel')" class="secondary-command" :disabled="localBusy" @click="act('cancel')">取消本次会话</button><button v-if="actions.includes('resume')" class="secondary-command" :disabled="localBusy" @click="act('resume')">恢复安全等待</button><button v-if="canSubmit(session) && !editing" class="primary-command" :disabled="busy" @click="edit">{{ session.current_attempt ? '修改并追加新版本' : '编写与运行代码' }}</button></div>
              <p v-if="session.status === 'running'" class="muted-copy">只有操作超期后才能恢复；服务端会核对租约。</p>
            </section>
            <form v-if="editing && canSubmit(session)" class="practice-paper practice-editor" @submit.prevent="submit">
              <div class="editor-commands">
              <label v-if="session.template.languages" class="field">
                <span>解题语言</span>
                <select :value="language" :disabled="busy" @change="switchLanguage">
                  <option value="python">Python</option>
                  <option value="java">Java</option>
                </select>
              </label>
              <button class="primary-command" type="submit" :disabled="busy || !code.trim() || code.length > 12000">{{ localBusy ? '正在保存…' : assignmentId ? '保存代码，准备交作业' : '保存为新的提交' }}</button>
              </div>
              <section v-if="language === 'java'" class="python-editor" aria-label="Java 代码">
                <h2>Solution.java</h2>
                <DraftComparison :previous="previous" language="java">
                  <CodeEditor v-model="code" language="java" :disabled="busy" />
                </DraftComparison>
                <p class="muted-copy">Java 不在浏览器运行。确认交作业后，在版本与反馈中查看正式判题状态。</p>
              </section>
              <PracticePythonEditor v-else :previous="previous" v-model="code" :template="session.template" :disabled="busy" />
              <p v-if="declarationReset" class="muted-copy" role="status">代码已修改，原自测声明和输出已清空，可在提交前重新填写。</p>
              <details @input="declarationReset = false">
                <summary>附上自测声明与输出（可选）</summary>
                <label class="field">
                  <span>声明输出 JSON（可选，最多 8 KiB）</span>
                  <textarea v-model="output" class="code-textarea" :disabled="busy" spellcheck="false" placeholder="声明仅对应当前代码，修改代码后需重新填写。" />
                </label>
                <label class="field">
                  <span>自测声明（本人提供）</span>
                  <select v-model="selfStatement" :disabled="busy">
                    <option value="unset">不提供声明</option>
                    <option value="true">我已完成自测</option>
                    <option value="false">我尚未完成自测</option>
                  </select>
                </label>
              </details>
              <p v-if="formError" role="alert">{{ formError }}</p>
              <div class="practice-actions">
                <button class="secondary-command" type="button" :disabled="busy" @click="drafts = {}; resetEditor()">放弃本页草稿</button>
              </div>
            </form>
            <section v-if="assignmentId && selectedAttempt && !editing" class="practice-paper">
              <h2>交给任课教师</h2>
              <p>已选中练习第 {{ selectedAttempt.attempt_no }} 版（{{ languageLabel(selectedAttempt.language) }}）。返回作业预览并确认后，教师才能看到这版代码。</p>
              <RouterLink class="primary-command" :to="{ name: 'campus-assignment-detail', params: { assignmentId },
                query: { session: session.id, attempt: selectedAttempt.id } }">用这版代码交作业 →</RouterLink>
            </section>
            <section v-if="session.attempts.length" class="practice-paper" aria-labelledby="practice-history-title">
              <h2 id="practice-history-title">我的提交过程</h2>
              <p>选择一次提交，回顾对应代码与静态评审，再查看后续版本的修改。</p>
              <ol class="practice-attempt-timeline">
                <li v-for="item in session.attempts" :key="item.id">
                  <button class="text-command" type="button" :disabled="localBusy" :aria-current="selectedAttempt?.id === item.id ? 'true' : undefined" @click="selectedAttemptId = item.id">练习第 {{ item.attempt_no }} 版 · {{ languageLabel(item.language) }} · {{ item.is_current ? '当前版本' : '历史版本' }}</button>
                  <small>{{ time(item.created_at) }}</small>
                  <p>{{ item.feedback.ai_static_review ? '已保存此版本的 AI 静态评审' : '此版本暂无 AI 静态评审' }}{{ item.feedback.personal_confirmation ? ' · 本人已审阅' : '' }}</p>
                </li>
              </ol>
            </section>
            <section v-if="session.attempts.length" class="practice-paper" aria-label="提交历史与代码"><div class="practice-section-heading"><label class="field"><span>查看提交版本</span><select v-model="selectedAttemptId" :disabled="localBusy"><option v-for="item in session.attempts" :key="item.id" :value="item.id">提交 {{ item.attempt_no }}{{ item.is_current ? ' · 当前' : ' · 历史只读' }}</option></select></label><button class="secondary-command" @click="copy">复制所选提交的代码</button></div><p v-if="copyNotice" role="status">{{ copyNotice }}</p><p v-if="!selectedCurrent" class="practice-notice">当前查看提交 {{ selectedAttempt?.attempt_no }}，最新为提交 {{ session.current_attempt?.attempt_no }}。下方材料仅对应所选旧代码，不代表对最新代码的判断。请求新帮助前请选回当前版本。</p><pre v-if="selectedAttempt" tabindex="0" aria-label="所选提交代码">{{ selectedAttempt.code }}</pre><PracticeFeedbackPanel v-if="selectedAttempt" :key="selectedAttempt.id" :attempt="selectedAttempt" :template="session.template" :fake="fakeAdvice" /></section>
            <section v-if="actions.includes('confirm') && !editing && (session.current_step_key === 'understand' || selectedCurrent)" class="practice-paper practice-confirm"><h2>{{ session.current_step_key === 'understand' ? '确认阅读任务' : '本人审阅结束' }}</h2><label class="practice-checkbox"><input v-model="reviewed" type="checkbox" /><span>{{ session.current_step_key === 'understand' ? '我已阅读本次任务说明，准备自行实现' : '我已审阅当前提交和本页材料；如有 AI 建议，我已阅读并自行决定是否采纳' }}</span></label><button class="primary-command" :disabled="busy || !reviewed" @click="act('confirm')">{{ session.current_step_key === 'understand' ? '已阅读，开始实现' : '已审阅，结束本次实践' }}</button></section>
            <section v-if="displayLanguage === 'python' && session.current_attempt?.language !== 'java'" class="practice-paper practice-help"><h2>按需 AI 帮助</h2><p>没有思路时请求提示，想理解代码时选择讲解，需要检查遗漏时请求静态评审；不必依次使用。</p><p v-if="session.current_attempt">新帮助针对当前提交 {{ session.current_attempt.attempt_no }}；修改代码后请先保存新版本。</p><p v-else>当前帮助针对题目与步骤，尚未绑定代码提交。</p><div class="practice-actions"><button v-if="actions.includes('start')" class="secondary-command" :disabled="busy" @click="act('start')">请求本步 AI 说明</button><button v-if="actions.includes('review')" class="secondary-command" :disabled="busy || !selectedCurrent || editing" @click="act('review')">获取当前提交的 AI 建议</button><button v-if="actions.includes('hint')" class="secondary-command" :disabled="busy || Boolean(session.current_attempt && (!selectedCurrent || editing))" @click="act('hint')">请求本步提示</button><button v-if="actions.includes('explain')" class="secondary-command" :disabled="busy || editing || Boolean(session.current_attempt && !selectedCurrent)" @click="act('explain')">讲解当前代码或步骤</button><button v-if="actions.includes('continue')" class="secondary-command" :disabled="busy" @click="act('continue')">明确重试原 AI 请求</button></div><p v-if="modelBusy" role="status">请求已发送，正在等待。刷新仅查询；取消和恢复不会自动重发。</p><span v-if="session.model_request?.provider === 'fake'" class="practice-source">Fake 工程演示，不代表真实建议质量</span><template v-if="helpResult"><p class="muted-copy">最近一次帮助 · {{ session.current_step_key === 'implement' && session.current_attempt ? `提交 ${session.current_attempt.attempt_no}` : '题目与步骤（未绑定代码）' }} · 请求 #{{ session.model_request?.id }}</p>
              <p>{{ helpResult.summary }}</p>
              <template v-if="helpResult.guidance.length">
                <h3>逐步讲解</h3>
                <ol><li v-for="(step, index) in helpResult.guidance" :key="index">{{ step }}</li></ol>
              </template>
              <template v-if="helpResult.checks.length">
                <h3>建议自己运行的测试</h3>
                <ol><li v-for="(check, index) in helpResult.checks" :key="index">{{ check }}</li></ol>
              </template>
            </template>
            <details v-if="session.model_request"><summary>最近一次 AI 请求记录（会话）</summary><dl><div><dt>请求</dt><dd>#{{ session.model_request.id }} · {{ session.model_request.provider }} / {{ session.model_request.model }}</dd></div><div><dt>状态 / 错误</dt><dd>{{ session.model_request.status }} / {{ session.model_request.error_code ?? '无' }}</dd></div><div><dt>已知用量</dt><dd>{{ session.model_request.prompt_tokens ?? '未知' }} 输入 / {{ session.model_request.completion_tokens ?? '未知' }} 输出 tokens</dd></div></dl></details></section>
          </div>
        </div>
        <details class="practice-paper"><summary>版本与过程引用</summary><p>资料快照 v{{ session.context_version }} · 会话修订 {{ session.revision }} · 模板 {{ session.template_id }}/{{ session.template_version }}</p><p>会话 {{ session.id }}</p><p v-if="selectedAttempt">提交 {{ selectedAttempt.id }} · 操作 {{ selectedAttempt.operation_id ?? '未请求建议' }}</p><p>进度表示操作进度，不表示代码正确或掌握程度。</p></details>
      </template>
    </template>
  </section>
</template>
