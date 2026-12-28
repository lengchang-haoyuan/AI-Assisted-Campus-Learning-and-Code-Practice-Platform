<script setup lang="ts">
import PracticeLaunch from '@/components/PracticeLaunch.vue'
import { computed } from 'vue'

import { difficultyLabels, formatProjectTime, getProjectStack, statusLabels } from '@/domain/projects'
import type { ProjectResponse } from '@/types/project'

const props = defineProps<{
  project: ProjectResponse
  imageUrl: string
  imageSrcset?: string
  featured?: boolean
  ongoing?: boolean
}>()

const emit = defineEmits<{
  edit: [project: ProjectResponse]
  delete: [project: ProjectResponse]
}>()

const stack = computed(() => getProjectStack(props.project))
const description = computed(() => props.project.description || '这个项目还没有补充说明。')
</script>

<template>
  <article class="project-flip-card" :class="{ 'is-featured': featured }">
    <img class="project-flip-card__cover" :src="imageUrl" :srcset="imageSrcset"
      sizes="(max-width: 760px) calc(100vw - 32px), (max-width: 1040px) 50vw, 33vw"
      :alt="`${project.name} 项目封面`" loading="lazy" width="800" height="420" />
    <div class="project-flip-card__content">
      <div class="project-flip-card__heading">
        <RouterLink class="project-flip-card__title" :title="project.name" :to="`/projects/${project.id}`">{{ project.name }}</RouterLink>
        <span class="status-chip" :data-status="project.status">{{ statusLabels[project.status] }}</span>
      </div>
      <p class="project-card-meta"><span>{{ difficultyLabels[project.difficulty] }}</span><span>更新于 {{ formatProjectTime(project.updated_at) }}</span></p>
      <div class="tag-row" aria-label="技术栈">
        <span v-for="technology in stack.slice(0, 4)" :key="technology" class="tech-tag" :title="technology">{{ technology }}</span>
        <span v-if="stack.length === 0" class="tech-tag is-muted">待补充技术栈</span>
      </div>
      <p class="project-flip-card__description">{{ description }}</p>
      <div class="studio-card-progress">
        <span>项目进度 <strong>{{ project.progress }}%</strong></span>
        <div class="studio-progress" role="progressbar" :aria-label="`${project.name} 项目进度`" :aria-valuenow="project.progress" aria-valuemin="0" aria-valuemax="100"><span :style="{ transform: `scaleX(${project.progress / 100})` }" /></div>
      </div>
      <div class="project-flip-card__footer">
        <PracticeLaunch v-if="project.practice_template_id && project.status !== 'archived'" :project-id="project.id" :ongoing="ongoing" />
        <RouterLink class="text-command" :to="{ path: '/projects/' + project.id, query: { publish: '1' } }">
          {{ project.is_published ? '管理发布' : '发布到社区' }}
        </RouterLink>
        <RouterLink class="text-command" :to="`/projects/${project.id}`">查看详情</RouterLink>
      </div>
      <details class="project-card-details">
        <summary>技术详情</summary>
        <dl class="project-facts">
          <div><dt>语言</dt><dd>{{ project.language || '未设置' }}</dd></div>
          <div><dt>前端</dt><dd>{{ project.frontend || '未设置' }}</dd></div>
          <div><dt>后端</dt><dd>{{ project.backend || '未设置' }}</dd></div>
          <div><dt>数据库</dt><dd>{{ project.database || '未设置' }}</dd></div>
          <div><dt>框架</dt><dd>{{ project.framework || '未设置' }}</dd></div>
        </dl>
        <button class="text-command" type="button" @click="emit('edit', project)">编辑</button>
        <button class="danger-command" type="button" @click="emit('delete', project)">删除项目</button>
      </details>
    </div>
  </article>
</template>
