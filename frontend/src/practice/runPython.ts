import wasmUrl from 'pyodide/pyodide.asm.wasm?url'
import stdlibUrl from 'pyodide/python_stdlib.zip?url'
import sandbox from './pythonSandbox.html?raw'
import workerSource from './pythonWorker.js?raw'
import harness from './selftest.py?raw'
import type { PracticeTemplate } from '@/types/practice'

type Vector = PracticeTemplate['public_output_vectors'][number]
interface PythonRequest {
  code: string
  functionName: string
  stdin: string
  cases: (Vector | { input_csv: string })[]
}

export interface PythonResult {
  console: string
  error?: string
  cases: { actual?: string; matched?: boolean; error?: string }[]
  duration: number
}

async function loadFile(url: string, signal: AbortSignal): Promise<Blob> {
  const response = await fetch(url, { credentials: 'omit', cache: 'force-cache', signal })
  if (!response.ok) throw new Error('Python 运行环境加载失败，请检查网络后重试。')
  return response.blob()
}

// 只缓存加载成功的静态文件。取消或失败后可再次加载，不复用执行过用户代码的 Worker。
async function loadAssets(signal: AbortSignal) {
  const [loader, assembly, wasm, stdlib, lock] = await Promise.all([
    import('pyodide/pyodide.mjs?raw').then(module => module.default),
    import('pyodide/pyodide.asm.mjs?raw').then(module => module.default),
    loadFile(wasmUrl, signal),
    loadFile(stdlibUrl, signal),
    import('pyodide/pyodide-lock.json?raw').then(module => module.default),
  ])
  return { loader, assembly, wasm, stdlib, lock }
}

let assets: Awaited<ReturnType<typeof loadAssets>> | undefined

export async function runPython(
  request: PythonRequest, signal: AbortSignal, onReady: () => void,
): Promise<PythonResult> {
  const frame = document.createElement('iframe')
  frame.hidden = true
  frame.sandbox.add('allow-scripts')
  frame.srcdoc = sandbox
  const channel = new MessageChannel()
  const controller = new AbortController()
  const cancel = () => controller.abort(signal.reason)
  signal.addEventListener('abort', cancel, { once: true })
  let timeout = window.setTimeout(() => {
    controller.abort(new Error('加载 Python 环境超时，请检查网络后重试。'))
  }, 45000)

  try {
    return await new Promise<PythonResult>((resolve, reject) => {
      let start = 0
      controller.signal.onabort = () => reject(controller.signal.reason)
      channel.port1.onmessage = ({ data }) => {
        if (controller.signal.aborted) return
        if (data.type === 'ready') {
          start = performance.now()
          window.clearTimeout(timeout)
          timeout = window.setTimeout(() => reject(new Error('运行超过 5 秒，已停止。请检查循环和输入。')), 5000)
          onReady()
        } else if (data.type === 'result') {
          resolve({ ...data.result, duration: Math.round(performance.now() - start) })
        } else {
          reject(new Error(data.message || '运行失败，请重试。'))
        }
      }
      // 动态 import 无法由 AbortSignal 中断，超时或取消后丢弃加载结果。
      const loading = assets ? Promise.resolve(assets) : loadAssets(controller.signal)
      loading.then(files => {
        if (controller.signal.aborted) return
        assets = files
        frame.onload = () => {
          frame.contentWindow?.postMessage(
            { workerSource, harness, request, ...files }, '*', [channel.port2],
          )
        }
        document.body.append(frame)
      }).catch(() => reject(new Error('Python 环境加载失败，请检查网络或刷新后重试。')))
    })
  } finally {
    signal.removeEventListener('abort', cancel)
    window.clearTimeout(timeout)
    controller.signal.onabort = null
    controller.abort()
    channel.port1.close()
    frame.remove()
  }
}
