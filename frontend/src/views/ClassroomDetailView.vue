<script setup lang="ts">
import { computed, onMounted, reactive, ref, shallowRef } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '@/api/errors'
import { listPracticeTemplates } from '@/api/practice'
import type { PracticeTemplate } from '@/types/practice'
import { listProjects } from '@/api/projects'
import {
  addClassMember,
  createTeachingAssignment,
  getTeachingClass,
  listClassMembers,
  listTeachingAssignments,
  updateClassMember,
  updateTeachingClass,
} from '@/api/teaching'
import type { ProjectResponse } from '@/types/project'
import type { ClassMemberResponse, ClassMemberRole, TeachingAssignmentResponse, TeachingClassResponse } from '@/types/teaching'

const route = useRoute()
const router = useRouter()
const classId = Number(route.params.classId)
const teachingClass = ref<TeachingClassResponse | null>(null)
const members = ref<ClassMemberResponse[]>([])
const assignments = ref<TeachingAssignmentResponse[]>([])
const projects = ref<ProjectResponse[]>([])
const loading = ref(true)
const errorMessage = ref<string | null>(null)
const actionKey = ref<string | null>(null)
const showClassEditor = ref(false)
const showAssignmentEditor = ref(false)
const createdAssignmentId = ref<number | null>(null)
const hasAddedMember = ref(false)
const assignmentPage = ref(1)
const assignmentTotal = ref(0)
const assignmentTotalPages = ref(0)
const assignmentLoading = ref(false)
const assignmentError = ref<string | null>(null)
const memberPage = ref(1)
const memberTotal = ref(0)
const memberTotalPages = ref(0)
const memberLoading = ref(false)
const memberError = ref<string | null>(null)
let assignmentRequest = 0
let memberRequest = 0

async function loadAssignments(page = assignmentPage.value): Promise<void> {
  const request = ++assignmentRequest
  assignmentPage.value = page
  assignmentLoading.value = true
  assignmentError.value = null
  try {
    const result = await listTeachingAssignments(classId, page)
    if (request !== assignmentRequest) return
    const lastPage = Math.max(result.total_pages, 1)
    if (page > lastPage) { await loadAssignments(lastPage); return }
    assignments.value = result.items
    assignmentTotal.value = result.total
    assignmentTotalPages.value = result.total_pages
  } catch (error: unknown) {
    if (request !== assignmentRequest) return
    assignments.value = []
    assignmentError.value = getApiErrorMessage(error, '教学任务加载失败')
  } finally {
    if (request === assignmentRequest) assignmentLoading.value = false
  }
}

async function loadMembers(page = memberPage.value): Promise<void> {
  const request = ++memberRequest
  memberPage.value = page
  memberLoading.value = true
  memberError.value = null
  try {
    const result = await listClassMembers(classId, page)
    if (request !== memberRequest) return
    const lastPage = Math.max(result.total_pages, 1)
    if (page > lastPage) { await loadMembers(lastPage); return }
    members.value = result.items
    memberTotal.value = result.total
    memberTotalPages.value = result.total_pages
  } catch (error: unknown) {
    if (request !== memberRequest) return
    members.value = []
    memberError.value = getApiErrorMessage(error, '班级成员加载失败')
  } finally {
    if (request === memberRequest) memberLoading.value = false
  }
}

const classForm = reactive({ name: '', course_title: '', term_label: '' })
const memberForm = reactive<{ campus_membership_id: number | null; member_role: ClassMemberRole }>({ campus_membership_id: null, member_role: 'student' })
const exercises = shallowRef<PracticeTemplate[]>([])
const assignmentForm = reactive({
  practice_template_id: null as string | null,
  title: '',
  instructions: '',
  learning_objectives: '',
  acceptance_criteria: '',
  due_at: '',
  source_project_id: null as number | null,
})

function selectExercise(): void {
  const task = exercises.value.find(item => item.template_id === assignmentForm.practice_template_id)
  assignmentForm.source_project_id = null
  assignmentForm.title = task?.title ?? ''
  const signature = task?.languages
    ? `${task.function_signature}（Python）或 ${task.languages.java.signature}（Java）`
    : task?.function_signature
  assignmentForm.instructions = task ? `${task.task}\n实现函数 ${signature}` : ''
  assignmentForm.learning_objectives = task ? '根据输入约束编写函数，验证常规与边界情况。' : ''
  assignmentForm.acceptance_criteria = task ? `实现 ${signature}\n完成样例自测，提交代码和说明。` : ''
}

const canLeave = computed(() => teachingClass.value?.viewer_role === 'student' && teachingClass.value.status === 'active')

function formatDate(value: string | null): string {
  if (!value) return '未设置'
  return new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

function resetClassForm(value: TeachingClassResponse): void {
  classForm.name = value.name
  classForm.course_title = value.course_title
  classForm.term_label = value.term_label
}

async function loadPage(): Promise<void> {
  if (!Number.isInteger(classId) || classId < 1) {
    errorMessage.value = '教学班地址无效'
    loading.value = false
    return
  }
  loading.value = true
  errorMessage.value = null
  try {
    const value = await getTeachingClass(classId)
    teachingClass.value = value
    resetClassForm(value)
    const requests: Promise<unknown>[] = []
    if (value.viewer_role !== 'administrator') {
      requests.push(loadAssignments())
    }
    if (value.can_view_members) {
      requests.push(loadMembers())
    }
    if (value.can_create_assignments) {
      requests.push(listPracticeTemplates().then(items => {
        exercises.value = items.filter(item => item.template_id.startsWith('py-'))
      }))
      requests.push(listProjects({ page: 1, pageSize: 100 }).then((page) => { projects.value = page.items }))
    }
    await Promise.all(requests)
  } catch (error: unknown) {
    errorMessage.value = getApiErrorMessage(error, '教学班详情加载失败')
  } finally {
    loading.value = false
  }
}

async function saveClass(): Promise<void> {
  if (!teachingClass.value || actionKey.value) return
  actionKey.value = 'class'
  try {
    teachingClass.value = await updateTeachingClass(classId, {
      expected_revision: teachingClass.value.revision,
      ...classForm,
    })
    showClassEditor.value = false
    ElMessage.success('班级资料已更新')
  } catch (error: unknown) {
    ElMessage.error(getApiErrorMessage(error, '班级资料保存失败'))
  } finally { actionKey.value = null }
}

async function archiveClass(): Promise<void> {
  if (!teachingClass.value || actionKey.value) return
  try {
    await ElMessageBox.confirm('归档后班级和任务仅保留只读访问，确定继续吗？', '归档教学班', { type: 'warning' })
    actionKey.value = 'archive-class'
    teachingClass.value = await updateTeachingClass(classId, { expected_revision: teachingClass.value.revision, status: 'archived' })
    ElMessage.success('教学班已归档')
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getApiErrorMessage(error, '班级归档失败'))
  } finally { actionKey.value = null }
}

async function addMember(): Promise<void> {
  if (!memberForm.campus_membership_id || actionKey.value) return
  actionKey.value = 'add-member'
  try {
    await addClassMember(classId, memberForm.campus_membership_id, memberForm.member_role)
    await loadMembers()
    hasAddedMember.value = true
    memberForm.campus_membership_id = null
    ElMessage.success('班级成员已加入，可通过分页查看')
  } catch (error: unknown) {
    ElMessage.error(getApiErrorMessage(error, '成员加入失败'))
  } finally { actionKey.value = null }
}

function canAssignRole(member: ClassMemberResponse): boolean {
  return teachingClass.value?.viewer_role === 'administrator' && teachingClass.value.can_manage_members
    && (member.campus_role === 'teacher' || member.campus_role === 'student')
    && (member.campus_role !== member.member_role || member.status !== 'active')
}

async function assignRole(member: ClassMemberResponse): Promise<void> {
  const role = member.campus_role
  if (role === 'administrator' || actionKey.value) return
  try {
    const label = role === 'teacher' ? '任课教师' : '学生'
    await ElMessageBox.confirm(`确认${member.status === 'active' ? '将' : '恢复班级资格并将'}“${member.username}”设为本班${label}？仅在本班生效，历史提交归属不变。`, '确认班内角色')
    actionKey.value = 'assign-role'
    await updateClassMember(classId, member.id, member.revision, role)
    await loadMembers()
    ElMessage.success('班内角色已更新')
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getApiErrorMessage(error, '调整失败'))
  } finally { actionKey.value = null }
}

async function removeMember(member: ClassMemberResponse): Promise<void> {
  if (actionKey.value) return
  try {
    await ElMessageBox.confirm(`确定将“${member.username}”移出班级吗？`, '移除成员', { type: 'warning' })
    actionKey.value = `member:${member.id}`
    await updateClassMember(classId, member.id, member.revision, 'removed')
    await loadMembers()
    ElMessage.success('成员已移除')
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getApiErrorMessage(error, '成员移除失败'))
  } finally { actionKey.value = null }
}

async function leaveClass(): Promise<void> {
  const value = teachingClass.value
  if (!value?.viewer_member_id || !value.viewer_member_revision || actionKey.value) return
  try {
    await ElMessageBox.confirm('退出后将立即失去班级和任务访问，确定继续吗？', '退出教学班', { type: 'warning' })
    actionKey.value = 'leave'
    await updateClassMember(classId, value.viewer_member_id, value.viewer_member_revision, 'left')
    ElMessage.success('已退出教学班')
    await router.replace({ name: 'campus-classes' })
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getApiErrorMessage(error, '退出班级失败'))
  } finally { actionKey.value = null }
}

function lines(value: string): string[] {
  return value.split(/\r?\n/).map((item) => item.trim()).filter(Boolean)
}

async function createAssignment(): Promise<void> {
  if (actionKey.value || !assignmentForm.due_at) return
  actionKey.value = 'assignment'
  try {
    const created = await createTeachingAssignment(classId, {
      practice_template_id: assignmentForm.practice_template_id,
      title: assignmentForm.title.trim(),
      instructions: assignmentForm.instructions.trim(),
      learning_objectives: lines(assignmentForm.learning_objectives),
      acceptance_criteria: lines(assignmentForm.acceptance_criteria),
      due_at: new Date(assignmentForm.due_at).toISOString(),
      source_project_id: assignmentForm.source_project_id,
    })
    createdAssignmentId.value = created.id
    Object.assign(assignmentForm, { practice_template_id: null, title: '', instructions: '', learning_objectives: '', acceptance_criteria: '', due_at: '', source_project_id: null })
    await loadAssignments()
    showAssignmentEditor.value = false
    ElMessage.success('任务草稿已保存，可通过分页查看')
  } catch (error: unknown) {
    ElMessage.error(getApiErrorMessage(error, '任务草稿保存失败'))
  } finally { actionKey.value = null }
}

onMounted(() => void loadPage())
</script>

<template>
  <div class="page-shell teaching-page">
    <RouterLink class="back-link" to="/campus/classes">← 返回教学班</RouterLink>
    <div v-if="errorMessage" class="inline-alert is-error" role="alert"><span>{{ errorMessage }}</span><button type="button" @click="loadPage">重试</button></div>
    <div v-if="loading" class="teaching-detail-loading"><span v-for="index in 4" :key="index" /></div>
    <template v-else-if="teachingClass">
      <header class="teaching-detail-hero">
        <div><p class="page-kicker">{{ teachingClass.term_label }}</p><h1>{{ teachingClass.name }}</h1><p>{{ teachingClass.course_title }} · 班级 #{{ classId }}</p></div>
        <div class="form-actions">
          <RouterLink v-if="teachingClass.viewer_role === 'teacher'" class="secondary-command" :to="`/campus/classes/${classId}/review-metrics`">退回问题分布</RouterLink>
          <button v-if="teachingClass.can_edit" class="secondary-command" type="button" @click="showClassEditor = !showClassEditor">编辑资料</button>
          <button v-if="teachingClass.can_manage_members" class="danger-command" type="button" :disabled="!!actionKey || teachingClass.status === 'archived'" @click="archiveClass">归档班级</button>
          <button v-if="canLeave" class="danger-command" type="button" :disabled="!!actionKey" @click="leaveClass">退出班级</button>
        </div>
      </header>

      <section v-if="showClassEditor" class="teaching-panel">
        <form class="form-grid" @submit.prevent="saveClass">
          <label class="field"><span>班级名称</span><input v-model.trim="classForm.name" required minlength="2" maxlength="120" /></label>
          <label class="field"><span>课程名称</span><input v-model.trim="classForm.course_title" required minlength="2" maxlength="120" /></label>
          <label class="field"><span>学期</span><input v-model.trim="classForm.term_label" required minlength="2" maxlength="60" /></label>
          <div class="form-actions teaching-form-action"><button class="primary-command" type="submit" :disabled="!!actionKey">保存资料</button></div>
        </form>
      </section>

      <section v-if="teachingClass.can_view_members" class="teaching-panel">
        <div class="teaching-panel__heading"><div><span>成员管理</span><h2>班级成员</h2></div><p>校园身份编号可在本人「个人资料」查看。已有成员请由管理员在下方核对班内角色。</p></div>
        <form v-if="teachingClass.can_manage_members && teachingClass.status === 'active'" class="teaching-member-form" @submit.prevent="addMember">
          <label class="field"><span>校园身份编号</span><input v-model.number="memberForm.campus_membership_id" type="number" min="1" required /></label>
          <label class="field"><span>班级角色</span><select v-model="memberForm.member_role"><option value="student">学生</option><option v-if="teachingClass.viewer_role === 'administrator'" value="teacher">教师</option></select></label>
          <button class="primary-command" type="submit" :disabled="!!actionKey">加入班级</button>
        </form>
        <div v-if="memberError" class="inline-alert is-error" role="alert"><span>{{ memberError }}</span><button type="button" @click="loadMembers()">重试</button></div>
        <p v-if="hasAddedMember" class="teaching-note"><button class="text-command" type="button" @click="loadMembers(Math.max(memberTotalPages, 1))">查看新加入成员</button></p>
        <p v-if="memberLoading" role="status">正在加载成员…</p>
        <div v-else class="teaching-member-list">
          <article v-for="member in members" :key="member.id">
            <div><strong>{{ member.username }}</strong><small>校园身份 #{{ member.campus_membership_id }} · 班内{{ member.member_role === 'teacher' ? '教师' : '学生' }}</small>
              <small v-if="teachingClass.viewer_role === 'administrator'">校园角色 · {{ { teacher: '教师', student: '学生', administrator: '管理员' }[member.campus_role] }}</small></div>
            <span class="status-chip">{{ member.status === 'active' ? '有效' : member.status === 'left' ? '已退出' : '已移除' }}</span>
            <section class="form-actions">
              <button v-if="canAssignRole(member)" class="secondary-command compact-command" type="button" :disabled="!!actionKey" @click="assignRole(member)">{{ member.campus_role === 'teacher' ? '确认任教' : '设为本班学生' }}</button>
              <button v-if="teachingClass.can_manage_members && member.status === 'active' && (member.member_role === 'student' || teachingClass.viewer_role === 'administrator')" class="text-command danger-text-command" type="button" :disabled="!!actionKey" @click="removeMember(member)">移除</button>
            </section>
          </article>
        </div>
        <p v-if="!memberLoading && !memberError && !members.length" class="teaching-note">还没有班级成员。</p>
        <nav v-if="memberTotalPages > 1" class="pagination" aria-label="班级成员分页">
          <button type="button" :disabled="memberPage <= 1" @click="loadMembers(memberPage - 1)">上一页</button>
          <span>第 {{ memberPage }} / {{ memberTotalPages }} 页 · 共 {{ memberTotal }} 人</span>
          <button type="button" :disabled="memberPage >= memberTotalPages" @click="loadMembers(memberPage + 1)">下一页</button>
        </nav>
      </section>

      <section class="teaching-panel">
        <div class="teaching-panel__heading">
          <div><span>教学任务</span><h2>{{ teachingClass.viewer_role === 'student' ? '已发布任务' : '任务列表' }}</h2></div>
          <button v-if="teachingClass.can_create_assignments" class="primary-command" type="button" @click="showAssignmentEditor = !showAssignmentEditor">{{ showAssignmentEditor ? '收起表单' : '新建任务' }}</button>
        </div>
        <p v-if="createdAssignmentId" class="teaching-note">草稿已保存。<RouterLink :to="`/campus/assignments/${createdAssignmentId}`">查看新建草稿</RouterLink></p>
        <form v-if="showAssignmentEditor" class="form-grid teaching-assignment-form" @submit.prevent="createAssignment">
          <label class="field field-span-2"><span>从项目库选题</span>
            <select v-model="assignmentForm.practice_template_id" @change="selectExercise">
              <option :value="null">自定义任务</option>
              <option v-for="task in exercises" :key="task.template_id" :value="task.template_id">{{ task.title }}</option>
            </select>
          </label>
          <p v-if="assignmentForm.practice_template_id" class="field-span-2">学生可从作业直接进入原题，保存练习后选择要交给教师的代码。</p>
          <label class="field field-span-2"><span>任务标题</span><input v-model.trim="assignmentForm.title" :readonly="!!assignmentForm.practice_template_id" required minlength="2" maxlength="160" /></label>
          <label class="field field-span-2"><span>任务说明</span><textarea v-model.trim="assignmentForm.instructions" :readonly="!!assignmentForm.practice_template_id" required minlength="10" maxlength="20000" /></label>
          <label class="field"><span>学习目标（每行一项）</span><textarea v-model="assignmentForm.learning_objectives" required /></label>
          <label class="field"><span>交付要求（每行一项）</span><textarea v-model="assignmentForm.acceptance_criteria" required /></label>
          <label class="field"><span>截止时间（本地时区）</span><input v-model="assignmentForm.due_at" type="datetime-local" required /></label>
          <label v-if="!assignmentForm.practice_template_id" class="field"><span>项目模板（可选快照）</span><select v-model="assignmentForm.source_project_id"><option :value="null">不引用项目</option><option v-for="project in projects" :key="project.id" :value="project.id">{{ project.name }}</option></select></label>
          <div class="form-actions field-span-2"><button class="primary-command" type="submit" :disabled="!!actionKey">{{ actionKey === 'assignment' ? '正在保存' : '保存草稿' }}</button></div>
        </form>
        <div v-if="teachingClass.viewer_role === 'administrator'" class="teaching-note">管理员可以管理班级与成员，但不读取教学任务正文。</div>
        <div v-else-if="assignmentError" class="inline-alert is-error" role="alert"><span>{{ assignmentError }}</span><button type="button" @click="loadAssignments()">重试</button></div>
        <p v-else-if="assignmentLoading" role="status">正在加载教学任务…</p>
        <div v-else-if="assignments.length" class="teaching-assignment-list">
          <RouterLink v-for="assignment in assignments" :key="assignment.id" :to="`/campus/assignments/${assignment.id}`">
            <div><span class="status-chip">{{ { draft: '草稿', published: '已发布', closed: '已关闭', archived: '已归档' }[assignment.status] }}</span><h3>{{ assignment.title }}</h3><p>截止：{{ formatDate(assignment.due_at) }}</p></div><strong>v{{ assignment.revision }} →</strong>
          </RouterLink>
        </div>
        <div v-else class="teaching-note">{{ teachingClass.viewer_role === 'student' ? '教师还没有发布任务。' : '还没有教学任务。' }}</div>
        <nav v-if="assignmentTotalPages > 1 && teachingClass.viewer_role !== 'administrator'" class="pagination" aria-label="教学任务分页">
          <button type="button" :disabled="assignmentPage <= 1" @click="loadAssignments(assignmentPage - 1)">上一页</button>
          <span>第 {{ assignmentPage }} / {{ assignmentTotalPages }} 页 · 共 {{ assignmentTotal }} 项</span>
          <button type="button" :disabled="assignmentPage >= assignmentTotalPages" @click="loadAssignments(assignmentPage + 1)">下一页</button>
        </nav>
      </section>
    </template>
  </div>
</template>
