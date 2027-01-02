<script setup lang="ts">
import { ongoingPractice } from '@/api/practice'
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'

import { getApiErrorMessage } from '@/api/errors'
import { getProjectCover, getProjectCoverSrcset } from '@/assets/projectCovers'
import ProjectFlipCard from '@/components/ProjectFlipCard.vue'
import ProjectForm from '@/components/ProjectForm.vue'
import { useProjectStore } from '@/stores/projects'
import type { ProjectCreateInput, ProjectResponse } from '@/types/project'

const ongoing = ref<Awaited<ReturnType<typeof ongoingPractice>>>([])
onMounted(async () => {
  try { ongoing.value = await ongoingPractice() }
  catch { /* 进度标签加载失败时，开始按钮仍由服务端恢复未结束的会话。 */ }
})
const route = useRoute()
const router = useRouter()
const projectStore = useProjectStore()
const pageNumber = ref(1)
const editorOpen = ref(false)
const submitError = ref<string | null>(null)

const searchQuery = computed(() =>
  typeof route.query.q === 'string' ? route.query.q.trim().toLowerCase() : '',
)
const language = ref('')
const languages = computed(() => [...new Set(projectStore.projects.map(item => item.language).filter((value): value is string => !!value))])
const visibleProjects = computed(() => {
  return projectStore.projects.filter((project) => {
    if (language.value && project.language !== language.value) return false
    if (!searchQuery.value) return true
    const searchText = [
      project.name,
      project.description,
      project.language,
      project.framework,
      project.frontend,
      project.backend,
      project.database,
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return searchText.includes(searchQuery.value)
  })
})

async function loadProjects(): Promise<void> {
  try {
    language.value = ''
    await projectStore.fetchProjects({ page: pageNumber.value, pageSize: 12 })
  } catch {
    // Store 已保存可重试的用户提示。
  }
}

async function createProject(input: ProjectCreateInput): Promise<void> {
  submitError.value = null
  try {
    const project = await projectStore.createProject(input)
    ElMessage.success('项目已创建')
    editorOpen.value = false
    await router.push({ name: 'project-detail', params: { id: project.id } })
  } catch (error: unknown) {
    submitError.value = getApiErrorMessage(error, '项目创建失败，请检查输入后重试')
  }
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
    if (projectStore.projects.length === 0 && pageNumber.value > 1) {
      pageNumber.value -= 1
      await loadProjects()
    }
  } catch (error: unknown) {
    if (error === 'cancel' || error === 'close') return
    ElMessage.error(getApiErrorMessage(error, '删除失败，请重试'))
  }
}

async function changePage(nextPage: number): Promise<void> {
  pageNumber.value = nextPage
  await loadProjects()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(() => {
  void loadProjects()
})
</script>

<template>
  <div class="page-shell projects-page">
    <header class="page-header">
      <div>
        <h1>项目库</h1>
        <p>从项目进入练习，或创建自己的项目。</p>
      </div>
      <button class="primary-command" type="button" @click="editorOpen = !editorOpen">
        {{ editorOpen ? '收起创建表单' : '新建项目' }}
      </button>
    </header>

    <section v-if="editorOpen" class="editor-panel" aria-labelledby="create-project-title">
      <div class="panel-title-row">
        <h2 id="create-project-title">创建项目</h2>
        <span>项目所有者将使用当前登录账号</span>
      </div>
      <div v-if="submitError" class="inline-alert is-error" role="alert">{{ submitError }}</div>
      <ProjectForm
        :submitting="projectStore.saving"
        submit-label="创建项目"
        @submit="createProject"
        @cancel="editorOpen = false"
      />
    </section>

    <div class="project-filters">
      <nav aria-label="本页项目语言">
        <button type="button" :aria-pressed="!language" @click="language = ''">全部</button>
        <button v-for="item in languages" :key="item" type="button" :aria-pressed="language === item" @click="language = item">{{ item }}</button>
      </nav>
      <input type="search" aria-label="筛选本页项目或技术栈" placeholder="筛选本页项目或技术栈" :value="route.query.q || ''"
        @input="router.replace({ query: { ...route.query, q: ($event.target as HTMLInputElement).value || undefined } })" />
    </div>
    <div v-if="searchQuery" class="search-result-bar">
      <span>“{{ route.query.q }}”的当前页筛选结果：{{ visibleProjects.length }} 个</span>
      <RouterLink to="/projects">清除筛选</RouterLink>
    </div>

    <div v-if="projectStore.listError" class="inline-alert is-error" role="alert">
      <span>{{ projectStore.listError }}</span>
      <button type="button" @click="loadProjects">重试</button>
    </div>

    <div v-if="projectStore.listLoading" class="project-list-skeleton" aria-label="项目加载中">
      <span v-for="index in 6" :key="index" />
    </div>

    <section v-else-if="visibleProjects.length > 0" class="project-list-grid" aria-label="项目列表">
      <ProjectFlipCard
        v-for="project in visibleProjects"
        :key="project.id"
        :project="project"
        :ongoing="ongoing.some(item => item.project_id === project.id && item.template_id === project.practice_template_id)"
        :image-url="getProjectCover(project)"
        :image-srcset="getProjectCoverSrcset(project)"
        @edit="editProject"
        @delete="removeProject"
      />
    </section>

    <section v-else class="empty-state wide-empty-state">
      <h2>{{ searchQuery || language ? '当前页没有匹配项目' : '还没有项目' }}</h2>
      <p>{{ searchQuery ? '可调整筛选词，或切换分页继续查找。' : '创建第一个项目，开始记录代码实践。' }}</p>
      <button v-if="!searchQuery" class="primary-command" type="button" @click="editorOpen = true">
        创建项目
      </button>
    </section>

    <nav v-if="projectStore.page.total_pages > 1" class="pagination" aria-label="项目分页">
      <button
        type="button"
        :disabled="projectStore.page.page <= 1 || projectStore.listLoading"
        @click="changePage(projectStore.page.page - 1)"
      >
        上一页
      </button>
      <span>第 {{ projectStore.page.page }} / {{ projectStore.page.total_pages }} 页</span>
      <button
        type="button"
        :disabled="projectStore.page.page >= projectStore.page.total_pages || projectStore.listLoading"
        @click="changePage(projectStore.page.page + 1)"
      >
        下一页
      </button>
    </nav>
  </div>
</template>

<style scoped>
.project-filters, .project-filters nav { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.project-filters { justify-content: space-between; margin-bottom: 20px; }
.project-filters button { background: transparent; border: none; border-bottom: 3px solid transparent; color: var(--muted); padding: 10px 8px; overflow-wrap: anywhere; }
.project-filters button[aria-pressed="true"] { color: var(--mint-strong); font-weight: 700; border-color: currentColor; }
.project-filters input { border: 1px solid var(--line); border-radius: 8px; padding: 10px 14px; width: min(100%, 280px); }
</style>
