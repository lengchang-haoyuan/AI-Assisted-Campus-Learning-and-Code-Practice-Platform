// 每次运行独占一个 Worker，资源通过沙箱消息传递。
async function loadRuntime({ loader, assembly, wasm, stdlib, lock }) {
  const moduleUrl = source => URL.createObjectURL(new Blob([source], { type: 'text/javascript' }))
  const { loadPyodide } = await import(moduleUrl(loader))
  const { default: createPyodideModule } = await import(moduleUrl(assembly))

  // Pyodide 按固定文件名加载二进制文件。只从内存响应，不转发到网络。
  const indexURL = 'https://runtime.invalid/'
  self.fetch = async url => {
    switch (String(url)) {
      case indexURL + 'pyodide.asm.wasm':
        return new Response(wasm, { headers: { 'Content-Type': 'application/wasm' } })
      case indexURL + 'python_stdlib.zip':
        return new Response(stdlib)
      default:
        throw new Error('本地自测不支持网络访问或在线安装包。')
    }
  }
  return loadPyodide({
    indexURL,
    createPyodideModule,
    lockFileContents: lock,
    jsglobals: Object.create(null),
    stdin: () => null,
  })
}

self.onmessage = async event => {
  const port = event.ports[0]
  const { request, harness } = event.data
  try {
    const runtime = await loadRuntime(event.data)
    runtime.globals.set('request_json', JSON.stringify(request))
    port.postMessage({ type: 'ready' })
    const output = runtime.runPython(harness)
    if (typeof output !== 'string' || output.length > 200000) throw new Error('运行输出超出限制。')
    const result = JSON.parse(output)
    if (typeof result?.console !== 'string' || !Array.isArray(result.cases)
      || result.cases.length > request.cases.length || result.cases.some(test => !test || typeof test !== 'object')) {
      throw new Error('无法读取自测结果。')
    }
    port.postMessage({ type: 'result', result })
  } catch (error) {
    port.postMessage({ type: 'error', message: String(error).slice(-1800) })
  }
}
