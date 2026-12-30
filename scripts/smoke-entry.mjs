// 两端登录入口 / 切换专项测试（纯 Node + CDP）
//
// 验证：
//   /login（买家）与 /admin/login（管理员）两个入口互相可跳
//   两端登录态互相独立（只登录其中一端，另一端仍是未登录）
//   /login 已登录会跳到个人中心，未登录会停在首页并弹登录框
//
// 用法：
//   1) npm run dev
//   2) chrome --headless=new --remote-debugging-port=9222 --user-data-dir=%TEMP%\sg-chrome about:blank
//   3) node scripts/smoke-entry.mjs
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
      hrefs: (s) => [...document.querySelectorAll(s)].map(e => e.getAttribute('href')),
      click: (s, i = 0) => { const el = document.querySelectorAll(s)[i]; if (!el) throw new Error('missing ' + s); el.click(); return true },
      clickText: (s, t) => { const el = [...document.querySelectorAll(s)].find(e => e.textContent.replace(/\\s+/g,'').includes(t)); if (!el) throw new Error('missing text ' + t + ' in ' + s); el.click(); return true },
      fill: (s, v) => { const el = document.querySelector(s); const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v); el.dispatchEvent(new Event('input', { bubbles: true })); return el.value },
      url: () => location.pathname + location.search
    };
    window.confirm = () => true;
  `

  await send('Runtime.enable')
  await send('Page.enable')

  /* ---------- 0. 干净起步 ---------- */
  await go('/admin/login', '.login-card', 600)
  await js('localStorage.clear(); sessionStorage.clear(); true')

  /* ---------- 1. 管理员入口：有卖家/买家两个切换链接 ---------- */
  await go('/admin/login', '.login-card')
  await js(helpers)
  const adminLinks = await js('__t.hrefs(".switch-end a")')
  check('后台登录页有两个切换链接', adminLinks.length === 2, JSON.stringify(adminLinks))
  check('含「前往商城首页」', (await js('__t.text(".switch-end a")')).includes('前往商城首页'), await js('__t.text(".switch-end a")'))
  check('链接指向 / 与 /login', adminLinks.includes('/') && adminLinks.includes('/login'), JSON.stringify(adminLinks))

  await js('__t.clickText(".switch-end a", "前往商城首页")')
  await sleep(1200)
  check('点「前往商城首页」进入商城', (await js('location.pathname')) === '/', await js('location.pathname'))
  await js(helpers)
  check('商城正常渲染（顶部导航）', Boolean(await js('__t.q(".web-top")')))

  /* ---------- 2. 商城页脚：商家登录入口 ---------- */
  const footerLinks = await js('__t.hrefs(".wf-admin a")')
  check('页脚有商家登录入口', footerLinks.includes('/admin/login'), JSON.stringify(footerLinks))
  check('未登录时页脚也有买家登录', footerLinks.includes('/login'), JSON.stringify(footerLinks))

  await js('__t.clickText(".wf-admin a", "商家登录")')
  await sleep(1300)
  check('点「商家登录」进入后台登录页', (await js('location.pathname')) === '/admin/login', await js('location.pathname'))
  await js(helpers)

  /* ---------- 3. 后台登录页 → 买家登录 → /login 落地并弹窗 ---------- */
  await js('__t.clickText(".switch-end a", "买家登录")')
  await sleep(1400)
  check('/login 落在商城首页', (await js('location.pathname')) === '/', await js('location.pathname'))
  await js(helpers)
  check('未登录时 /login 自动弹买家登录框', Boolean(await js('__t.q(".modal-card")')))
  check('弹窗标题是买家登录', (await js('__t.text(".modal-card h2")')).includes('登录拾光市集'), await js('__t.text(".modal-card h2")'))

  /* ---------- 4. 登录买家后：/login 跳到个人中心 ---------- */
  await js(`(() => {
    const set = (el, v) => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, v);
      el.dispatchEvent(new Event('input', { bubbles: true }));
    };
    const inputs = document.querySelectorAll('.modal-card .f-input input');
    set(inputs[0], '13800004210');
    set(inputs[1], '123456');
    return true;
  })()`)
  await js('__t.click(".modal-card button[type=submit]")')
  await sleep(1500)
  check('买家登录成功（顶栏显示昵称）', (await js('__t.text(".web-actions .user-name")')).includes('林小满'), await js('__t.text(".web-actions .user-name")'))
  const footerAfter = await js('__t.hrefs(".wf-admin a")')
  check('登录后页脚不再显示买家登录', !footerAfter.includes('/login'), JSON.stringify(footerAfter))

  await send('Page.navigate', { url: `${APP}/login` })
  await sleep(1400)
  check('已登录访问 /login 跳到个人中心', (await js('location.pathname')) === '/mine', await js('location.pathname'))

  /* ---------- 5. 两端登录态互相独立 ---------- */
  await js('localStorage.removeItem("sg_admin_token"); localStorage.removeItem("sg_admin_user"); true')
  await send('Page.navigate', { url: `${APP}/admin/login` })
  await sleep(1300)
  await js(helpers)
  check('买家已登录但后台仍是登录页', (await js('location.pathname')) === '/admin/login', await js('location.pathname'))
  check('后台登录页仍显示登录表单', Boolean(await js('__t.q(".login-card")')))

  await js('__t.clickText(".switch-end a", "前往商城首页")')
  await sleep(1300)
  await js(helpers)
  check('切回商城仍是买家登录态', (await js('__t.text(".web-actions .user-name")')).includes('林小满'), await js('__t.text(".web-actions .user-name")'))

  /* ---------- 6. 只登录后台时，商城依旧未登录 ---------- */
  await js(`
    localStorage.setItem('sg_admin_token', 'mock-token-test');
    localStorage.setItem('sg_admin_user', JSON.stringify({ name: '林掌柜', role: '超级管理员', avatar: '林' }));
    localStorage.removeItem('sg_web_token'); localStorage.removeItem('sg_web_user');
    true
  `)
  await go('/', '.web-top')
  await js(helpers)
  check('只登录后台时商城显示「登录」', (await js('__t.text(".web-actions .login")')) === '登录', await js('__t.text(".web-actions .login")'))
  await go('/admin/login', '.sidebar')
  check('后台已登录直接进仪表盘', (await js('location.pathname')) === '/admin/dashboard', await js('location.pathname'))

  const pass = checks.filter((c) => c.ok).length
  console.log(`\n===== 两端登录入口测试 ${pass}/${checks.length} 通过 =====`)
  for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.extra ? `   ← ${c.extra}` : ''}`)
  console.log(consoleErrors.length ? `\n控制台错误 ${consoleErrors.length} 条：\n` + consoleErrors.map((e) => '  ! ' + e).join('\n') : '\n控制台错误：无')

  ws.close()
  process.exit(pass === checks.length && consoleErrors.length === 0 ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
