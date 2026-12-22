// 沿用现有外部 Playwright，所有 API 请求使用虚构响应，不访问数据库或模型。
const assert = require('node:assert/strict')
const { chromium } = require('playwright')

const baseUrl = process.env.SCHOLARHUB_FRONTEND_URL || 'http://127.0.0.1:4178'
const now = '2026-09-06T08:00:00Z'
const emptyPage = { items: [], total: 0, page: 1, page_size: 20, total_pages: 0 }

async function main() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.SCHOLARHUB_BROWSER_PATH,
  })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const errors = []
  const recordWrites = []
  page.on('pageerror', error => errors.push(error.message))
  await page.addInitScript(() => sessionStorage.setItem('scholarhub.access_token', 'audit-test-token'))
  await page.route('**/api/v1/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const method = request.method()
    const respond = data => route.fulfill({ status: 200, json: data })
    if (path.endsWith('/users/me')) return respond({
      id: 1, username: 'audit_student', email: 'audit@example.com', is_active: true,
      created_at: now, updated_at: now,
    })
    if (path.endsWith('/campus/me')) return respond({ membership: null })
    if (path.endsWith('/projects')) return respond({ ...emptyPage, items: [{
      id: 7, name: '回归测试项目', description: null, difficulty: 'beginner',
      status: 'in_progress', language: 'Python', progress: 0,
      owner: { id: 1, username: 'audit_student' }, tags: [], created_at: now, updated_at: now,
    }], total: 1, total_pages: 1 })
    if (path.endsWith('/workspace/records')) {
      if (method === 'POST') {
        const input = request.postDataJSON()
        recordWrites.push(input)
        return respond({ ...input, id: 1, project: { id: 7, name: '回归测试项目' }, created_at: now })
      }
      return respond(emptyPage)
    }
    errors.push(`未预期的 API 请求 ${method} ${path}`)
    return route.fulfill({ status: 500, json: { error: 'Unexpected test request' } })
  })

  try {
    await page.goto(`${baseUrl}/workspace/records`)
    await page.getByRole('button', { name: '记录学习', exact: true }).click()
    await page.getByLabel('记录标题', { exact: true }).fill('项目实践回归')
    const types = page.locator('.workspace-form select').first()
    assert.deepEqual(await types.locator('option').evaluateAll(options => options.map(x => x.value)),
      ['study', 'project'])
    await types.selectOption('project')
    await page.getByRole('button', { name: '保存记录', exact: true }).click()
    await page.getByText('项目实践记录必须关联项目', { exact: true }).waitFor()
    assert.equal(recordWrites.length, 0)
    await page.getByRole('combobox', { name: /关联项目/ }).selectOption('7')
    await page.getByRole('button', { name: '保存记录', exact: true }).click()
    await page.getByText('学习记录已保存', { exact: true }).waitFor()
    assert.equal(recordWrites.length, 1)
    assert.equal(recordWrites[0].project_id, 7)
    assert.deepEqual(errors, [])
    console.log('PASS: 学习记录类型和项目关联校验')
  } catch (error) {
    console.error({ url: page.url(), text: await page.locator('body').innerText(), errors })
    throw error
  } finally {
    await browser.close()
  }
}

main().catch(error => { console.error(error); process.exitCode = 1 })
