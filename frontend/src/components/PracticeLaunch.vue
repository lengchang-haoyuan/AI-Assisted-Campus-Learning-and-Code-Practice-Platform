<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getApiErrorMessage } from '@/api/errors'
import { launchPractice } from '@/api/practice'
import { useAuthStore } from '@/stores/auth'

const props = defineProps<{ projectId: number; community?: boolean; ongoing?: boolean }>()
const router = useRouter()
const auth = useAuthStore()
const loading = ref(false)

async function launch() {
  if (loading.value) return
  loading.value = true
  const token = auth.token
  const from = router.currentRoute.value
  try {
    const item = await launchPractice(props.projectId, Boolean(props.community))
    if (token === auth.token && from === router.currentRoute.value) {
      await router.push({ name: 'project-practice', params: { id: item.project_id },
        query: { session: item.session_id, edit: '1' } })
    }
  } catch (error) {
    ElMessage.error(getApiErrorMessage(error, '无法打开练习，请稍后重试'))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <button class="primary-command compact-command" type="button" :disabled="loading" @click="launch">
    {{ loading ? '正在打开…' : ongoing ? '继续练习' : '开始练习' }}
  </button>
</template>
