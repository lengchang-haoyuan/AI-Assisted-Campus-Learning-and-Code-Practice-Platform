<script setup lang="ts">
import PracticeLaunch from '@/components/PracticeLaunch.vue'
import { computed } from 'vue'

import { getProjectCover } from '@/assets/projectCovers'
import NumberRoller from '@/components/NumberRoller.vue'
import { difficultyLabels, formatProjectTime, statusLabels } from '@/domain/projects'
import type { CommunityProjectResponse } from '@/types/community'

const props = defineProps<{
  project: CommunityProjectResponse
  actionDisabled?: boolean
  ongoing?: boolean
}>()

const emit = defineEmits<{
  like: [project: CommunityProjectResponse]
  favorite: [project: CommunityProjectResponse]
}>()

const stack = computed(() =>
  [props.project.language, props.project.framework, props.project.frontend, props.project.backend]
    .filter((value): value is string => Boolean(value))
    .filter((value, index, values) => values.indexOf(value) === index),
)
</script>

<template>
  <article class="community-card">
    <img
      class="community-card__cover"
      :src="getProjectCover(project)"
      :alt="`${project.name} 项目封面`"
    />
    <div class="community-card__body">
      <div class="community-card__meta">
        <span class="status-chip" :data-status="project.status">
          {{ statusLabels[project.status] }}
        </span>
        <span v-if="project.publication_kind === 'practice_template'" class="tech-tag">实践模板</span>
        <span v-else-if="project.publication_status === 'legacy_review_required'" class="tech-tag">待补审</span>
        <span>由 {{ project.owner.username }} 发布</span>
      </div>
      <RouterLink class="community-card__title" :to="`/community/projects/${project.id}`">
        {{ project.name }}
      </RouterLink>
      <p>{{ project.description || '发布者暂未补充项目说明。' }}</p>
      <p class="project-card-meta"><span>{{ difficultyLabels[project.difficulty] }}</span><span>{{ project.language || '语言待补充' }}</span><span>更新于 {{ formatProjectTime(project.updated_at) }}</span></p>
      <div class="tag-row" aria-label="项目标签">
        <span v-for="tag in project.tags.slice(0, 3)" :key="tag.id" class="tech-tag">
          {{ tag.name }}
        </span>
        <span v-if="project.tags.length === 0" class="tech-tag is-muted">未添加标签</span>
      </div>
    </div>
    <footer class="community-card__footer">
      <span><NumberRoller :value="project.view_count" /> 浏览</span>
      <span><NumberRoller :value="project.like_count" /> 赞</span>
      <span><NumberRoller :value="project.comment_count" /> 评论</span>
    </footer>
    <details class="project-card-details">
      <summary>技术详情</summary>
      <dl class="project-facts">
        <div><dt>框架</dt><dd>{{ project.framework || '未设置' }}</dd></div>
        <div><dt>前端</dt><dd>{{ project.frontend || '未设置' }}</dd></div>
        <div><dt>后端</dt><dd>{{ project.backend || '未设置' }}</dd></div>
      </dl>
      <div class="tag-row" aria-label="技术栈"><span v-for="technology in stack" :key="technology" class="tech-tag">{{ technology }}</span></div>
    </details>
    <div class="community-card__actions">
      <PracticeLaunch v-if="project.practice_template_id" :project-id="project.id" :ongoing="ongoing" community />
      <RouterLink v-else class="primary-command compact-command" :to="`/community/projects/${project.id}`">
        查看项目
      </RouterLink>
      <button
        class="secondary-command compact-command"
        type="button"
        :disabled="actionDisabled"
        :aria-pressed="project.liked"
        @click="emit('like', project)"
      >
        {{ project.liked ? '已点赞' : '点赞' }} · {{ project.like_count }}
      </button>
      <button
        class="secondary-command compact-command"
        type="button"
        :disabled="actionDisabled"
        :aria-pressed="project.favorited"
        @click="emit('favorite', project)"
      >
        {{ project.favorited ? '已收藏' : '收藏' }} · {{ project.favorite_count }}
      </button>
    </div>
  </article>
</template>
