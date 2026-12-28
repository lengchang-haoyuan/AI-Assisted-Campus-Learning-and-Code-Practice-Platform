<script setup lang="ts">
import { onMounted, ref } from 'vue'

import UiIcon from '@/components/UiIcon.vue'
import '@/styles/submission-work.css'
import { getCampusMe } from '@/api/campus'
import { getApiErrorMessage } from '@/api/errors'
import { listPendingAssignments, listSubmissions } from '@/api/submissions'
import type { PendingAssignmentResponse, SubmissionResponse } from '@/types/submission'

const role = ref<'student' | 'teacher' | 'administrator' | null>(null)
const items = ref<SubmissionResponse[]>([])
const pendingAssignments = ref<PendingAssignmentResponse[]>([])
const loading = ref(true)
const errorMessage = ref<string | null>(null)
const pendingOnly = ref(true)
const page = ref(1)
const total = ref(0)
const totalPages = ref(0)
const pendingPage = ref(1)
const pendingTotalPages = ref(0)

function formatDate(value: string): string {
  return new Date(value).toLocaleString('sv-SE', { dateStyle: 'short', timeStyle: 'short' })
}

async function loadPage(targetPage = page.value, targetPendingPage = pendingPage.value): Promise<void> {
  loading.value = true
  errorMessage.value = null
  try {
    const membership = (await getCampusMe()).membership
    role.value = membership?.role ?? null
    if (role.value === 'student') {
      const [submissionPage, pendingResult] = await Promise.all([
        listSubmissions(targetPage),
        listPendingAssignments(targetPendingPage),
      ])
      items.value = submissionPage.items
      total.value = submissionPage.total
      pendingAssignments.value = pendingResult.items
      page.value = submissionPage.page
      totalPages.value = submissionPage.total_pages
      pendingPage.value = pendingResult.page
      pendingTotalPages.value = pendingResult.total_pages
    } else {
      const result = await listSubmissions(targetPage, role.value === 'teacher' && pendingOnly.value)
      items.value = result.items
      total.value = result.total
      page.value = result.page
      totalPages.value = result.total_pages
      pendingAssignments.value = []
      pendingPage.value = 1
      pendingTotalPages.value = 0
    }
  } catch (error: unknown) {
    errorMessage.value = getApiErrorMessage(error, '提交列表加载失败')
  } finally { loading.value = false }
}

function filter(pending: boolean): void {
  if (loading.value || pendingOnly.value === pending) return
  page.value = 1
  pendingOnly.value = pending
  void loadPage(1, 1)
}

onMounted(() => void loadPage())
</script>

<template>
  <div class="page-shell teaching-page">
    <section class="work-sheet">
      <header class="work-heading">
        <h1>{{ role === 'teacher' ? '作业评阅' : role === 'student' ? '我的提交' : '作业提交' }}</h1>
        <RouterLink to="/campus/classes">教学班 →</RouterLink>
      </header>
      <div v-if="role === 'teacher'" class="queue-filter" role="group" aria-label="筛选作业">
        <button type="button" :aria-pressed="pendingOnly" :disabled="loading" @click="filter(true)">待评阅</button>
        <button type="button" :aria-pressed="!pendingOnly" :disabled="loading" @click="filter(false)">全部提交</button>
        <span class="work-muted" role="status">{{ loading ? '加载中…' : errorMessage ? '' : '共 ' + total + ' 份' }}</span>
      </div>
      <div v-if="errorMessage" class="inline-alert is-error" role="alert"><span>{{ errorMessage }}</span><button type="button" @click="loadPage()">重试</button></div>
      <div v-else-if="loading" class="teaching-detail-loading" aria-label="加载作业"><span v-for="index in 3" :key="index" /></div>
      <template v-else>
        <section v-if="role === 'student'" class="todo">
          <h2>待提交与待修改</h2>
          <div v-if="pendingAssignments.length" class="work-list work-list--pending">
            <div class="work-line work-columns"><span>教学任务</span><span>下一步</span><span>截止时间</span></div>
            <RouterLink v-for="task in pendingAssignments" :key="task.id" :to="`/campus/assignments/${task.id}`" class="work-line">
              <strong>{{ task.title }}</strong>
              <span class="work-status" :data-status="task.current_status">{{ task.current_status === 'returned' ? '修改后重交' : '首次提交' }}</span>
              <time :datetime="task.due_at">{{ formatDate(task.due_at) }}</time>
              <UiIcon name="arrow" />
            </RouterLink>
          </div>
          <p v-else class="work-empty">当前没有待提交或待修改任务。</p>
          <nav v-if="pendingTotalPages > 1" class="teaching-pagination" aria-label="待处理任务分页">
            <button class="secondary-command compact-command" type="button" :disabled="pendingPage <= 1 || loading" @click="loadPage(page, pendingPage - 1)">上一页</button>
            <span>第 {{ pendingPage }} / {{ pendingTotalPages }} 页</span>
            <button class="secondary-command compact-command" type="button" :disabled="pendingPage >= pendingTotalPages || loading" @click="loadPage(page, pendingPage + 1)">下一页</button>
          </nav>
        </section>
        <section aria-label="成果提交列表">
          <h2 v-if="role === 'student'">已提交作业 <small class="work-muted">共 {{ total }} 份</small></h2>
          <div v-if="items.length" class="work-list" :class="{ 'work-list--teacher': role === 'teacher' }">
            <div class="work-line work-columns">
              <span>作业与成果摘要</span><span v-if="role === 'teacher'" class="work-person">提交人</span>
              <span>版本</span><span>评阅状态</span><span>提交时间</span>
            </div>
            <RouterLink v-for="item in items" :key="item.id" :to="`/campus/submissions/${item.id}`" class="work-line">
              <div><strong>{{ item.assignment_title }}</strong><p class="work-preview">{{ item.latest_version.summary }}</p></div>
              <span v-if="role === 'teacher'" class="work-person">{{ item.student_username }}</span>
              <b class="work-version">V{{ item.latest_version_number }}</b>
              <span class="work-status" :data-status="item.latest_version.status">{{ { submitted: '待评阅', returned: '已退回', accepted: '已通过' }[item.latest_version.status] }}</span>
              <time :datetime="item.latest_version.submitted_at">{{ formatDate(item.latest_version.submitted_at) }}</time>
              <UiIcon name="arrow" />
            </RouterLink>
          </div>
          <p v-else class="work-empty">{{ role === 'teacher' && pendingOnly ? '当前没有待评阅作业。' : '还没有成果提交记录。' }}</p>
          <nav v-if="!loading && totalPages > 1" class="teaching-pagination" aria-label="成果提交分页">
            <button class="secondary-command compact-command" type="button" :disabled="page <= 1" @click="loadPage(page - 1, pendingPage)">上一页</button>
            <span>第 {{ page }} / {{ totalPages }} 页</span>
            <button class="secondary-command compact-command" type="button" :disabled="page >= totalPages" @click="loadPage(page + 1, pendingPage)">下一页</button>
          </nav>
        </section>
      </template>
    </section>
  </div>
</template>

<style scoped>
.queue-filter { display: flex; align-items: center; gap: 24px; margin-top: 14px; border-bottom: 1px solid var(--line); }
.queue-filter button { position: relative; border: none; padding: 0; min-height: 44px; background: transparent; color: var(--muted); cursor: pointer; }
.queue-filter button[aria-pressed="true"] { color: var(--ink); font-weight: 700; }
.queue-filter button::after { content: ''; position: absolute; inset: auto 0 -1px; height: 2px; background: var(--ink); transform: scaleX(0); }
.queue-filter button[aria-pressed="true"]::after { transform: scaleX(1); }
.queue-filter span { margin-left: auto; }
.teaching-detail-loading span { min-height: 56px; animation: none; }
.todo { margin: 22px 0; padding-bottom: 22px; border-bottom: 1px solid var(--line); }
@media (prefers-reduced-motion: no-preference) {
  .queue-filter button::after { transition: transform 180ms var(--motion-arrive); }
}
</style>
