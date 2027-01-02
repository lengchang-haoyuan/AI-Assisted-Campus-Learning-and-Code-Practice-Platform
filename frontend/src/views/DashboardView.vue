<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import type { CampusRole } from '@/types/campus'
import StudentHome from '@/components/home/StudentHome.vue'
import TeacherHome from '@/components/home/TeacherHome.vue'
import StudyWeek from '@/components/home/StudyWeek.vue'
import { useRouter } from 'vue-router'

import { getApiErrorMessage } from '@/api/errors'
import { getProjectCover, getProjectCoverSrcset } from '@/assets/projectCovers'
import LiquidTabs, { type LiquidTabOption } from '@/components/LiquidTabs.vue'
import ProjectFlipCard from '@/components/ProjectFlipCard.vue'
import UiIcon from '@/components/UiIcon.vue'
import { getProjectStack, statusLabels } from '@/domain/projects'
import { useProjectStore } from '@/stores/projects'
import type { ProjectResponse } from '@/types/project'

const projectStore = useProjectStore()
const router = useRouter()
const activeFilter = ref('all')
const remainingSeconds = ref(25 * 60)
const timerRunning = ref(false)
let timerId: number | null = null

const filterOptions: LiquidTabOption[] = [
  { value: 'all', label: '全部' },
  { value: 'in_progress', label: '进行中' },
  { value: 'completed', label: '已完成' },
]

const filteredProjects = computed(() => {
  if (activeFilter.value === 'all') return projectStore.projects
  return projectStore.projects.filter((project) => project.status === activeFilter.value)
})
const recentProjects = computed(() =>
  [...projectStore.projects].sort(
    (left, right) => new Date(right.updated_at).getTime() - new Date(left.updated_at).getTime(),
  ),
)
const inProgressCount = computed(
  () => projectStore.projects.filter((project) => project.status === 'in_progress').length,
)
const completedCount = computed(
  () => projectStore.projects.filter((project) => project.status === 'completed').length,
)
defineProps<{ campusRole: CampusRole | null }>()
const auth = useAuthStore()
const hour = new Date().getHours()
const greeting = hour < 6 || hour >= 18 ? '晚上好' : hour < 12 ? '上午好' : '下午好'
const timerLabel = computed(() => {
  const minutes = Math.floor(remainingSeconds.value / 60).toString().padStart(2, '0')
  const seconds = (remainingSeconds.value % 60).toString().padStart(2, '0')
  return `${minutes}:${seconds}`
})

async function loadProjects(): Promise<void> {
  try {
    await projectStore.fetchProjects({ page: 1, pageSize: 12 })
  } catch {
    // Store 已保存可重试的用户提示。
  }
}

function toggleTimer(): void {
  timerRunning.value = !timerRunning.value
  if (timerRunning.value && timerId === null) {
    timerId = window.setInterval(() => {
      if (remainingSeconds.value <= 0) {
        timerRunning.value = false
        if (timerId !== null) window.clearInterval(timerId)
        timerId = null
        return
      }
      remainingSeconds.value -= 1
    }, 1000)
  } else if (!timerRunning.value && timerId !== null) {
    window.clearInterval(timerId)
    timerId = null
  }
}

function resetTimer(): void {
  if (timerId !== null) window.clearInterval(timerId)
  timerId = null
  timerRunning.value = false
  remainingSeconds.value = 25 * 60
}

function editProject(project: ProjectResponse): void {
  void router.push({ name: 'project-detail', params: { id: project.id }, query: { edit: '1' } })
}

async function removeProject(project: ProjectResponse): Promise<void> {
  try {
    await ElMessageBox.confirm(`删除“${project.name}”后无法恢复。`, '确认删除项目', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
      confirmButtonClass: 'el-button--danger',
    })
    await projectStore.deleteProject(project.id)
    ElMessage.success('项目已删除')
  } catch (error: unknown) {
    if (error === 'cancel' || error === 'close') return
    ElMessage.error(getApiErrorMessage(error, '删除失败，请重试'))
  }
}

onMounted(() => {
  void loadProjects()
})

onBeforeUnmount(() => {
  if (timerId !== null) window.clearInterval(timerId)
})
</script>

<template>
  <div class="hub-home">
    <div v-if="projectStore.listError" class="inline-alert is-error" role="alert">
      <span>{{ projectStore.listError }}</span><button type="button" @click="loadProjects">重试</button>
    </div>
    <header class="hub-title">
      <h1>{{ greeting }}，{{ auth.currentUser?.username }}</h1>
      <RouterLink v-if="campusRole === 'student'" class="secondary-command" to="/campus/submissions">我的作业 <UiIcon name="arrow" /></RouterLink>
      <RouterLink v-else-if="campusRole === 'teacher'" class="primary-command" to="/campus/submissions">查看待评阅 <UiIcon name="arrow" /></RouterLink>
      <RouterLink v-else-if="campusRole === 'administrator'" class="primary-command" to="/campus/admin/accounts">校园管理</RouterLink>
    </header>
    <TeacherHome v-if="campusRole === 'teacher'" />
    <div class="hub-grid">
      <StudentHome v-if="campusRole === 'student'" />
      <section class="hub-panel">
        <header><h2>最近项目</h2><RouterLink to="/projects">项目库 →</RouterLink></header>
        <RouterLink v-for="project in recentProjects.slice(0, 3)" :key="project.id" class="hub-row" :to="`/projects/${project.id}`">
          <img :src="getProjectCover(project)" :srcset="getProjectCoverSrcset(project)" sizes="84px" alt="" width="84" height="58" />
          <span><b>{{ project.name }}</b><small>{{ [...getProjectStack(project).slice(0, 2), statusLabels[project.status]].join(' · ') }}</small></span>
          <UiIcon name="arrow" />
        </RouterLink>
        <p v-if="projectStore.listLoading">正在读取项目…</p>
        <p v-else-if="!recentProjects.length">还没有项目，去<RouterLink to="/projects">项目库</RouterLink>选一道题开始练习。</p>
      </section>
      <StudyWeek />
    </div>
    <details class="studio-project-tools">
      <summary>专注计时 · {{ timerLabel }}</summary>
      <section class="studio-focus" aria-labelledby="focus-title">
        <h2 id="focus-title">本次专注</h2>
        <div class="studio-focus-row">
          <p class="focus-time" aria-label="剩余专注时间">{{ timerLabel }}</p>
          <button class="secondary-command" type="button" @click="toggleTimer">{{ timerRunning ? '暂停专注' : '开始专注' }}</button>
          <button class="text-command" type="button" @click="resetTimer">重置</button>
        </div>
        <div v-if="timerRunning" class="focus-progress" aria-hidden="true"><span :style="{ transform: `scaleX(${remainingSeconds / (25 * 60)})` }" /></div>
      </section>
    </details>
    <details class="studio-project-tools">
      <summary><span>我的项目广场</span><span class="studio-loaded-count">{{ projectStore.page.total }} 个项目 · 本页 {{ inProgressCount }} 个进行中 · {{ completedCount }} 个已完成</span></summary>
      <div class="panel-title-row studio-project-toolbar"><LiquidTabs v-model="activeFilter" :options="filterOptions" ariaLabel="项目状态筛选" /><RouterLink class="primary-command compact-command" to="/projects">新建项目</RouterLink></div>
      <div v-if="projectStore.listLoading" class="project-grid-loading" aria-label="项目加载中"><span v-for="index in 3" :key="index" /></div>
      <div v-else-if="filteredProjects.length" class="project-list-grid"><ProjectFlipCard v-for="project in filteredProjects.slice(0, 3)" :key="project.id" :project="project" :image-url="getProjectCover(project)" :image-srcset="getProjectCoverSrcset(project)" @edit="editProject" @delete="removeProject" /></div>
      <div v-else class="empty-state"><h3>还没有符合条件的项目</h3><p>创建第一个项目，开始记录技术栈和交付目标。</p><RouterLink class="primary-command" to="/projects">创建项目</RouterLink></div>
    </details>
    <nav class="studio-quick-links" aria-label="快速入口"><RouterLink to="/projects">项目管理</RouterLink><RouterLink to="/workspace/dashboard">我的桌面：任务与记录</RouterLink><RouterLink to="/learning">学习系统：课程与计划</RouterLink><RouterLink to="/profile">个人资料</RouterLink></nav>
  </div>
</template>
