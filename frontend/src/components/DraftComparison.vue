<script setup lang="ts">
import { ref } from 'vue'
import { languageLabel, type PracticeLanguage } from '@/types/practice'
import type { SubmissionResponse } from '@/types/submission'

defineProps<{ previous?: SubmissionResponse; language: PracticeLanguage }>()
const compare = ref(true)
</script>

<template>
  <div class="draft-compare">
    <div v-if="previous?.latest_version.practice_snapshot && compare" class="draft-history">
      <header>已交 V{{ previous.latest_version_number }} · {{ previous.latest_version.practice_snapshot.language || '语言未记录' }}<small>只读</small></header>
      <pre tabindex="0" aria-label="上次正式提交的代码">{{ previous.latest_version.practice_snapshot.code }}</pre>
    </div>
    <div class="draft-current">
      <header>当前草稿 · {{ languageLabel(language) }}
        <button v-if="previous" type="button" :aria-expanded="compare" @click="compare = !compare">{{ compare ? '收起对照' : '对照 V' + previous.latest_version_number }}</button>
      </header>
      <slot />
    </div>
  </div>
</template>
