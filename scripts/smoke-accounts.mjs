// 账号管理 UI 端到端测试（真实后端 + SQLite）
//
// 前置：npm run dev 与 pnpm server:python 都在跑
// 用法：chrome --headless=new --remote-debugging-port=9222 --user-data-dir=%TEMP%\sg-chrome about:blank
//       node scripts/smoke-accounts.mjs
//
// 覆盖：后台真实登录 → 账号管理列表/统计 → 新建买家账号 → 该账号能在商城登录
//       → 管理员删除该账号 → 该账号无法再登录 → 不能删除自己
const CDP = 'http://127.0.0.1:9222'
const APP = 'http://localhost:5273'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

const stamp = Date.now().toString().slice(-6)
const newBuyer = `ui${stamp}@test.com`
const newBuyerPwd = 'buyer123456'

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

  const go = async (path, selector = '', wait = 800) => {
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
      click: (s, i = 0) => { const el = document.querySelectorAll(s)[i]; if (!el) throw new Error('missing ' + s); el.click(); return true },
      clickText: (s, t) => { const el = [...document.querySelectorAll(s)].find(e => e.textContent.replace(/\\s+/g,'').includes(t)); if (!el) throw new Error('missing text ' + t + ' in ' + s); el.click(); return true },
      fill: (s, v) => { const el = document.querySelector(s); const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v); el.dispatchEvent(new Event('input', { bubbles: true })); return el.value },
      fillPh: (ph, v) => { const el = [...document.querySelectorAll('input, textarea')].find(e => (e.placeholder || '').includes(ph)); if (!el) throw new Error('missing placeholder ' + ph); const proto = HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v); el.dispatchEvent(new Event('input', { bubbles: true })); return el.value },
      select: (s, v) => { const el = document.querySelector(s); el.value = v; el.dispatchEvent(new Event('change', { bubbles: true })); return el.value },
      enter: (s) => { const el = document.querySelector(s); el.dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter', keyCode: 13, bubbles: true })); return true },
      url: () => location.pathname + location.search,
      toasts: () => [...document.querySelectorAll('.toast')].map(e => e.textContent.trim())
    };
    window.confirm = () => true;
  `

  await send('Runtime.enable')
  await send('Page.enable')

  /* ---------- 0. 清登录态，走真实后台登录 ---------- */
  await go('/admin/login', '.login-card')
  await js('localStorage.clear(); sessionStorage.clear(); true')
  await go('/admin/login', '.login-card')
  await js(helpers)
  check('登录页已渲染', Boolean(await js('__t.q(".login-card")')))

  await js(`(() => {
    const set = (el, v) => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v);
      el.dispatchEvent(new Event('input', { bubbles: true }));
    };
    const inputs = document.querySelectorAll('.login-card .f-input input');
    set(inputs[0], 'admin@shiguang.com');
    set(inputs[1], 'admin123');
    return true;
  })()`)
  await js('__t.clickText(".btn-primary", "登")')
  await sleep(1800)
  check('真实后端登录成功进后台', (await js('location.pathname')) === '/admin/dashboard', await js('location.pathname'))
  check('票据是服务端签发的 JWT（三段）', (await js(`(localStorage.getItem('sg_admin_token') || '').split('.').length`)) === 3, await js(`(localStorage.getItem('sg_admin_token') || '').slice(0, 24)`))

  /* ---------- 1. 账号管理页 ---------- */
  await js(helpers)
  await js('__t.clickText(".sb-nav a", "账号管理")')
  await sleep(1600)
  await waitFor('.data-table tbody tr')
  check('进入账号管理页', (await js('location.pathname')) === '/admin/accounts', await js('location.pathname'))
  const rows = await js('__t.all(".data-table tbody tr").length')
  check('账号列表至少有 2 行（种子账号）', rows >= 2, rows)
  check('当前登录账号有「本人」标记', (await js('__t.texts(".self-tag")')).length >= 1, JSON.stringify(await js('__t.texts(".self-tag")')))
  check('统计显示管理员数量', (await js('__t.text(".f-note")')).includes('管理员'), await js('__t.text(".f-note")').then((t) => t.replace(/\s+/g, ' ')))

  /* ---------- 2. 新建买家账号 ---------- */
  await js('__t.clickText("#tb-actions-extra button", "新建账号")')
  await sleep(400)
  check('新建账号弹窗打开', Boolean(await js('__t.q(".modal-card")')))

  await js(`__t.fillPh('staff@shiguang.com', '${newBuyer}')`)
  await js(`__t.fillPh('客服小王', 'UI 测试买家')`)
  await js(`__t.fillPh('至少 6 位', '${newBuyerPwd}')`)
  await js('__t.select(".modal-card select", "user")')
  await js('__t.clickText(".modal-card button", "创")')
  await sleep(1800)

  const createToast = await js('__t.toasts()')
  check('新建账号有成功提示', createToast.some((t) => t.includes('创建成功')), JSON.stringify(createToast))
  // 账号多了以后新号会排在后面的页，用搜索确认它已入库
  await js(`__t.fill('.search input', '${newBuyer}')`)
  await js('__t.enter(".search input")')
  await sleep(1400)
  check('新账号出现在列表', (await js('__t.texts(".data-table tbody .sub")')).includes(newBuyer), JSON.stringify(await js('__t.texts(".data-table tbody .sub")')))

  /* ---------- 3. 新账号能在商城登录 ---------- */
  await go('/', '.web-top')
  await js(helpers)
  await js('__t.click(".web-actions .login")')
  await sleep(500)
  check('商城登录弹窗打开', Boolean(await js('__t.q(".modal-card")')))
  await js(`__t.fillPh('手机号或邮箱', '${newBuyer}')`)
  await js(`__t.fillPh('至少 6 位', '${newBuyerPwd}')`)
  await js('__t.click(".modal-card button[type=submit]")')
  await sleep(1800)
  check('新建账号可在商城登录', (await js('__t.text(".web-actions .user-name")')).includes('UI 测试买家'), await js('__t.text(".web-actions .user-name")'))
  check('买家票据独立存放', Boolean(await js(`localStorage.getItem('sg_web_token')`)))

  /* ---------- 4. 管理员删除该账号 ---------- */
  await go('/admin/accounts', '.data-table tbody tr')
  await js(helpers)
  await js(`__t.fill('.search input', '${newBuyer}')`)
  await js('__t.enter(".search input")')
  await sleep(1400)
  check('搜索命中新账号', (await js('__t.all(".data-table tbody tr").length')) === 1, await js('__t.all(".data-table tbody tr").length'))

  await js('__t.clickText(".data-table tbody .ops i", "删除")')
  await sleep(1600)
  check('删除有成功提示', (await js('__t.toasts()')).some((t) => t.includes('已删除')), JSON.stringify(await js('__t.toasts()')))
  check('删除后列表为空', (await js('__t.all(".data-table tbody tr .sub").length')) === 0, await js('__t.all(".data-table tbody tr .sub").length'))

  /* ---------- 5. 被删除账号无法登录 ---------- */
  // 先退出买家登录态：/login 在已登录时会直接跳个人中心
  await go('/', '.web-top')
  await js(`localStorage.removeItem('sg_web_token'); localStorage.removeItem('sg_web_user'); true`)
  await go('/login', '.modal-card')
  await js(helpers)
  check('/login 弹出登录框', Boolean(await js('__t.q(".modal-card")')))
  await js(`__t.fillPh('手机号或邮箱', '${newBuyer}')`)
  await js(`__t.fillPh('至少 6 位', '${newBuyerPwd}')`)
  await js('__t.click(".modal-card button[type=submit]")')
  await sleep(1600)
  check('被删除账号登录失败并提示', (await js('__t.text(".modal-err")')).includes('不正确'), await js('__t.text(".modal-err")'))

  /* ---------- 6. 不能删除自己 ---------- */
  await go('/admin/accounts', '.data-table tbody tr')
  await js(helpers)
  await js('__t.clickText(".data-table tbody .ops i", "删除")')
  await sleep(900)
  check('删除自己被拦下', (await js('__t.toasts()')).some((t) => t.includes('不能删除当前登录')), JSON.stringify(await js('__t.toasts()')))
  check('自己的账号仍在列表里', (await js('__t.texts(".self-tag").length')) >= 1)

  const pass = checks.filter((c) => c.ok).length
  console.log(`\n===== 账号管理 UI 测试 ${pass}/${checks.length} 通过 =====`)
  for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.extra ? `   ← ${c.extra}` : ''}`)
  console.log(consoleErrors.length ? `\n控制台错误 ${consoleErrors.length} 条：\n` + consoleErrors.map((e) => '  ! ' + e).join('\n') : '\n控制台错误：无')

  ws.close()
  process.exit(pass === checks.length && consoleErrors.length === 0 ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})

