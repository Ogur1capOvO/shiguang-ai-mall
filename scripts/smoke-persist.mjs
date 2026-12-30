// 数据持久化测试（MySQL 版）：后台改动 → 刷新浏览器 → 数据仍在
//
// 前置：pnpm server:python + npm run dev + 无头 Chrome（9222）
// 用法：node scripts/smoke-persist.mjs
const CDP = 'http://127.0.0.1:9222'
const APP = 'http://localhost:5273'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function main() {
  const targets = await (await fetch(`${CDP}/json/list`)).json()
  const page = targets.find((t) => t.type === 'page')
  if (!page) throw new Error('没有可用的 page target')

  const ws = new WebSocket(page.webSocketDebuggerUrl)
  const pending = new Map()
  const consoleErrors = []
  let id = 0

  ws.addEventListener('message', (ev) => {
    const msg = JSON.parse(ev.data)
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id)
      pending.delete(msg.id)
      msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result)
    }
    if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
      consoleErrors.push(msg.params.args.map((a) => a.value ?? a.description).join(' '))
    }
    if (msg.method === 'Runtime.exceptionThrown') {
      const d = msg.params.exceptionDetails
      consoleErrors.push(`${d.text} ${d.exception?.description || ''}`)
    }
  })

  await new Promise((res, rej) => {
    ws.addEventListener('open', res)
    ws.addEventListener('error', rej)
  })

  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const myId = ++id
      pending.set(myId, { resolve, reject })
      ws.send(JSON.stringify({ id: myId, method, params }))
    })

  const js = async (expression) => {
    const res = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
    if (res.exceptionDetails) {
      throw new Error(`evaluate failed: ${res.exceptionDetails.text} ${res.exceptionDetails.exception?.description || ''}\n--- ${String(expression).slice(0, 300)}`)
    }
    return res.result.value
  }

  const checks = []
  const check = (name, ok, extra = '') => checks.push({ name, ok: Boolean(ok), extra: extra === undefined ? '' : String(extra) })

  const waitFor = async (selector, timeout = 10000) => {
    const start = Date.now()
    while (Date.now() - start < timeout) {
      if (await js(`Boolean(document.querySelector(${JSON.stringify(selector)}))`)) return true
      await sleep(150)
    }
    return false
  }

  const go = async (path, selector = '', wait = 900) => {
    await send('Page.navigate', { url: APP + path })
    await sleep(wait)
    if (selector) await waitFor(selector)
  }

  const helpers = `
    window.__t = {
      q: (s) => document.querySelector(s),
      all: (s) => [...document.querySelectorAll(s)],
      text: (s) => (document.querySelector(s)?.textContent || '').trim(),
      texts: (s) => [...document.querySelectorAll(s)].map(e => e.textContent.trim()),
      clickText: (s, t) => { const el = [...document.querySelectorAll(s)].find(e => e.textContent.replace(/\\s+/g,'').includes(t)); if (!el) throw new Error('missing text ' + t + ' in ' + s); el.click(); return true },
      toasts: () => [...document.querySelectorAll('.toast')].map(e => e.textContent.trim()),
      api: (path, options) => fetch('/api' + path, options).then(r => r.json()),
      token: () => localStorage.getItem('sg_admin_token')
    };
    window.confirm = () => true;
  `

  await send('Runtime.enable')
  await send('Page.enable')

  /* 0. 真实登录（数据现在都在 MySQL，浏览器本地没有快照了） */
  await go('/admin/products', '.login-card', 600)
  await js(`(async () => {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' })
    });
    const payload = await res.json();
    localStorage.setItem('sg_admin_token', payload.data.token);
    localStorage.setItem('sg_admin_user', JSON.stringify(payload.data.user));
    return payload.data.user.role;
  })()`)

  await js(`fetch('/api/admin/demo/reset', { method: 'POST', headers: { Authorization: 'Bearer ' + localStorage.getItem('sg_admin_token') } }).then(r => r.json())`)

  /* 1. 初始状态（来自 MySQL） */
  await go('/admin/products', '.data-table tbody tr')
  await js(helpers)
  const baseTotal = Number(await js(`(async () => {
    const res = await __t.api('/admin/products?size=1', { headers: { Authorization: 'Bearer ' + __t.token() } });
    return res.data.total;
  })()`))
  check('初始商品数与数据库一致', Number(await js('__t.text(".f-note b")')) === baseTotal, `${await js('__t.text(".f-note b")')} vs ${baseTotal}`)
  check('首行状态为在售', (await js('__t.text(".data-table tbody tr .tag")')) === '在售', await js('__t.text(".data-table tbody tr .tag")'))

  /* 2. 改数据：下架第一件 */
  await js('__t.clickText(".data-table tbody tr .ops i", "下架")')
  await sleep(1300)
  check('下架立即生效', (await js('__t.text(".data-table tbody tr .tag")')) === '已下架', await js('__t.text(".data-table tbody tr .tag")'))

  /* 3. 整页刷新后仍然生效（写进了 MySQL） */
  await go('/admin/products', '.data-table tbody tr')
  await js(helpers)
  check('刷新后仍是已下架（数据库持久化）', (await js('__t.text(".data-table tbody tr .tag")')) === '已下架', await js('__t.text(".data-table tbody tr .tag")'))
  check('刷新后商品数不变', Number(await js('__t.text(".f-note b")')) === baseTotal, await js('__t.text(".f-note b")'))

  /* 4. 用户端看到同一份数据 */
  await go('/product/1', '.detail-info h1')
  await js(helpers)
  check('用户端详情正常渲染', (await js('__t.q(".detail-info h1")')) !== null, await js('__t.text(".detail-info h1")'))
  check('后台下架后用户端按钮变「商品已下架」', (await js('__t.text(".add-cart")')) === '商品已下架', await js('__t.text(".add-cart")'))
  check('下架商品不可加购', Boolean(await js('__t.q(".add-cart")?.disabled')))

  /* 5. 通过接口新增商品 → 刷新后还在 */
  const newId = await js(`(async () => {
    const res = await __t.api('/admin/products', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + __t.token() },
      body: JSON.stringify({
        sku: 'PERSIST-' + Date.now(),
        name: '持久化测试商品',
        categoryId: 2,
        price: 123,
        marketPrice: 199,
        stock: 9,
        offShelf: false,
        images: ['/images/headphone.jpg'],
        specs: [{ name: '颜色', values: [{ label: '黑', delta: 0 }] }],
        skus: [{ spec: { 颜色: '黑' }, price: 123, stock: 9 }]
      })
    });
    return res.data?.id;
  })()`)
  check('接口新增商品成功', Boolean(newId), newId)

  await go('/admin/products', '.data-table tbody tr')
  await js(helpers)
  check('刷新后商品数 +1（新增保留）', Number(await js('__t.text(".f-note b")')) === baseTotal + 1, await js('__t.text(".f-note b")'))
  await js(`__t.clickText(".pg-btns button", "3")`)
  await sleep(900)
  check('新商品出现在列表', (await js('__t.texts(".data-table tbody .cell-prod b")')).includes('持久化测试商品'), JSON.stringify(await js('__t.texts(".data-table tbody .cell-prod b")')))

  /* 6. 清理：删除新商品 + 恢复上架 → 回到 16 件 */
  await js(`(async () => {
    const res = await __t.api('/admin/products/${newId}', { method: 'DELETE', headers: { Authorization: 'Bearer ' + __t.token() } });
    return res.code;
  })()`)
  await go('/admin/products', '.data-table tbody tr')
  await js(helpers)
  await js('__t.clickText(".data-table tbody tr .ops i", "上架")')
  await sleep(1300)
  check('恢复上架', (await js('__t.text(".data-table tbody tr .tag")')) === '在售', await js('__t.text(".data-table tbody tr .tag")'))
  check('清理后回到基线', Number(await js('__t.text(".f-note b")')) === baseTotal, await js('__t.text(".f-note b")'))

  const pass = checks.filter((c) => c.ok).length
  console.log(`\n===== 持久化测试（MySQL） ${pass}/${checks.length} 通过 =====`)
  for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.extra ? `   ← ${c.extra}` : ''}`)
  console.log(consoleErrors.length ? `\n控制台错误 ${consoleErrors.length} 条：\n` + consoleErrors.map((e) => '  ! ' + e).join('\n') : '\n控制台错误：无')

  ws.close()
  process.exit(pass === checks.length && consoleErrors.length === 0 ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
