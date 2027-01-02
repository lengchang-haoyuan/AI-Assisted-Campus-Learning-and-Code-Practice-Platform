<script setup lang="ts">
import type { JudgeSummary } from '@/types/submission'

defineProps<{ judge: JudgeSummary }>()
const labels = {
  pending: '等待判题，作业已保存', running: '正在判题', completed: '已完成', failed: '平台异常',
  passed: '全部通过', wrong_answer: '答案错误', runtime_error: '运行错误', compile_error: '编译错误',
  timeout: '超时', resource_limit: '资源超限', platform_error: '平台异常，等待处理',
}
</script>

<template>
  <section class="judge-result" aria-live="polite">
    <strong>正式判题 #{{ judge.run_id }} · {{ labels[judge.exit_type ?? judge.status] }}</strong>
    <span v-if="judge.total !== null">　通过 {{ judge.passed }} / {{ judge.total }}</span>
    <div v-if="judge.completed_at">完成于 {{ new Date(judge.completed_at).toLocaleString('zh-CN') }}</div>
    <div>
      <span v-if="judge.queue_ms !== null">排队 {{ judge.queue_ms }} ms　</span>
      <span v-if="judge.compile_ms !== null">编译 {{ judge.compile_ms }} ms　</span>
      <span v-if="judge.elapsed_ms !== null">执行 {{ judge.elapsed_ms }} ms</span>
    </div>
    <p v-if="judge.diagnostic">{{ judge.diagnostic }}</p>
    <p v-for="point in judge.public_failures" :key="point.test_id">
      公开样例 {{ point.test_id }} · {{ labels[point.result] }} · 预期 <code>{{ point.expected }}</code>
      <template v-if="point.actual !== null">，实际 <code>{{ point.actual }}</code></template>
    </p>
    <small>判题结果供参考，评阅结论由教师作出。</small>
  </section>
</template>

<style scoped>
.judge-result { margin-block: 12px; padding: 12px; background: var(--canvas); overflow-wrap: anywhere; line-height: 1.7; }
</style>
