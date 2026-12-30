// 买家端「我的订单」全链路 UI 测试（纯 Node + CDP）
//
// 用法：
//   1) npm run dev（默认 http://localhost:5273）
//   2) chrome --headless=new --remote-debugging-port=9222 --user-data-dir=%TEMP%\sg-chrome about:blank
//   3) node scripts/smoke-buyer-orders.mjs
//
// 覆盖：状态页签与计数 → 待付款支付弹窗 → 取消订单 → 待收货确认收货
//       → 已完成再来一单入口 → 订单详情（状态条/时间线/金额）→ 控制台零报错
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
    if (msg.method === 'Page.javascriptDialogOpening') {
      // confirm / alert 一律同意，避免阻塞
      send('Page.handleJavaScriptDialog', { accept: true }).catch(() => {})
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
  const go = async (path, wait = 1100) => {
    await send('Page.navigate', { url: APP + path })
    await sleep(wait)
  }

  const helpers = `
    window.__t = {
      q: (s) => document.querySelector(s),
      all: (s) => [...document.querySelectorAll(s)],
      text: (s) => (document.querySelector(s)?.textContent || '').trim(),
      texts: (s) => [...document.querySelectorAll(s)].map(e => e.textContent.trim()),
      click: (s, i = 0) => { const el = document.querySelectorAll(s)[i]; if (!el) throw new Error('missing ' + s); el.click(); return true },
      clickText: (s, t) => { const el = [...document.querySelectorAll(s)].find(e => e.textContent.trim().replace(/\\s+/g,'').includes(t)); if (!el) throw new Error('missing text ' + t + ' in ' + s); el.click(); return true },
      hasText: (s, t) => [...document.querySelectorAll(s)].some(e => e.textContent.trim().replace(/\\s+/g,'').includes(t)),
      toasts: () => [...document.querySelectorAll('.toast, .ui-toast')].map(e => e.textContent.trim()),
      url: () => location.pathname + location.search
    };
  `

  await send('Runtime.enable')
  await send('Page.enable')

  /* ---------- 0. 重置演示数据 + 以买家身份登录 ---------- */
  await go('/')
  const seeded = await js(`(async () => {
    localStorage.clear();
    sessionStorage.clear();
    const admin = await (await fetch('/api/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' })
    })).json();
    await fetch('/api/admin/demo/reset', {
      method: 'POST', headers: { Authorization: 'Bearer ' + admin.data.token }
    });
    const buyer = await (await fetch('/api/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account: '13800004210', password: '123456', loginAs: 'user' })
    })).json();
    localStorage.setItem('sg_web_token', buyer.data.token);
    localStorage.setItem('sg_web_user', JSON.stringify(buyer.data.user));
    return { token: buyer.data.token, admin: admin.data.token };
  })()`)
  const buyerToken = seeded.token
  const adminToken = seeded.admin
  check('买家登录态注入成功', Boolean(buyerToken))

  /* 造单：两笔待付款（A / B），B 付款后由商家发货成「待收货」 */
  const made = await js(`(async () => {
    const token = ${JSON.stringify(buyerToken)};
    const adminToken = ${JSON.stringify(adminToken)};
    const api = async (path, opts = {}) => {
      const res = await fetch('/api' + path, {
        method: opts.method || 'GET',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + (opts.admin ? adminToken : token) },
        body: opts.body === undefined ? undefined : JSON.stringify(opts.body)
      });
      return res.json();
    };
    const cart = await api('/app/cart');
    for (const row of cart.data || []) await api('/app/cart/' + row.id, { method: 'DELETE' });
    const addr = { receiverName: '林小满', receiverPhone: '13800004210', address: '陕西省西安市 雁塔区' };
    await api('/app/cart', { method: 'POST', body: { productId: 1, spec: { 颜色: '雾黑', 版本: '标准版' }, qty: 1 } });
    const a = await api('/app/orders', { method: 'POST', body: addr });
    await api('/app/cart', { method: 'POST', body: { productId: 2, qty: 1 } });
    const b = await api('/app/orders', { method: 'POST', body: addr });
    await api('/app/orders/' + encodeURIComponent(b.data.orderNo) + '/pay', { method: 'POST' });
    await api('/admin/orders/' + encodeURIComponent(b.data.orderNo) + '/ship', { method: 'PATCH', admin: true });
    return { noA: a.data.orderNo, noB: b.data.orderNo };
  })()`)
  const { noA, noB } = made
  check('构造两笔订单成功', Boolean(noA) && Boolean(noB), `${noA} / ${noB}`)

  /* ==================== 1. 订单列表 ==================== */
  await go('/orders')
  await js(helpers)

  check('页面标题', (await js('document.title')).includes('我的订单'), await js('document.title'))
  check('状态页签 6 个', (await js('__t.all(".order-tabs a").length')) === 6, await js('__t.all(".order-tabs a").length'))
  check('默认「全部」高亮', (await js('__t.q(".order-tabs a").classList.contains("active")')))
  const allCards = await js('__t.all(".order-card").length')
  check('全部订单卡片渲染', allCards >= 2, allCards)
  check('卡片含订单号/状态/金额', (await js('__t.hasText(".oc-no", "#SG")')) &&
    (await js('__t.all(".oc-head .tag").length')) > 0 &&
    (await js('__t.all(".oc-amount").length')) > 0)
  check('待付款页签显示计数', /\d/.test(await js('__t.q(".order-tabs a:nth-child(2)").textContent')), await js('__t.text(".order-tabs a:nth-child(2)")'))

  /* 切到「待付款」 */
  await js('__t.clickText(".order-tabs a", "待付款")')
  await sleep(1000)
  check('待付款页签点击后 URL 带 status', (await js('__t.url()')).includes('status='), await js('__t.url()'))
  check('待付款订单卡片只剩待付款', (await js('__t.all(".order-card").length')) === 2, await js('__t.all(".order-card").length'))
  check('订单 A 在待付款列表中', (await js(`__t.hasText(".oc-no", ${JSON.stringify(noA)})`)))
  check('待付款卡片有「去支付」「取消订单」', (await js('__t.hasText(".oc-actions button", "去支付")')) &&
    (await js('__t.hasText(".oc-actions button", "取消订单")')))

  /* ==================== 2. 支付弹窗 ==================== */
  await js('__t.clickText(".order-card", ' + JSON.stringify(noA) + ')')
  await sleep(300)
  await js('__t.clickText(".order-card .oc-actions button", "去支付")')
  await sleep(500)
  check('支付弹窗打开', (await js('!!__t.q(".pay-card")')))
  check('弹窗标题为订单支付', (await js('__t.text(".pay-card h2")')) === '订单支付', await js('__t.text(".pay-card h2")'))
  check('弹窗显示订单号', (await js('__t.text(".pay-card .modal-sub")')).includes(noA), await js('__t.text(".pay-card .modal-sub")'))
  check('弹窗显示金额', /¥\s*\d/.test(await js('__t.text(".pay-amount")')), await js('__t.text(".pay-amount")'))
  check('弹窗有模拟支付说明', (await js('__t.text(".pay-method")')).includes('模拟支付'), await js('__t.text(".pay-method")'))

  await js('__t.click(".pay-card .btn-primary")')
  await sleep(1600)
  check('支付后弹窗关闭', !(await js('!!__t.q(".pay-card")')))
  check('支付后提示成功', (await js('__t.toasts().join(" ")')).includes('支付成功'), await js('__t.toasts().join(" | ")'))
  check('支付后 A 离开待付款列表', !(await js(`__t.hasText(".oc-no", ${JSON.stringify(noA)})`)),
    await js('__t.all(".oc-no").map(e=>e.textContent).join(",")'))

  /* ==================== 3. 待发货 → 取消订单 ==================== */
  await js('__t.clickText(".order-tabs a", "待发货")')
  await sleep(1100)
  check('待发货列表包含 A', (await js(`__t.hasText(".oc-no", ${JSON.stringify(noA)})`)))
  check('待发货卡片有「提醒发货」', (await js('__t.hasText(".oc-actions button", "提醒发货")')))

  await js('__t.clickText(".order-card", ' + JSON.stringify(noA) + ')')
  await sleep(300)
  await js('__t.clickText(".order-card .oc-actions button", "取消订单")')
  await sleep(1600)
  check('取消后提示', (await js('__t.toasts().join(" ")')).includes('已取消'), await js('__t.toasts().join(" | ")'))
  check('取消后 A 离开待发货列表', !(await js(`__t.hasText(".oc-no", ${JSON.stringify(noA)})`)))

  await js('__t.clickText(".order-tabs a", "已取消")')
  await sleep(1100)
  check('已取消列表包含 A', (await js(`__t.hasText(".oc-no", ${JSON.stringify(noA)})`)))
  check('已取消卡片显示「订单已取消」', (await js('__t.text(".oc-canceled")')) === '订单已取消', await js('__t.text(".oc-canceled")'))
  check('已取消卡片无操作按钮', (await js('__t.all(".oc-canceled ~ *").length')) === 0, await js('__t.all(".oc-actions button").length'))

  /* ==================== 4. 待收货 → 确认收货 ==================== */
  await js('__t.clickText(".order-tabs a", "待收货")')
  await sleep(1100)
  check('待收货列表包含 B', (await js(`__t.hasText(".oc-no", ${JSON.stringify(noB)})`)))
  check('待收货卡片状态标签显示「待收货」', (await js('__t.hasText(".oc-head .tag", "待收货")')))
  check('待收货卡片有「确认收货」「查看物流」', (await js('__t.hasText(".oc-actions button", "确认收货")')) &&
    (await js('__t.hasText(".oc-actions button", "查看物流")')))

  await js('__t.clickText(".order-card", ' + JSON.stringify(noB) + ')')
  await sleep(300)
  await js('__t.clickText(".order-card .oc-actions button", "确认收货")')
  await sleep(1600)
  check('确认收货提示', (await js('__t.toasts().join(" ")')).includes('交易完成'), await js('__t.toasts().join(" | ")'))
  check('确认收货后 B 离开待收货列表', !(await js(`__t.hasText(".oc-no", ${JSON.stringify(noB)})`)))

  /* ==================== 5. 已完成 → 再来一单 ==================== */
  await js('__t.clickText(".order-tabs a", "已完成")')
  await sleep(1100)
  check('已完成列表包含 B', (await js(`__t.hasText(".oc-no", ${JSON.stringify(noB)})`)))
  check('已完成卡片有「再来一单」', (await js('__t.hasText(".oc-actions button", "再来一单")')))

  await js('__t.clickText(".order-card", ' + JSON.stringify(noB) + ')')
  await sleep(300)
  await js('__t.clickText(".order-card .oc-actions button", "再来一单")')
  await sleep(1500)
  check('再来一单后跳到购物车', (await js('__t.url()')).startsWith('/cart'), await js('__t.url()'))
  const cartRows = await js('__t.all(".cart-sheet .cs-prod").length')
  check('购物车有商品', cartRows > 0, cartRows)

  /* ==================== 6. 订单详情 ==================== */
  await go(`/orders/${encodeURIComponent(noB)}`, 1300)
  await js(helpers)
  check('详情页状态条存在', (await js('!!__t.q(".od-status")')))
  check('详情状态为已完成', (await js('__t.text(".od-status b")')) === '已完成', await js('__t.text(".od-status b")'))
  check('详情面包屑显示订单号', (await js('__t.text(".crumb")')).includes(noB), await js('__t.text(".crumb")'))
  check('时间线 4 步', (await js('__t.all(".od-step").length')) === 4, await js('__t.all(".od-step").length'))
  check('时间线 4 步全部完成', (await js('__t.all(".od-step.done").length')) === 4, await js('__t.all(".od-step.done").length'))
  check('时间线含提交/支付/发货/收货', (await js('__t.texts(".od-step b").join("/")')) === '提交订单/完成支付/商家发货/确认收货', await js('__t.texts(".od-step b").join("/")'))
  check('详情有商品明细', (await js('__t.all(".od-item").length')) >= 1, await js('__t.all(".od-item").length'))
  check('详情有金额明细', (await js('__t.hasText(".od-line", "实付")')) || (await js('__t.hasText(".od-block", "实付")')),
    await js('__t.texts(".od-line").join(" | ")'))
  check('详情有收货信息', (await js('__t.hasText(".od-block", "收货")')))

  // 已取消订单详情：状态条灰色、时间线含取消
  await go(`/orders/${encodeURIComponent(noA)}`, 1300)
  await js(helpers)
  check('已取消详情状态条加 canceled 类', (await js('__t.q(".od-status").classList.contains("canceled")')))
  check('已取消详情状态为已取消', (await js('__t.text(".od-status b")')) === '已取消', await js('__t.text(".od-status b")'))
  check('已取消详情时间线含取消', (await js('__t.texts(".od-step b").join("/")')).includes('取消'), await js('__t.texts(".od-step b").join("/")'))
  check('已取消详情无「去支付」', !(await js('__t.hasText(".od-status-actions button", "去支付")')))

  // 从详情返回列表
  await js('__t.clickText(".od-back, .crumb span, a, button", "我的订单")')
  await sleep(1200)
  check('详情可返回订单列表', (await js('__t.url()')).startsWith('/orders'), await js('__t.url()'))

  /* ==================== 7. 登录守卫：登录后回到原页面 ==================== */
  await js(`localStorage.clear(); sessionStorage.clear();`)
  await go('/orders', 1200)
  await js(helpers)
  check('未登录访问订单页被拦截', !(await js('__t.url()')).startsWith('/orders'), await js('__t.url()'))
  check('被拦截时弹出登录框', (await js('!!__t.q(".modal-card .mode-tabs")')))
  await js(`(() => {
    const inputs = document.querySelectorAll('.modal-card input');
    const set = (el, v) => { const d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; d.call(el, v); el.dispatchEvent(new Event('input', { bubbles: true })) };
    set(inputs[0], '13800004210');
    set(inputs[1], '123456');
    document.querySelector('.modal-card .btn-primary').click();
    return true;
  })()`)
  await sleep(2200)
  check('登录后回到订单页', (await js('__t.url()')).startsWith('/orders'), await js('__t.url()'))
  check('回到订单页后渲染订单卡片', (await js('__t.all(".order-card").length')) > 0, await js('__t.all(".order-card").length'))

  /* ==================== 8. 控制台 ==================== */
  const realErrors = consoleErrors.filter(
    (e) => !/favicon|Failed to load resource.*404|ResizeObserver/.test(e)
  )
  check('控制台无报错', realErrors.length === 0, realErrors.slice(0, 3).join(' || '))

  // 收尾：把演示数据恢复成基线
  await go('/', 800)
  await js(`(async () => {
    const admin = await (await fetch('/api/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' })
    })).json();
    await fetch('/api/admin/demo/reset', { method: 'POST', headers: { Authorization: 'Bearer ' + admin.data.token } });
    return true;
  })()`)

  const pass = checks.filter((c) => c.ok).length
  console.log(`\n===== 买家订单页 UI 测试 ${pass}/${checks.length} 通过 =====`)
  for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.extra ? `   ← ${c.extra}` : ''}`)
  process.exit(pass === checks.length ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
