// S09浏览器验收：Mock交互与隔离MySQL/Fake API分开记录。禁止收费调用。
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { execFileSync } = require('node:child_process')
const { randomUUID } = require('node:crypto')
const { chromium } = require('playwright')
const root = path.resolve(__dirname, '../..')
const mode = process.argv[2] || 'mock'
const resumeTail = mode === 'real' && process.env.S09_TAIL_ONLY === '1'
assert(['mock', 'real', 'restart'].includes(mode))
const output = path.join(root, '开发相关文档/阶段报告/AI大数据改造/V2/S09-证据', mode)
const url = process.env.SCHOLARHUB_FRONTEND_URL || 'http://127.0.0.1:4197'
const api = 'http://127.0.0.1:56593/api/v1'
const templates = JSON.parse(execFileSync(path.join(root, 'backend/.venv/Scripts/python.exe'), ['-B', '-X', 'utf8', '-c', 'import json; from app.practice.templates import ACTIVE_TEMPLATES, public_template; print(json.dumps([public_template(*k) for k in ACTIVE_TEMPLATES],ensure_ascii=False))'], { cwd: path.join(root, 'backend'), encoding: 'utf8' }))
const [template, groupTask] = templates
const now = new Date().toISOString()
const project = id => ({ id, name: `S09 ${mode} 步骤式实践`, description: '用 CSV 练习逐行校验与统计，保留自己的提交过程。', difficulty: 'beginner', status: 'not_started', tags: [], language: 'Python', framework: null, frontend: null, backend: null, database: null, requirements: [], output_requirement: '提交纯函数及可选的自测记录', progress: 0, created_at: now, updated_at: now })
const values = id => ({ project_name: project(id).name, difficulty: 'beginner', language: 'Python', framework: null, frontend: null, backend: null, database: null, requirements: [], output_requirement: project(id).output_requirement, architecture: null, features: [], constraints: [], extensions: {} })
const ctx = id => ({ project_id: id, version: 1, values: values(id), field_metadata: {}, updated_at: now, source: { type: 'project', id, node_key: null }, is_stale: false, stale_fields: [], stale_node_ids: [] })
const clone = value => JSON.parse(JSON.stringify(value))
const findings = [], calls = [], errors = []
const evidence = { mode, model: 'fake', real_model_calls: 0, checks: findings, errors, screenshots: [] }
const check = async (name, task) => {
  evidence.current_check = name
  fs.writeFileSync(path.join(output, 'progress.json'), JSON.stringify({ current_check: name, completed: findings, recent_calls: calls.slice(-8) }, null, 2))
  await task(); findings.push({ name, passed: true })
}
const code1 = '# S09 version 1\ndef summarize_records(csv_text: str) -> dict:\n    return {}\n'
const code2 = '# S09 version 2\ndef summarize_records(csv_text: str) -> dict:\n    return {"record_count": 0}\n'

async function installMock(page) {
  const contexts = { 701: ctx(701), 702: ctx(702) }, sessions = new Map()
  let conflict = false, heldReview = null, releaseReview, heldContext = null
  const goals = {}
  const response = (route, data, status = 200) => route.fulfill({ status, json: clone(data) })
  await page.route('**/api/v1/**', async route => {
    const req = route.request(), pathname = new URL(req.url()).pathname.replace('/api/v1', ''), body = req.postDataJSON()
    calls.push({ path: pathname, method: req.method(), action: body?.action })
    if (pathname === '/practice-templates') return response(route, templates)
    if (pathname === '/users/me') return response(route, { id: 3, username: 's09_fixture', email: 's09@example.invalid', is_active: true, created_at: now })
    if (pathname === '/campus/me') return response(route, { membership: null })
    const p = pathname.match(/^\/projects\/(\d+)(?:\/(.*))?$/)
    if (p) {
      const id = Number(p[1]), tail = p[2]
      if (!tail) return response(route, { ...project(id), ...contexts[id].values, description: goals[id] ?? project(id).description, name: contexts[id].values.project_name })
      if (tail === 'context') {
        if (req.method() === 'GET') {
          if (heldContext?.id === id) { const gate = heldContext; heldContext = null; gate.entered(); await gate.promise }
          return response(route, contexts[id])
        }
        if (conflict) { conflict = false; contexts[id].version++; contexts[id].values.output_requirement = '另一个窗口的交付要求'; return response(route, { error: { message: '版本冲突' } }, 409) }
        Object.assign(contexts[id].values, body.values); contexts[id].version++
        return response(route, { context: contexts[id], changed_fields: Object.keys(body.values), stale_node_ids: [] })
      }
      if (tail === 'practice-sessions') {
        if (req.method() === 'GET') return response(route, [...sessions.values()].filter(item => item.project_id === id).reverse())
        const template = templates.find(t => t.template_id === body.template_id && t.template_version === body.template_version)
        const item = { id: randomUUID(), owner_user_id: 3, project_id: id, template_id: template.template_id, template_version: '1.0', context_version: contexts[id].version, context_snapshot: { version: contexts[id].version, values: contexts[id].values }, current_step_key: 'understand', status: 'ready', revision: 1, template, attempts: [], current_attempt: null, outputs: {}, active_result: null, active_action: null, model_request: null, created_at: now, updated_at: now }
        sessions.set(item.id, item); return response(route, item, 201)
      }
    }
    const match = pathname.match(/^\/practice-sessions\/([^/]+)(?:\/(actions|attempts))?$/)
    if (match) {
      const item = sessions.get(match[1]); assert(item)
      if (!match[2]) return response(route, item)
      if (body.expected_revision !== item.revision) return response(route, { error: { message: '版本已变化' } }, 409)
      if (match[2] === 'attempts') {
        item.attempts.forEach(a => { a.is_current = false; a.can_confirm = false; a.candidate_stale = true })
        const attempt = { id: randomUUID(), attempt_no: item.attempts.length + 1, step_key: 'implement', status: 'submitted', code: body.code, declared_output: body.declared_output, self_statement: body.self_statement, is_current: true, candidate_stale: false, can_confirm: true, operation_id: null, ai_request_id: null, created_at: now, reviewed_at: null }
        attempt.feedback = { schema_version: 'practice-feedback/1.0', binding: { attempt_id: attempt.id, attempt_no: attempt.attempt_no, template_version: '1.0', context_version: item.context_version, submitted_revision: item.revision + 1 }, self_statement: { source: 'student_declaration', value: body.self_statement }, submitted_output_match: { source: 'server_fixed_value_comparison', matched: false, checks: item.template.public_output_vectors.map(v => ({ test_id: v.test_id, matched: false })), code_executed: false }, ai_static_review: null, personal_confirmation: null, teacher_confirmation: null }
        item.attempts.push(attempt); item.current_attempt = attempt; item.status = 'waiting_confirmation'; item.active_result = item.model_request = null; item.revision++
        return response(route, item, 201)
      }
      const action = body.action
      if (action === 'cancel') item.status = 'cancelled'
      else if (action === 'resume') item.status = item.current_attempt ? 'waiting_confirmation' : item.current_step_key === 'understand' ? 'ready' : 'waiting_submission'
      else if (action === 'confirm') {
        if (item.current_step_key === 'understand') { item.current_step_key = 'implement'; item.status = 'waiting_submission' }
        else { item.status = 'completed'; item.current_attempt.can_confirm = false; item.current_attempt.feedback.personal_confirmation = { source: 'student_review_confirmation', actor_user_id: 3, confirmed_at: now, ai_request_id: item.current_attempt.ai_request_id, criteria: [] } }
      } else {
        item.model_request = { id: calls.length, provider: 'fake', model: 'fake-s09', status: 'completed', prompt_tokens: 10, completion_tokens: 10, error_code: null }
        if (action === 'review') {
          if (item.current_attempt.code.includes('FAIL_ADVICE')) { item.status = 'failed'; item.model_request.status = 'failed'; item.model_request.error_code = 'upstream_error'; item.current_attempt.feedback.review_error = { source: 'ai_static_review', code: 'upstream_error', ai_request_id: item.model_request.id } }
          else {
            const review = { summary: 'Fake：返回字段可进一步自查。', overall: 'needs_changes', criteria: item.template.criteria.map(c => ({ criterion_id: c.criterion_id, verdict: 'unknown', reason: 'Fake 工程样例；信息不足，建议自行核对。', issue_type: null, evidence_span: null, suggested_self_test: '核对公开输入和五字段', next_action: '自行决定是否修改' })) }
            item.current_attempt.feedback.ai_static_review = { source: 'ai_static_review', ai_request_id: item.model_request.id, operation_id: randomUUID(), review, code_executed: false }; item.current_attempt.ai_request_id = item.model_request.id
          }
          if (item.current_attempt.code.includes('HOLD_ADVICE')) {
            const late = clone(item); item.status = 'running'; item.revision++
            heldReview = new Promise(resolve => { releaseReview = resolve })
            await heldReview; return response(route, late)
          }
        } else { item.active_result = { summary: 'Fake 工程说明', guidance: ['逐行区分未知分钟和已知零'], checks: ['核对公开 T01/T04'] }; item.outputs.understand = item.active_result; item.status = 'waiting_confirmation' }
      }
      item.revision++; return response(route, item)
    }
    throw new Error(`unexpected_mock_endpoint:${req.method()}:${pathname}`)
  })
  return { contexts, sessions, goal: (id, value) => { goals[id] = value }, conflict: () => { conflict = true }, release: () => releaseReview?.(), held: () => Boolean(heldReview), holdContext: id => { let release, entered; const promise = new Promise(resolve => { release = resolve }), ready = new Promise(resolve => { entered = resolve }); heldContext = { id, promise, entered }; return { release, ready } } }
}

async function replaceCode(page, code) {
  const editor = page.getByRole('textbox', { name: /函数代码/ })
  await editor.focus()
  await editor.press('Control+a')
  await page.keyboard.insertText(code)
}

async function checkPython(page) {
  const mock = await installMock(page)
  const button = name => page.getByRole('button', { name, exact: true })
  await page.goto(url + '/projects/701/ai')
  await page.getByRole('textbox', { name: '交付要求', exact: true }).fill('CSV 统计结果')
  await button('保存 Context v1').click()
  await page.getByRole('link', { name: '进入编程实践', exact: true }).click()
  await button('创建新实践').click()
  page.once('dialog', dialog => dialog.accept())
  await button('请求本步 AI 说明').click()
  await page.getByText('Fake 工程说明', { exact: true }).waitFor()
  await page.getByText('逐行区分未知分钟和已知零', { exact: true }).waitFor()
  await page.getByText('核对公开 T01/T04', { exact: true }).waitFor()
  await page.getByRole('checkbox', { name: /我已阅读本次任务说明/ }).check()
  await button('已阅读，开始实现').click()
  await button('编写与运行代码').click()
  const editor = page.getByRole('textbox', { name: /函数代码/ })
  const output = page.getByRole('region', { name: '运行结果' })
  const requests = calls.length
  async function run(code, expected) {
    await replaceCode(page, code)
    await button('运行代码').click()
    await output.getByText(expected).first().waitFor({ timeout: 50000 })
  }
  await editor.press('Control+a')
  await editor.pressSequentially('pri')
  await editor.press('Control+Space')
  await page.getByRole('option', { name: 'print', exact: true }).waitFor()
  await editor.press('Escape')
  await replaceCode(page, 'if True:')
  await editor.press('Enter')
  await page.keyboard.insertText('print("你好，Python")')
  await editor.press('Control+Enter')
  await output.getByText('你好，Python').waitFor({ timeout: 50000 })
  await replaceCode(page, 'x'.repeat(12001))
  await page.getByText(/请将代码缩短/).waitFor()
  assert(await button('运行代码').isDisabled())
  assert(await button('保存为新的提交').isDisabled())
  await run('print(1 / 0)', /ZeroDivisionError/)
  await run('while True: pass', '正在运行…')
  await button('停止运行').click()
  await output.getByText(/已停止运行/).waitFor()
  await page.getByLabel('运行方式').selectOption('samples')
  await run(code1, /通过 0 \/ 2/)
  const outputs = Object.fromEntries(template.public_output_vectors.map(test => [test.input_csv, test.expected]))
  const fixtureCode = [
    'calls = 0',
    'def summarize_records(csv_text):',
    '    global calls',
    '    calls += 1',
    '    assert calls == 1',
    '    return ' + JSON.stringify(outputs) + '[csv_text]',
    'if __name__ == "__main__":',
    '    print(input())',
  ].join('\n')
  await run(fixtureCode, /通过 2 \/ 2/)
  await page.getByLabel('运行方式').selectOption('csv')
  await button('运行代码').click()
  await output.getByText(/"known_minutes": 30/).waitFor()
  await page.getByLabel('运行方式').selectOption('script')
  await page.getByText('标准输入（可选）').click()
  await page.getByRole('textbox', { name: '标准输入' }).fill('脚本入口')
  await button('运行代码').click()
  await output.getByText('脚本入口').waitFor()
  await replaceCode(page, code2)
  await output.getByText('等待运行').waitFor()
  assert.equal(calls.length, requests, '本地自测期间不应调用业务接口')
  const disclosure = page.getByText('附上自测声明与输出（可选）')
  const declaration = page.getByLabel('自测声明（本人提供）')
  const declared = page.getByLabel(/声明输出 JSON/)
  await disclosure.click()
  await declared.fill('{"T01": {"record_count": 3}}')
  await declaration.selectOption('true')
  await button('保存为新的提交').click()
  await page.getByText('提交 1 的审阅材料').waitFor()
  assert.equal(calls.filter(call => call.path.endsWith('/attempts')).length, 1)
  assert.equal(await page.getByLabel('所选提交代码').textContent(), code2)
  await button('修改并追加新版本').click()
  await disclosure.click()
  assert.equal(await declared.inputValue(), '')
  assert.equal(await declaration.inputValue(), 'unset')
  await declared.fill('{"T01": {}}')
  await declaration.selectOption('true')
  await replaceCode(page, code1)
  await page.getByText(/原自测声明和输出已清空/).waitFor()
  assert.equal(await declared.inputValue(), '')
  assert.equal(await declaration.inputValue(), 'unset')
  await button('保存为新的提交').click()
  await page.getByText('提交 2 的审阅材料').waitFor()
  const [first, second] = [...mock.sessions.values()][0].attempts
  assert.equal(first.self_statement, true)
  assert.deepEqual(first.declared_output, { T01: { record_count: 3 } })
  assert.equal(second.self_statement, null)
  assert.deepEqual(second.declared_output, {})
  assert.equal(second.code, code1)
  const previous = [...mock.sessions.keys()][0]
  await page.getByLabel('选择新实践题目').selectOption({ index: 1 })
  await button('创建新实践').click()
  await page.getByRole('checkbox', { name: /我已阅读本次任务说明/ }).check()
  await button('已阅读，开始实现').click()
  await button('编写与运行代码').click()
  await editor.getByText(/group_minutes/).first().waitFor()
  await page.getByLabel('运行方式').selectOption('samples')
  await run('def group_minutes(csv_text): return {}', /通过 0 \/ 2/)
  const groups = Object.fromEntries(groupTask.public_output_vectors.map(t => [t.input_csv, t.expected]))
  await run('def group_minutes(csv_text): return ' + JSON.stringify(groups) + '[csv_text]', /通过 2 \/ 2/)
  await button('保存为新的提交').click()
  await page.getByText('提交 1 的审阅材料').waitFor()
  await page.getByRole('checkbox', { name: /我已审阅当前提交/ }).check()
  await button('已审阅，结束本次实践').click()
  await page.getByText(/本人已审阅，本次实践已结束/).waitFor()
  await page.getByLabel('实践历史').selectOption(previous)
  await page.getByText('提交 2 的审阅材料').waitFor()
  assert.equal(await page.getByLabel('所选提交代码').textContent(), code1)
  await page.goto(url + '/workflows/1')
  await page.waitForURL('**/projects')
}

async function main() {
  if (mode === 'mock' && process.argv.includes('--python')) {
    const browser = await chromium.launch({ headless: true, executablePath: process.env.SCHOLARHUB_BROWSER_PATH })
    try {
      const page = await browser.newPage()
      page.on('pageerror', error => errors.push(error.message))
      await page.addInitScript(() => {
        if (window === window.top) sessionStorage.setItem('scholarhub.access_token', 's09-mock')
      })
      await checkPython(page)
      assert.deepEqual(errors, [])
      console.log('项目资料保存、模拟 AI 讲解、Python 运行与停止、样例核对、独立提交和旧链接跳转通过')
    } finally {
      await browser.close()
    }
    return
  }
  fs.mkdirSync(output, { recursive: true })
  if (fs.existsSync(path.join(output, 'results.json')) && mode === 'mock') {
    let previous = 1
    while (fs.existsSync(path.join(output, `results-attempt-${previous}.json`))) previous++
    fs.copyFileSync(path.join(output, 'results.json'), path.join(output, `results-attempt-${previous}.json`))
  }
  const browser = await chromium.launch({ headless: true, executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' })
  const deadline = setTimeout(() => {
    evidence.passed = false; evidence.failure = `浏览器脚本超时：${evidence.current_check}`
    fs.writeFileSync(path.join(output, 'results.json'), JSON.stringify(evidence, null, 2))
    browser.close().finally(() => process.exit(1))
  }, 180000)
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, permissions: ['clipboard-read', 'clipboard-write'] })
    const page = await context.newPage()
    page.on('pageerror', e => errors.push(e.message))
    page.on('dialog', d => d.accept())
    await page.addInitScript(token => {
      if (window === window.top) sessionStorage.setItem('scholarhub.access_token', token)
    }, mode === 'mock' ? 's09-mock' : process.env.S09_TOKEN)
    const mock = mode === 'mock' ? await installMock(page) : null
    let projectId = mode === 'mock' ? 701 : Number(process.env.S09_PROJECT)
    assert(Number.isSafeInteger(projectId))
    const goto = async target => { await page.goto(url + target); await page.getByRole('heading', { name: /项目准备|实践工作台/ }).waitFor() }
    const requestCount = () => calls.filter(c => ['start', 'hint', 'review', 'explain', 'continue'].includes(c.action)).length
    const screenshot = async name => {
      const file = path.join(output, name); await page.evaluate(() => scrollTo(0, 0))
      await page.screenshot({ path: file, fullPage: true }); evidence.screenshots.push(file)
      await page.screenshot({ path: file.replace('.png', '-viewport.png') })
    }
    const overflow = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'horizontal_overflow')
    const currentSession = async () => {
      const id = new URL(page.url()).searchParams.get('session')
      assert(id)
      return id
    }
    const newPractice = async () => {
      await page.getByRole('button', { name: '创建新实践', exact: true }).click()
      await page.getByRole('button', { name: '请求本步 AI 说明', exact: true }).waitFor()
      await page.getByRole('button', { name: '请求本步 AI 说明', exact: true }).click()
      await page.getByRole('checkbox', { name: '我已阅读本次任务说明，准备自行实现' }).check()
      await page.getByRole('button', { name: '已阅读，开始实现', exact: true }).click()
      await page.getByRole('button', { name: '编写与运行代码', exact: true }).waitFor()
      return currentSession()
    }
    const submit = async code => {
      await page.getByRole('button', { name: /编写与运行代码|修改并追加新版本/ }).click()
      await replaceCode(page, code)
      await page.getByRole('button', { name: '保存为新的提交', exact: true }).click()
      await page.getByRole('button', { name: '已审阅，结束本次实践', exact: true }).waitFor()
    }
    const finish = async () => { await page.getByRole('checkbox', { name: /我已审阅当前提交/ }).check(); await page.getByRole('button', { name: '已审阅，结束本次实践', exact: true }).click(); await page.getByText(/本人已审阅，本次实践已结束/).waitFor() }
    if (mode === 'restart') {
      const result = JSON.parse(fs.readFileSync(path.join(output, '../real/results.json'), 'utf8'))
      await goto(`/projects/${projectId}/practice?session=${result.restore_session}`)
      await page.getByRole('button', { name: '已审阅，结束本次实践', exact: true }).waitFor()
      assert.equal(await page.getByLabel('所选提交代码').textContent(), code2)
      findings.push({ name: '服务进程重启后读取同一当前attempt/安全等待点', passed: true })
      await screenshot('restart-restored.png'); await overflow()
    } else {
      if (resumeTail) {
        const priorPath = path.join(output, 'results.json'), prior = JSON.parse(fs.readFileSync(priorPath, 'utf8'))
        let suffix = 1
        while (fs.existsSync(path.join(output, `results-before-tail-${suffix}.json`))) suffix++
        fs.copyFileSync(priorPath, path.join(output, `results-before-tail-${suffix}.json`))
        findings.push(...prior.checks); evidence.screenshots.push(...prior.screenshots); evidence.restore_session = prior.restore_session
      }
      if (!resumeTail) {
      await check('项目准备：题库入口、已定技术、无需生成草案入口', async () => {
        await goto(`/projects/${projectId}/ai`)
        if (await page.getByRole('button', { name: '创建项目 Context', exact: true }).count()) await page.getByRole('button', { name: '创建项目 Context', exact: true }).click()
        await page.getByRole('link', { name: '进入编程实践', exact: true }).waitFor()
        assert.equal(await page.getByRole('link', { name: '在项目详情维护目标', exact: true }).getAttribute('href'), `/projects/${projectId}`)
        await page.getByText('本人已定技术', { exact: true }).waitFor(); await screenshot('preparation-desktop.png'); await overflow()
        await page.setViewportSize({ width: 390, height: 844 }); await screenshot('preparation-390.png'); await overflow(); await page.setViewportSize({ width: 1440, height: 1000 })
      })
      if (mock) await check('目标维护入口与刷新保留当前资料草稿', async () => {
        await page.getByRole('textbox', { name: '交付要求', exact: true }).fill('本页需要保留的草稿')
        mock.goal(701, '在项目详情保存后的新目标')
        await page.getByRole('button', { name: '刷新目标与资料', exact: true }).click()
        await page.getByText('在项目详情保存后的新目标', { exact: true }).waitFor()
        assert.equal(await page.getByRole('textbox', { name: '交付要求', exact: true }).inputValue(), '本页需要保留的草稿')
      })
      if (mock) await check('保存冲突保留草稿、读取最新后合并、不串项目', async () => {
        await page.getByRole('textbox', { name: '交付要求', exact: true }).fill('本页需要保留的草稿')
        mock.conflict(); await page.getByRole('button', { name: '保存 Context v1', exact: true }).click()
        await page.getByText(/你的草稿仍保留/).waitFor()
        await page.getByRole('button', { name: '载入最新版本，保留草稿', exact: true }).click()
        assert.equal(await page.getByRole('textbox', { name: '交付要求', exact: true }).inputValue(), '本页需要保留的草稿')
        await page.getByRole('button', { name: '保存 Context v2', exact: true }).click()
        await page.getByRole('link', { name: '进入编程实践', exact: true }).waitFor()
      })
      await page.getByRole('link', { name: '进入编程实践', exact: true }).click()
      await check('首次提交后直接本人结束，不请求implement建议', async () => {
        const before = requestCount()
        if (process.env.S09_RESUME_FIRST_SESSION && mode === 'real') {
          await goto(`/projects/${projectId}/practice?session=${process.env.S09_RESUME_FIRST_SESSION}`)
          await page.getByRole('button', { name: '已审阅，结束本次实践', exact: true }).waitFor()
          assert.equal(await page.getByLabel('所选提交代码').textContent(), code1)
        } else { await newPractice(); await submit(code1) }
        assert.equal(await page.getByText('未提供正式教师确认', { exact: true }).count(), 1); await finish(); if (mock) assert.equal(requestCount(), before + 1)
      })
      await check('建议后自选修改、不可覆盖历史、复制绑定所选版本', async () => {
        await newPractice(); await submit(code1)
        await page.getByRole('button', { name: '获取当前提交的 AI 建议', exact: true }).click()
        await page.getByText(/Fake.*返回字段|Fake.*工程建议/).first().waitFor()
        // needs_changes仍能直接结束，用户自行选择修改。
        assert(await page.getByRole('button', { name: '已审阅，结束本次实践', exact: true }).isVisible())
        await submit(code2)
        const select = page.getByRole('combobox', { name: '查看提交版本', exact: true })
        const options = await select.locator('option').evaluateAll(items => items.map(i => i.value))
        assert.equal(options.length, 2); await select.selectOption(options[0])
        await page.getByRole('button', { name: '复制所选提交的代码', exact: true }).click()
        assert.equal((await page.evaluate(() => navigator.clipboard.readText())).replaceAll('\r\n', '\n'), code1)
        assert.equal(await page.getByRole('button', { name: '已审阅，结束本次实践', exact: true }).count(), 0)
        await select.selectOption(options[1]); assert.equal(await page.getByLabel('所选提交代码').textContent(), code2)
        await screenshot('workbench-desktop.png'); await overflow()
        await page.setViewportSize({ width: 390, height: 844 }); await screenshot('workbench-390.png'); await overflow()
        await page.setViewportSize({ width: 1440, height: 1000 }); await finish()
      })
      await check('无提交继续等待，取消后恢复不自动调用模型', async () => {
        await newPractice(); assert.equal(await page.getByRole('button', { name: '已审阅，结束本次实践', exact: true }).count(), 0)
        const before = requestCount(); await page.getByRole('button', { name: '取消本次会话', exact: true }).click()
        await page.getByRole('button', { name: '恢复安全等待', exact: true }).click()
        await page.getByRole('button', { name: '编写与运行代码', exact: true }).waitFor(); if (mock) assert.equal(requestCount(), before)
      })
      await check('建议失败、恢复后本人结束', async () => {
        await submit(code1 + '# FAIL_ADVICE\n'); await page.getByRole('button', { name: '获取当前提交的 AI 建议', exact: true }).click()
        await page.getByText('AI 请求未完成', { exact: true }).first().waitFor()
        await page.getByRole('button', { name: '恢复安全等待', exact: true }).click(); await finish()
      })
      if (mock) await check('取消后迟到模型响应不覆盖恢复和新提交', async () => {
        await newPractice(); await submit(code1 + '# HOLD_ADVICE\n')
        await page.getByRole('button', { name: '获取当前提交的 AI 建议', exact: true }).click(); await page.waitForFunction(() => document.body.innerText.includes('请求已发送'))
        await page.getByRole('button', { name: '取消本次会话', exact: true }).click(); await page.getByRole('button', { name: '恢复安全等待', exact: true }).click()
        await submit(code2); assert(mock.held()); mock.release(); await page.waitForTimeout(250)
        assert.equal(await page.getByLabel('所选提交代码').textContent(), code2)
      })
      await check('刷新重入保留当前attempt与等待点', async () => {
        await newPractice(); await submit(code2); evidence.restore_session = await currentSession()
        await page.reload(); await page.getByRole('button', { name: '已审阅，结束本次实践', exact: true }).waitFor(); assert.equal(await page.getByLabel('所选提交代码').textContent(), code2)
      })
      if (mock) await check('长代码在390px内部滚动、控件具有键盘焦点', async () => {
        await submit(code2 + '# ' + '中文长行'.repeat(1000) + '\n')
        await page.setViewportSize({ width: 390, height: 844 }); await overflow()
        const block = page.getByLabel('所选提交代码')
        assert(await block.evaluate(item => item.scrollWidth > item.clientWidth))
        await block.focus(); assert(await block.evaluate(item => document.activeElement === item))
        await page.setViewportSize({ width: 1440, height: 1000 })
      })
      }
      if (mode === 'real') {
        if (!findings.some(item => item.name === '资料更新保留旧实践快照' && item.passed)) await check('资料更新保留旧实践快照', async () => {
          await goto(`/projects/${projectId}/ai`)
          await page.getByRole('textbox', { name: '核心功能', exact: true }).fill('本人补充：保留提交版本')
          await page.getByRole('button', { name: `保存 Context v${process.env.S09_CONTEXT_VERSION}`, exact: true }).click()
          await page.getByRole('link', { name: '进入编程实践', exact: true }).waitFor()
          await goto(`/projects/${projectId}/practice?session=${evidence.restore_session}`)
          await page.getByText(/本次实践使用资料 v\d+，项目最新为 v\d+/).waitFor()
          assert.equal(await page.getByLabel('所选提交代码').textContent(), code2)
        })
      }
      if (mock) {
        await check('快速切换项目后丢弃旧Context迟到响应', async () => {
          mock.contexts[702].values.project_name = '快速切换项目702'
          await goto('/projects/702/ai')
          const held = mock.holdContext(701)
          await page.evaluate(async () => { await document.querySelector('#app').__vue_app__.config.globalProperties.$router.push('/projects/701/ai') })
          try {
            await Promise.race([held.ready, new Promise((_, reject) => setTimeout(() => reject(new Error('旧项目Context屏障未进入')), 5000))])
            await page.evaluate(async () => { await document.querySelector('#app').__vue_app__.config.globalProperties.$router.push('/projects/702/ai') })
            await page.getByRole('textbox', { name: '项目名称', exact: true }).waitFor(); held.release(); await page.waitForTimeout(100)
            assert.equal(await page.getByRole('textbox', { name: '项目名称', exact: true }).inputValue(), '快速切换项目702')
          } finally { held.release() }
        })
        await check('错误项目的会话响应不渲染私有提交', async () => {
          await goto(`/projects/702/practice?session=${evidence.restore_session}`)
          await page.getByRole('alert').filter({ hasText: '实践加载失败，请检查权限后重试。' }).waitFor()
          assert.equal(await page.getByLabel('所选提交代码').count(), 0)
        })
      }
      if (mock) await check('退出账号清空私有页面、旧路由保留', async () => {
        await goto(`/projects/701/practice?session=${evidence.restore_session}`)
        await page.getByLabel('所选提交代码').waitFor()
        const routeModule = await page.evaluate(() => document.querySelector('#app').__vue_app__.config.globalProperties.$router.getRoutes().map(item => item.path))
        assert(!routeModule.includes('/workflows/:id')); assert(routeModule.includes('/projects/:id/ai'))
        await page.evaluate(() => document.querySelector('#app').__vue_app__.config.globalProperties.$pinia._s.get('auth').clearSession())
        await page.waitForFunction(() => !document.body.innerText.includes('# S09 version 2'))
      })
    }
    assert.equal(errors.length, 0, errors.join(';'))
    evidence.passed = true; evidence.mock_requests = mode === 'mock' ? calls : undefined
  } catch (e) { evidence.passed = false; evidence.failure = String(e.message); throw e }
  finally { clearTimeout(deadline); fs.writeFileSync(path.join(output, 'results.json'), JSON.stringify(evidence, null, 2)); await browser.close() }
}
main().catch(e => { console.error(e.message); process.exitCode = 1 })
