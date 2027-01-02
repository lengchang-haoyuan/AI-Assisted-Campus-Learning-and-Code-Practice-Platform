<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { listPendingAssignments, listSubmissions } from '@/api/submissions'
import type { PendingAssignmentResponse, SubmissionResponse } from '@/types/submission'
import notebook from '@/assets/campus-studio/notebook.webp'

const pending = ref<PendingAssignmentResponse[]>([])
const submissions = ref<SubmissionResponse[]>([])
const total = ref(0)
const failed = ref(false)
const ready = ref(false)
const labels = { submitted: '已交待评', accepted: '已通过', returned: '待修改' }
const date = new Intl.DateTimeFormat('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' })
let request = 0

async function refresh() {
  const current = ++request
  try {
    const [tasks, records] = await Promise.all([listPendingAssignments(), listSubmissions()])
    if (request !== current) return
    pending.value = tasks.items
    total.value = tasks.total
    submissions.value = records.items.filter(row => row.is_owner)
    failed.value = false
    ready.value = true
  } catch {
    if (request === current) failed.value = true
  }
}
onMounted(() => {
  void refresh()
  window.addEventListener('focus', refresh)
})
onUnmounted(() => window.removeEventListener('focus', refresh))

const tasks = computed(() => {
  const byId = new Map(submissions.value.map(item => [item.assignment_id, item]))
  const open = pending.value.map(item => ({
    id: item.id, title: item.title, due: item.due_at, status: item.current_status,
    record: byId.get(item.id), done: false,
  }))
  const completed = submissions.value.filter(item =>
    item.latest_version.status !== 'returned' && !pending.value.some(task => task.id === item.assignment_id),
  ).map(item => ({
    id: item.assignment_id, title: item.assignment_title, due: item.assignment_due_at,
    status: item.latest_version.status, record: item, done: true,
  }))
  return [...open.slice(0, completed.length ? 4 : 5), ...completed].slice(0, 5)
})
const focus = computed(() => tasks.value.find(t => t.status === 'returned') ?? tasks.value[0])
</script>

<template>
  <section class="hub-panel hub-lead">
    <div>
      <p v-if="failed" role="alert">班级作业读取失败。<button type="button" class="text-command" @click="refresh">重试</button></p>
      <p v-else-if="!ready">正在读取班级作业…</p>
      <template v-else-if="focus">
        <small :class="{ 'hub-return': focus.status === 'returned' }">{{ focus.status === 'returned' ? '↶ 退回修改' : focus.done ? '最近提交' : '下一项作业' }} · 班级作业</small>
        <h2>{{ focus.title }}</h2>
        <p>{{ focus.record?.latest_version.feedback?.comment || (focus.status === 'accepted' ? '教师已确认通过。' : focus.done ? '已提交，等待教师评阅。' : '截止于 ' + date.format(new Date(focus.due))) }}</p>
        <footer>
          <RouterLink class="primary-command" :to="`/campus/assignments/${focus.id}`">{{ focus.done ? '查看作业' : focus.status === 'returned' ? '继续改错' : '开始作业' }} →</RouterLink>
          <RouterLink v-if="focus.record" :to="`/campus/submissions/${focus.record.id}`">查看 V{{ focus.record.latest_version_number }} 详情</RouterLink>
        </footer>
      </template>
      <template v-else>
        <h2>暂无待交作业</h2>
        <p>老师发布的班级作业会出现在这里。</p>
        <RouterLink class="primary-command" to="/campus/classes">我的教学班 →</RouterLink>
      </template>
    </div>
    <img :src="notebook" alt="" />
  </section>
  <section class="hub-panel hub-tasks">
    <header><h2>今日任务</h2><RouterLink to="/campus/submissions">我的作业 →</RouterLink></header>
    <p v-if="failed">暂时无法获取作业状态。</p>
    <template v-else-if="ready">
      <RouterLink v-for="task in tasks" :key="task.id" class="hub-row" :data-status="task.status ?? 'open'"
        :to="task.done && task.record ? `/campus/submissions/${task.record.id}` : `/campus/assignments/${task.id}`">
        <span aria-hidden="true" class="hub-mark">{{ task.done ? '✓' : task.status === 'returned' ? '↶' : '○' }}</span>
        <span><b :class="{ 'hub-done': task.done }">{{ task.title }}</b><small v-if="task.record">班级作业 · V{{ task.record.latest_version_number }}</small><small v-else>截止 {{ date.format(new Date(task.due)) }}</small></span>
        <em>{{ task.status ? labels[task.status] : '未提交' }}</em>
      </RouterLink>
      <p v-if="!tasks.length">暂无班级任务。</p>
      <small class="hub-note">{{ total }} 项待处理 · 正式提交后自动划线，退回后恢复为待修改。</small>
    </template>
  </section>
</template>
