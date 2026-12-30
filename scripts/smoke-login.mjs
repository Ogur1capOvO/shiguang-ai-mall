// 登录页端到端冒烟测试（纯 Node，自带 fetch / WebSocket，不依赖任何测试框架）
//
// 用法：
//   1) 先启动 dev server： npm run dev
//   2) 另开一个无头 Chrome 并打开调试端口：
//      chrome --headless=new --remote-debugging-port=9222 --user-data-dir=%TEMP%\sg-chrome about:blank
//   3) 运行： node scripts/smoke-login.mjs
//
// 覆盖：页面渲染、mock 数据、密码明文切换、错误密码提示、登录成功跳转、
//       token 持久化、路由守卫（含 redirect）、侧栏跳转、布局尺寸与设计稿一致性
const CDP = 'http://127.0.0.1:9222'
const APP = 'http://localhost:5273'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function main() {
  const targets = await (await fetch(`${CDP}/json/list`)).json()
  const page = targets.find((t) => t.type === 'page')
  if (!page) throw new Error('no page target')

  const ws = new WebSocket(page.webSocketDebuggerUrl)
  const pending = new Map()
  let id = 0
  const consoleErrors = []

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
      consoleErrors.push(msg.params.exceptionDetails.text + ' ' + (msg.params.exceptionDetails.exception?.description || ''))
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

  const evaluate = async (expression) => {
    const res = await send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true
    })
    if (res.exceptionDetails) {
      const d = res.exceptionDetails
      throw new Error(`evaluate failed: ${d.text} ${d.exception?.description || ''}\n--- expr ---\n${String(expression).slice(0, 400)}`)
    }
    return res.result.value
  }

  await send('Runtime.enable')
  await send('Page.enable')
  // 先落到站点清一次存储，保证从"未登录"开始
  await send('Page.navigate', { url: `${APP}/admin/login` })
  await sleep(1500)
  await evaluate('localStorage.clear(); sessionStorage.clear()')
  await send('Page.navigate', { url: `${APP}/admin/login` })
  await sleep(2500)

  const checks = []
  const check = (name, ok, extra = '') => checks.push({ name, ok, extra })

  check('页面标题', (await evaluate('document.title')) === '管理员登录 · 拾光市集', await evaluate('document.title'))
  check('登录卡渲染', (await evaluate('!!document.querySelector(".login-card")')))
  check('左侧品牌名', (await evaluate('document.querySelector(".brand-name")?.textContent')) === '拾光市集')
  check('经营数据卡来自后端', /¥[\d,]+/.test(await evaluate('document.querySelector(".chip-1")?.textContent || ""')), await evaluate('document.querySelector(".chip-1")?.textContent'))
  check('订单处理卡来自后端', /\d+%/.test(await evaluate('document.querySelector(".chip-2")?.textContent || ""')))
  check('账号输入框可编辑', (await evaluate('!document.querySelectorAll(".f-input input")[0].readOnly')))
  check('密码默认掩码', (await evaluate('document.querySelectorAll(".f-input input")[1].type')) === 'password')

  // 1) 密码可见切换
  await evaluate('document.querySelector(".eye").click()')
  await sleep(120)
  check('密码可切换明文', (await evaluate('document.querySelectorAll(".f-input input")[1].type')) === 'text')
  await evaluate('document.querySelector(".eye").click()')

  // 2) 错误密码
  await evaluate(`(() => {
    const inputs = document.querySelectorAll('.f-input input');
    const set = (el, v) => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
      setter.call(el, v);
      el.dispatchEvent(new Event('input', { bubbles: true }));
    };
    set(inputs[0], 'admin@shiguang.com');
    set(inputs[1], 'wrong-pass');
    document.querySelector('form.login-card').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  })()`)
  await sleep(1200)
  const errText = await evaluate('document.querySelector(".login-err")?.textContent?.trim() || ""')
  check('错误密码提示', errText.includes('账号或密码不正确'), errText)

  // 3) 正确账号登录
  await evaluate(`(() => {
    const inputs = document.querySelectorAll('.f-input input');
    const set = (el, v) => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
      setter.call(el, v);
      el.dispatchEvent(new Event('input', { bubbles: true }));
    };
    set(inputs[1], 'admin123');
    document.querySelector('form.login-card').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  })()`)
  await sleep(1600)

  const path = await evaluate('location.pathname')
  check('登录后跳转仪表盘', path === '/admin/dashboard', path)
  check('token 已写入 localStorage', Boolean(await evaluate('localStorage.getItem("sg_admin_token")')))
  check('后台侧栏渲染', (await evaluate('document.querySelectorAll(".sb-nav a").length')) === 8, String(await evaluate('document.querySelectorAll(".sb-nav a").length')))
  check('当前导航高亮', (await evaluate('document.querySelector(".sb-nav a.active")?.textContent?.trim()')) === '数据概览', await evaluate('document.querySelector(".sb-nav a.active")?.textContent?.trim()'))
  check('KPI 卡接入数据', /¥[\d,]+/.test(await evaluate('document.querySelectorAll(".kpi b")[0]?.textContent || ""')), await evaluate('document.querySelectorAll(".kpi b")[0]?.textContent'))
  check('topbar 取自路由 meta', (await evaluate('document.querySelector(".tb-title h1")?.textContent')) === '数据概览')

  // 4) 已登录访问登录页 → 自动跳回后台
  await evaluate(`window.__routerTestDone = false`)
  await send('Page.navigate', { url: `${APP}/admin/login` })
  await sleep(2000)
  check('已登录再访问登录页自动进后台', (await evaluate('location.pathname')) === '/admin/dashboard', await evaluate('location.pathname'))

  // 5) 未登录访问受保护页 → 跳登录并带 redirect
  await evaluate('localStorage.clear(); sessionStorage.clear()')
  await send('Page.navigate', { url: `${APP}/admin/dashboard` })
  await sleep(2000)
  check('未登录被守卫拦到登录页', (await evaluate('location.pathname')) === '/admin/login', await evaluate('location.pathname'))
  check('redirect 参数保留', /redirect=%2Fadmin%2Fdashboard|redirect=\/admin\/dashboard/.test(await evaluate('location.search')), await evaluate('location.search'))

  // 6) 侧栏可跳到占位页
  await evaluate(`(() => {
    const inputs = document.querySelectorAll('.f-input input');
    const set = (el, v) => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
      setter.call(el, v);
      el.dispatchEvent(new Event('input', { bubbles: true }));
    };
    set(inputs[0], 'admin@shiguang.com');
    set(inputs[1], 'admin123');
    document.querySelector('form.login-card').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  })()`)
  await sleep(1600)
  check('登录后回到 redirect 目标', (await evaluate('location.pathname')) === '/admin/dashboard', await evaluate('location.pathname'))

  await evaluate(`document.querySelectorAll('.sb-nav a')[1].click()`)
  await sleep(700)
  check('侧栏可切到商品管理', (await evaluate('location.pathname')) === '/admin/products', await evaluate('location.pathname'))
  check('商品管理页已渲染表格', (await evaluate('document.querySelectorAll(".data-table tbody tr").length')) > 0, await evaluate('document.querySelectorAll(".data-table tbody tr").length'))

  // ---- 布局与设计稿一致性（拿计算样式核对，代替肉眼看图） ----
  await evaluate('localStorage.clear(); sessionStorage.clear()')
  await send('Page.navigate', { url: `${APP}/admin/login` })
  await sleep(1800)
  const layout = await evaluate(`(() => {
    const rect = (sel) => {
      const el = document.querySelector(sel);
      if (!el) return null;
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      return { w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.x),
               bg: cs.backgroundColor, bgImg: cs.backgroundImage, radius: cs.borderRadius, font: cs.fontFamily };
    };
    return {
      vw: innerWidth, vh: innerHeight,
      left: rect('.login-left'), right: rect('.login-right'), card: rect('.login-card'),
      mark: rect('.brand-mark'), login: rect('.scr-admin.login'),
      name: getComputedStyle(document.querySelector('.brand-name')).fontSize,
      nameFont: getComputedStyle(document.querySelector('.brand-name')).fontFamily,
      chips: document.querySelectorAll('.hero-chip').length,
      btn: rect('.btn-primary.btn-lg')
    };
  })()`)

  const ratio = layout.left.w / (layout.left.w + layout.right.w)
  check('左右分栏比例 1.15:1', Math.abs(ratio - 1.15 / 2.15) < 0.01, ratio.toFixed(3))
  check('登录卡宽度 380', layout.card.w === 380, String(layout.card.w))
  check('登录卡圆角 18', layout.card.radius === '18px', layout.card.radius)
  check('品牌标记 44×44', layout.mark.w === 44 && layout.mark.h === 44, `${layout.mark.w}×${layout.mark.h}`)
  check('左侧深色渐变背景', layout.left.bgImg.includes('linear-gradient'), layout.left.bgImg.slice(0, 40))
  check('两张经营数据卡', layout.chips === 2, String(layout.chips))
  check('品牌名 30px 衬线', layout.name === '30px' && /Noto Serif SC/.test(layout.nameFont), `${layout.name} / ${layout.nameFont}`)
  check('主按钮撑满且高 ≥44', layout.btn.w >= layout.card.w - 72 && layout.btn.h >= 44, `${layout.btn.w}×${layout.btn.h}`)
  check('页面铺满视口高度', Math.abs(layout.login.h - layout.vh) <= 1, `${layout.login.h} vs ${layout.vh}`)

  const shot = await send('Page.captureScreenshot', { format: 'png' })
  const { writeFileSync, mkdirSync } = await import('node:fs')
  mkdirSync('.shots', { recursive: true })
  writeFileSync('.shots/products.png', Buffer.from(shot.data, 'base64'))

  await send('Page.navigate', { url: `${APP}/admin/login` })
  await sleep(1500)
  const shot2 = await send('Page.captureScreenshot', { format: 'png' })
  writeFileSync('.shots/login.png', Buffer.from(shot2.data, 'base64'))

  const pass = checks.filter((c) => c.ok).length
  console.log(`\n===== 冒烟测试 ${pass}/${checks.length} 通过 =====`)
  for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.extra ? `   ← ${c.extra}` : ''}`)
  if (consoleErrors.length) {
    console.log('\n控制台错误：')
    consoleErrors.forEach((e) => console.log('  ! ' + e))
  } else {
    console.log('\n控制台错误：无')
  }
  ws.close()
  process.exit(pass === checks.length && consoleErrors.length === 0 ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
