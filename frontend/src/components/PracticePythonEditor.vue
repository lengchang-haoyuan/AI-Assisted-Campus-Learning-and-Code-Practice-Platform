<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import DraftComparison from './DraftComparison.vue'
import type { SubmissionResponse } from '@/types/submission'
import { runPython, type PythonResult } from '@/practice/runPython'
import type { PracticeTemplate } from '@/types/practice'

const props = defineProps<{ template: PracticeTemplate; disabled: boolean; previous?: SubmissionResponse }>()
const code = defineModel<string>({ required: true })
const editorUnavailable = ref(false)
const PythonCodeEditor = shallowRef<typeof import('./PythonCodeEditor.vue').default>()
import('./PythonCodeEditor.vue')
  .then(module => { PythonCodeEditor.value = module.default })
  .catch(() => { editorUnavailable.value = true })
const canRun = computed(() => !props.disabled && code.value.length <= 12000 && Boolean(code.value.trim()))
const functionName = computed(() => props.template.function_signature.split('(')[0])
const isFunction = computed(() => Boolean(props.template.public_output_vectors[0]?.args))
const mode = ref<'script' | 'samples' | 'csv'>(isFunction.value ? 'samples' : 'script')
const stdin = ref('')
const csv = ref(props.template.public_output_vectors[0]?.input_csv ?? '')
const status = ref<'idle' | 'loading' | 'running'>('idle')
const result = shallowRef<PythonResult | null>(null)
const message = ref('')
const active = computed(() => status.value !== 'idle')
const samples = computed(() => props.template.public_output_vectors)
const passed = computed(() => result.value?.cases.filter(test => test.matched).length ?? 0)
const comparison = computed(() => {
  const prior = props.previous?.latest_version
  const judge = prior?.judge
  const comparable = judge?.status === 'completed' && judge.test_set_version === props.template.test_set_version &&
    prior?.practice_snapshot?.language === 'python'
  return samples.value.map((sample, index) => {
    const status = comparable ? judge.public_results[sample.test_id] : undefined
    const test = result.value?.cases[index]
    const actual = judge?.public_failures.find(item => item.test_id === sample.test_id)?.actual
    const before = status === 'passed' ? '通过' : status === 'wrong_answer' ? actual ?? '答案错误' : '—'
    let change = '—'
    if (test?.error) change = '运行出错'
    else if (test?.matched === true) change = status === 'wrong_answer' ? '自测已修复' : '自测通过'
    else if (test?.matched === false) change = '自测未通过'
    return { sample, before, change, value: test?.actual ?? '—' }
  })
})
let current: AbortController | null = null

function reset() {
  current?.abort()
  current = null
  result.value = null
  message.value = ''
  status.value = 'idle'
}

function stop() {
  reset()
  message.value = '已停止运行，草稿已保留。'
}

watch([code, mode, stdin, csv], reset, { flush: 'sync' })
onBeforeUnmount(reset)

async function run() {
  if (active.value || !canRun.value) return
  reset()
  const controller = new AbortController()
  current = controller
  status.value = 'loading'
  const cases = mode.value === 'samples' ? samples.value : []
  try {
    const output = await runPython({
      code: code.value,
      functionName: functionName.value,
      stdin: mode.value === 'script' ? stdin.value : '',
      cases: mode.value === 'csv' ? [{ input_csv: csv.value }] : cases,
    }, controller.signal, () => { status.value = 'running' })
    if (current === controller) result.value = output
  } catch (error) {
    if (current !== controller) return
    message.value = error instanceof Error ? error.message : '运行失败，请重试。'
  } finally {
    if (current === controller) {
      current = null
      status.value = 'idle'
    }
  }
}

</script>

<template>
  <section class="python-editor" aria-label="Python 在线编程">
    <div class="python-toolbar">
      <h2>main.py · 本地自测</h2>
      <span class="muted-copy">{{ code.length }} / 12000</span>
    </div>
    <DraftComparison :previous="previous" language="python">
    <template v-if="editorUnavailable">
      <p role="alert">代码编辑器加载失败，已切换到纯文本输入。</p>
      <textarea
        v-model="code" class="code-textarea" aria-label="函数代码 · 最多 12000 字符"
        spellcheck="false" :disabled="disabled" @keydown.ctrl.enter.prevent="run" @keydown.meta.enter.prevent="run"
      />
    </template>
    <PythonCodeEditor v-else-if="PythonCodeEditor" v-model="code" :disabled="disabled" @run="run" />
    <p v-else role="status">正在加载代码编辑器…</p>
    </DraftComparison>
    <p v-if="code.length > 12000" class="python-error" role="alert">请将代码缩短至 12000 字符以内再运行或提交。</p>
    <div class="python-toolbar">
      <label class="field">
        <select v-model="mode" aria-label="运行方式">
          <option value="script">运行脚本</option>
          <option value="samples">测试公开样例</option>
          <option v-if="!isFunction" value="csv">自定义 CSV</option>
        </select>
      </label>
      <button v-if="active" type="button" class="danger-command" @click="stop">停止运行</button>
      <button v-else type="button" class="primary-command" :disabled="!canRun" @click="run">
        运行代码
      </button>
    </div>
    <details v-if="mode === 'script'">
      <summary>标准输入（可选）</summary>
      <label class="field">
        <textarea v-model="stdin" aria-label="标准输入" maxlength="12000" placeholder="每行对应一次 input() 读取" />
      </label>
    </details>
    <label v-else-if="mode === 'csv'" class="field">
      <span>传给 {{ functionName }} 的 CSV 文本</span>
      <textarea v-model="csv" class="code-textarea" maxlength="12000" spellcheck="false" />
    </label>
    <p v-else-if="!isFunction" class="muted-copy">依次调用 {{ functionName }}，核对公开样例返回值。</p>
    <div v-if="mode === 'samples' && isFunction" class="sample-diff" tabindex="0" role="region" aria-label="公开样例对照">
      <table>
        <caption>公开样例对照 · 草稿自测不计入正式判题</caption>
        <thead><tr><th>测试点</th><th>输入</th><th>预期</th><th v-if="previous">V{{ previous.latest_version_number }} 判题</th><th>草稿自测</th><th>变化</th></tr></thead>
        <tbody>
          <tr v-for="row in comparison" :key="row.sample.test_id">
            <th>{{ row.sample.test_id }}</th><td>{{ row.sample.args?.map(arg => JSON.stringify(arg)).join(', ') }}</td>
            <td>{{ row.sample.expected_repr ?? JSON.stringify(row.sample.expected) }}</td>
            <td v-if="previous">{{ row.before }}</td><td>{{ row.value }}</td><td>{{ row.change }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <small v-if="!editorUnavailable" class="muted-copy">Ctrl + Enter 运行 · Ctrl + 空格补全 · Esc 后按 Tab 离开编辑器</small>
    <small class="muted-copy">在本地运行，保存时才上传代码。</small>
    <div class="python-output" role="region" aria-label="运行结果">
      <div class="python-toolbar">
        <h3>控制台</h3>
        <span role="status">
          <template v-if="status === 'loading'">正在加载 Python 环境…</template>
          <template v-else-if="status === 'running'">正在运行…</template>
          <template v-else-if="message">{{ message }}</template>
          <template v-else-if="result">
            <template v-if="result.error">运行出错</template>
            <template v-else-if="mode === 'samples'">通过 {{ passed }} / {{ samples.length }}</template>
            <template v-else>{{ result.cases[0]?.error ? '运行出错' : '运行完成' }}</template>
            · {{ result.duration }} ms
          </template>
          <template v-else>等待运行</template>
        </span>
      </div>
      <template v-if="result">
        <pre v-if="result.console" tabindex="0">{{ result.console }}</pre>
        <pre v-if="result.error" class="python-error" tabindex="0">{{ result.error }}</pre>
        <p v-else-if="!result.console && mode === 'script'">脚本没有输出。可用 print() 打印结果，或选择「测试公开样例」调用函数。</p>
        <section v-for="(test, index) in result.cases" :key="index" class="python-test">
          <strong v-if="mode === 'samples'" :class="test.matched ? 'python-pass' : 'python-error'">
            {{ samples[index].test_id }} · {{ test.matched ? '通过' : test.error ? '运行出错' : '返回值不一致' }}
          </strong>
          <pre v-if="test.error" class="python-error" tabindex="0">{{ test.error }}</pre>
          <pre v-if="mode === 'samples' && samples[index].args">{{ samples[index].call }}</pre>
          <div class="python-comparison">
            <div v-if="test.actual"><h4>实际返回</h4><pre tabindex="0">{{ test.actual }}</pre></div>
            <div v-if="mode === 'samples' && !test.matched">
              <h4>预期返回</h4><pre tabindex="0">{{ samples[index].expected_repr ?? JSON.stringify(samples[index].expected, null, 2) }}</pre>
            </div>
          </div>
        </section>
      </template>
    </div>
  </section>
</template>

<style scoped>
.python-editor { display: grid; gap: 12px; min-width: 0; }
.python-toolbar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
.python-toolbar h2, .python-toolbar h3, .python-editor p, .python-editor details { margin: 0; }
.python-editor p, .python-editor summary, .python-toolbar span { font-size: .875rem; }
.python-editor details[open] summary { margin-bottom: 8px; }
.python-output { min-width: 0; background: var(--canvas); border: 1px solid var(--line); border-radius: 8px; padding: 16px; }
.python-output pre { white-space: pre-wrap; overflow-wrap: anywhere; background: var(--paper); margin: 10px 0 0; }
.python-output p, .python-output h4 { margin: 12px 0 0; font-size: .875rem; }
.python-test { margin-top: 14px; padding-top: 14px; border-top: 1px solid var(--line); }
.python-comparison { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); gap: 12px; }
.python-error { color: var(--danger); }
.python-pass { color: var(--mint-strong); }
</style>
