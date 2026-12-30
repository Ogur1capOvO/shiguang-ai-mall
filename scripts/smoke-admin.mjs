// 后台全链路冒烟测试（纯 Node + CDP）
//
// 用法：
//   1) npm run dev
//   2) chrome --headless=new --remote-debugging-port=9222 --user-data-dir=%TEMP%\sg-chrome about:blank
//   3) node scripts/smoke-admin.mjs
//
// 覆盖：仪表盘（KPI/折线/环形/待处理/TOP5）→ 商品管理（筛选/搜索/排序/分页/上下架/批量）
//       → 新增商品（校验 → 保存）→ 编辑商品 → 订单管理（tabs/发货/详情抽屉/导出）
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
  const go = async (path, wait = 900) => {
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
      clickText: (s, t) => { const el = [...document.querySelectorAll(s)].find(e => e.textContent.replace(/\\s+/g,'').includes(t)); if (!el) throw new Error('missing text ' + t + ' in ' + s); el.click(); return true },
      fill: (s, v) => { const el = document.querySelector(s); const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v); el.dispatchEvent(new Event('input', { bubbles: true })); return el.value },
      select: (s, v) => { const el = document.querySelector(s); el.value = v; el.dispatchEvent(new Event('change', { bubbles: true })); return el.value },
      selectByText: (s, t) => { const el = document.querySelector(s); const opt = [...el.options].find(o => o.textContent.trim().includes(t)); if (!opt) throw new Error('missing option ' + t); el.value = opt.value; el.dispatchEvent(new Event('change', { bubbles: true })); return opt.value },
      enter: (s) => { const el = document.querySelector(s); el.dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter', keyCode: 13, bubbles: true })); return true },
      url: () => location.pathname + location.search,
      api: (path, options) => fetch('/api' + path, options).then(r => r.json()),
      token: () => localStorage.getItem('sg_admin_token')
    };
    window.confirm = () => true;
  `

  await send('Runtime.enable')
  await send('Page.enable')

  // 直接注入后台登录态，跳过登录流程（登录已由 smoke-login.mjs 覆盖）
  await go('/admin/login', 800)
  await js(`(async () => {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' })
    });
    const payload = await res.json();
    localStorage.setItem('sg_admin_token', payload.data.token);
    localStorage.setItem('sg_admin_user', JSON.stringify(payload.data.user));
    await fetch('/api/admin/demo/reset', { method: 'POST', headers: { Authorization: 'Bearer ' + payload.data.token } });
    return payload.data.user.role;
  })()`)

  /* 0.1 清理历史测试残留（数据库会持久化，重复跑要自清洁） */
  await js(`(async () => {
    const token = localStorage.getItem('sg_admin_token');
    const list = await fetch('/api/admin/products?keyword=' + encodeURIComponent('测试商品') + '&size=50', {
      headers: { Authorization: 'Bearer ' + token }
    }).then(r => r.json());
    for (const p of (list.data?.list || [])) {
      await fetch('/api/admin/products/' + p.id, { method: 'DELETE', headers: { Authorization: 'Bearer ' + token } });
    }
    return (list.data?.list || []).length;
  })()`)

  /* ==================== 1. 仪表盘 ==================== */
  await go('/admin/dashboard', 1400)
  await js(helpers)
  check('KPI 卡 4 张', (await js('__t.all(".kpis .kpi").length')) === 4, await js('__t.all(".kpis .kpi").length'))
  check('KPI 首卡金额来自数据库', /^¥[\d,]+$/.test(await js('__t.text(".kpis .kpi b")')), await js('__t.text(".kpis .kpi b")'))
  check('侧栏 8 项导航', (await js('__t.all(".sb-nav a").length')) === 8, await js('__t.all(".sb-nav a").length'))
  check('当前导航=数据概览', (await js('__t.text(".sb-nav a.active")')) === '数据概览', await js('__t.text(".sb-nav a.active")'))

  const linePath = await js('__t.q(".line-chart .line")?.getAttribute("d") || ""')
  check('折线 path 由数据生成（含 14 段曲线）', (linePath.match(/C/g) || []).length === 13, `C 段数 = ${(linePath.match(/C/g) || []).length}`)
  check('面积填充存在', Boolean(await js('__t.q(".line-chart .area")?.getAttribute("d")')))
  check('Y 轴刻度 4 个且为金额', (await js('__t.all(".y-labels i").length')) === 4 && (await js('__t.texts(".y-labels i")')).every((t) => t.includes('¥')), JSON.stringify(await js('__t.texts(".y-labels i")')))
  check('X 轴 5 个日期', (await js('__t.all(".x-labels i").length')) === 5, JSON.stringify(await js('__t.texts(".x-labels i")')))

  // 悬停提示（在 svg 上模拟 mousemove，取不到真实坐标时用 boundingRect 中点）
  await js(`(() => {
    const svg = document.querySelector('.line-chart');
    const r = svg.getBoundingClientRect();
    svg.dispatchEvent(new MouseEvent('mousemove', { clientX: r.left + r.width * 0.8, clientY: r.top + r.height / 2, bubbles: true }));
    return true;
  })()`)
  await sleep(300)
  check('悬停显示提示气泡', Boolean(await js('__t.q(".chart-tip")')), await js('__t.text(".chart-tip")'))
  check('悬停提示内容含金额', /¥/.test(await js('__t.text(".chart-tip")')), await js('__t.text(".chart-tip")'))

  // 切到订单量口径
  await js('__t.clickText(".seg span", "订单量")')
  await sleep(400)
  check('切订单量后 Y 轴变纯数字', (await js('__t.texts(".y-labels i")')).every((t) => !t.includes('¥')), JSON.stringify(await js('__t.texts(".y-labels i")')))

  const donutBg = await js('getComputedStyle(__t.q(".donut")).backgroundImage')
  check('环形图按占比生成渐变', donutBg.includes('conic-gradient'), donutBg.slice(0, 40))
  check('环形图图例 4 项', (await js('__t.all(".legend li").length')) === 4, await js('__t.all(".legend li").length'))
  check('环形中心本周销售来自数据库', /^¥[\d,]+$/.test(await js('__t.text(".donut-center b")')), await js('__t.text(".donut-center b")'))
  check('待处理订单 3 条', (await js('__t.all(".mini-orders li").length')) === 3, await js('__t.all(".mini-orders li").length'))
  check('热销 Top5 五行', (await js('__t.all(".mini-table tbody tr").length')) === 5, await js('__t.all(".mini-table tbody tr").length'))
  check('Top5 第一名是销量王', (await js('__t.text(".mini-table tbody tr td:first-child")')).includes('无线蓝牙耳机'), await js('__t.text(".mini-table tbody tr td:first-child")'))

  /* ==================== 2. 商品管理 ==================== */
  await go('/admin/products', 1200)
  await js(helpers)
  const baseTotal = Number(await js(`(async () => {
    const res = await __t.api('/admin/products?size=1', { headers: { Authorization: 'Bearer ' + __t.token() } });
    return res.data.total;
  })()`))
  check('商品总数与数据库一致', Number(await js('__t.text(".f-note b")')) === baseTotal, `${await js('__t.text(".f-note b")')} vs ${baseTotal}`)
  check('首屏 8 行', (await js('__t.all(".data-table tbody tr").length')) === Math.min(8, baseTotal), await js('__t.all(".data-table tbody tr").length'))
  check('分页数正确', (await js('__t.text(".pagination span")')).includes(`/${Math.max(1, Math.ceil(baseTotal / 8))} 页`), await js('__t.text(".pagination span")'))

  // 状态筛选：缺货
  await js('__t.select(".filter-bar select:nth-of-type(1)", "")')
  await js('__t.select(".filter-bar .f-group:nth-child(2) select", "缺货")')
  await sleep(900)
  const baseOutOfStock = Number(await js(`(async () => {
    const res = await __t.api('/admin/products?status=' + encodeURIComponent('缺货') + '&size=1', { headers: { Authorization: 'Bearer ' + __t.token() } });
    return res.data.total;
  })()`))
  check('缺货筛选数量与数据库一致', Number(await js('__t.text(".f-note b")')) === baseOutOfStock, `${await js('__t.text(".f-note b")')} vs ${baseOutOfStock}`)
  check('缺货商品里包含保温杯', (await js('__t.texts(".data-table tbody tr .cell-prod b")')).includes('莫兰迪保温杯'), JSON.stringify(await js('__t.texts(".data-table tbody tr .cell-prod b")')))

  // 顶栏搜索（先把状态筛选清掉，否则两个条件是"与"的关系）
  await js('__t.select(".filter-bar .f-group:nth-child(2) select", "")')
  await sleep(700)
  await js('__t.fill(".search input", "耳机")')
  await js('__t.enter(".search input")')
  await sleep(900)
  check('搜索「耳机」命中 3 件', (await js('__t.text(".f-note b")')) === '3', await js('__t.text(".f-note b")'))
  check('搜索词写进 URL', (await js('__t.url()')).includes('keyword='), await js('__t.url()'))

  // 排序：销量
  await go('/admin/products', 1200)
  await js(helpers)
  await js('__t.select(".filter-bar .f-group:nth-child(3) select", "sales")')
  await sleep(900)
  check('销量排序后首行是销量王', (await js('__t.text(".data-table tbody tr .cell-prod b")')) === '无线蓝牙耳机 · 雾黑', await js('__t.text(".data-table tbody tr .cell-prod b")'))

  // 分页
  await js('__t.clickText(".pg-btns button", "2")')
  await sleep(900)
  check('翻到第 2 页', (await js('__t.text(".pg-btns button.on")')) === '2', await js('__t.text(".pg-btns button.on")'))

  // 上下架
  await go('/admin/products', 1200)
  await js(helpers)
  const beforeStatus = await js('__t.text(".data-table tbody tr .tag")')
  await js('__t.clickText(".data-table tbody tr .ops i", "下架")')
  await sleep(900)
  const afterStatus = await js('__t.text(".data-table tbody tr .tag")')
  check('下架后状态变灰', beforeStatus === '在售' && afterStatus === '已下架', `${beforeStatus} → ${afterStatus}`)
  check('下架有 toast 提示', (await js('__t.all(".toast").length')) >= 1)

  // 批量条
  await js('__t.click(".data-table tbody tr .dcheck")')
  await sleep(300)
  check('勾选后出现批量操作条', Boolean(await js('__t.q(".bulk-bar")')), await js('__t.text(".bulk-bar")'))
  await js('__t.click(".bulk-bar .bulk-actions button")')
  await sleep(900)

  /* ==================== 3. 新增商品 ==================== */
  await go('/admin/products/new', 1000)
  await js(helpers)
  check('新增页顶栏有取消/保存', (await js('__t.all("#tb-actions-extra button").length')) === 2, await js('__t.all("#tb-actions-extra button").length'))

  // 空表单直接保存 → 校验
  await js('__t.clickText("#tb-actions-extra button", "保存并上架")')
  await sleep(500)
  check('空表单被拦下（4 条错误）', (await js('__t.all(".f-err").length')) === 4, await js('__t.all(".f-err").length'))
  check('名称错误提示', (await js('__t.text(".f-err")')) === '请填写商品名称', await js('__t.text(".f-err")'))

  // 填写并保存
  await js('__t.fill(".form-main .inp", "测试商品 · 自动化")')
  await js('__t.selectByText(".form-row.two select", "数码电子")')
  await js('__t.fill(".form-row.three .f-cell:nth-child(1) .inp", "188")')
  await js('__t.fill(".form-row.three .f-cell:nth-child(3) .inp", "66")')
  await js('__t.clickText(".attr-add", "添加规格")')
  await sleep(200)
  check('规格可动态增加（3 行）', (await js('__t.all(".attr-row").length')) === 3, await js('__t.all(".attr-row").length'))

  await js('__t.clickText("#tb-actions-extra button", "保存并上架")')
  await sleep(1400)
  check('保存后回到列表', (await js('location.pathname')) === '/admin/products', await js('location.pathname'))
  check('商品总数 +1', Number(await js('__t.text(".f-note b")')) === baseTotal + 1, await js('__t.text(".f-note b")'))

  // 新商品出现在列表（默认按 id 正序在末尾，翻到第 3 页）
  await js('__t.clickText(".pg-btns button", "3")')
  await sleep(900)
  check('新商品写入列表', (await js('__t.texts(".data-table tbody .cell-prod b")')).includes('测试商品 · 自动化'), JSON.stringify((await js('__t.texts(".data-table tbody .cell-prod b")')).slice(-3)))

  /* ==================== 4. 编辑商品（同一页面会话内，不刷新） ==================== */
  // 注意：mock 数据在内存里，刷新页面会重置；所以这里全程用页内跳转
  await js('__t.fill(".search input", "测试商品")')
  await js('__t.enter(".search input")')
  await sleep(1000)
  check('搜索到刚建的商品', (await js('__t.text(".f-note b")')) === '1', await js('__t.text(".f-note b")'))
  await js('__t.clickText(".data-table tbody tr .ops i", "编辑")')
  await sleep(1100)
  check('进入编辑页', (await js('location.pathname')).startsWith('/admin/products/') && (await js('location.pathname')).endsWith('/edit'), await js('location.pathname'))
  check('编辑页回填名称', (await js('__t.q(".form-main .inp")?.value')) === '测试商品 · 自动化', await js('__t.q(".form-main .inp")?.value'))
  check('编辑页回填分类', (await js("__t.q('.form-row.two select')?.selectedOptions?.[0]?.textContent?.trim()")) === '数码电子', await js("__t.q('.form-row.two select')?.selectedOptions?.[0]?.textContent?.trim()"))
  check('编辑页回填售价', (await js('__t.q(".form-row.three .f-cell:nth-child(1) .inp")?.value')) === '188')

  await js('__t.fill(".form-row.three .f-cell:nth-child(1) .inp", "288")')
  await sleep(200)
  await js('__t.clickText("#tb-actions-extra button", "保存")')
  await sleep(1600)
  check('编辑保存后回列表', (await js('location.pathname')) === '/admin/products', await js('location.pathname'))
  check('编辑保存有 toast', (await js('__t.texts(".toast")')).some((t) => t.includes('保存')), JSON.stringify(await js('__t.texts(".toast")')))

  /* 4.1 清理本次创建的商品（数据库持久化，跑完要还原） */
  await js(`(async () => {
    const token = localStorage.getItem('sg_admin_token');
    const list = await fetch('/api/admin/products?keyword=' + encodeURIComponent('测试商品') + '&size=50', {
      headers: { Authorization: 'Bearer ' + token }
    }).then(r => r.json());
    for (const p of (list.data?.list || [])) {
      await fetch('/api/admin/products/' + p.id, { method: 'DELETE', headers: { Authorization: 'Bearer ' + token } });
    }
    return true;
  })()`)

  /* ==================== 5. 订单管理 ==================== */
  await go('/admin/orders', 1200)
  await js(helpers)
  check('状态页签 6 个', (await js('__t.all(".order-tabs a").length')) === 6, await js('__t.all(".order-tabs a").length'))
  check('全部订单 8 条', (await js('__t.text(".order-tabs a b")')) === '8', await js('__t.text(".order-tabs a b")'))
  check('订单表格 8 行', (await js('__t.all(".order-table tbody tr").length')) === 8, await js('__t.all(".order-table tbody tr").length'))

  await js('__t.clickText(".order-tabs a", "待发货")')
  await sleep(900)
  check('待发货页签过滤生效', (await js('__t.all(".order-table tbody tr").length')) >= 1 && (await js('__t.texts(".order-table tbody .tag")')).every((t) => t === '待发货'), JSON.stringify(await js('__t.texts(".order-table tbody .tag")')))

  const shipCountBefore = await js('Number(__t.text(".order-tabs a:nth-child(3) b"))')
  await js('__t.clickText(".order-table tbody .ops i", "发货")')
  await sleep(1200)
  const shipCountAfter = await js('Number(__t.text(".order-tabs a:nth-child(3) b"))')
  check('发货后待发货计数 -1', shipCountAfter === shipCountBefore - 1, `${shipCountBefore} → ${shipCountAfter}`)
  check('发货有 toast', (await js('__t.all(".toast").length')) >= 1)

  await js('__t.clickText(".order-tabs a", "全部")')
  await sleep(900)
  await js('__t.clickText(".order-table tbody .ops i", "详情")')
  await sleep(500)
  check('详情抽屉打开', Boolean(await js('__t.q(".drawer")')))
  check('抽屉显示订单号', (await js('__t.text(".drawer .d-sub")')).startsWith('#SG'), await js('__t.text(".drawer .d-sub")'))
  check('抽屉显示商品明细', (await js('__t.all(".drawer .d-item").length')) >= 1, await js('__t.all(".drawer .d-item").length'))
  await js('__t.clickText(".drawer .btn-ghost", "关闭")')
  await sleep(300)
  check('抽屉可关闭', !(await js('__t.q(".drawer")')))

  // 导出
  await js('__t.clickText("#tb-actions-extra button", "导出订单")')
  await sleep(400)
  check('导出有提示', (await js('__t.texts(".toast")')).some((t) => t.includes('导出')), JSON.stringify(await js('__t.texts(".toast")')))

  /* ==================== 6. 布局核对 ==================== */
  await go('/admin/dashboard', 1400)
  await js(helpers)
  const layout = await js(`(() => {
    const cs = (s) => getComputedStyle(document.querySelector(s));
    const grid = cs('.dash-grid');
    const kpis = cs('.kpis');
    const sidebar = document.querySelector('.sidebar').getBoundingClientRect();
    const brand = cs('.sb-logo');
    return {
      sidebarW: Math.round(sidebar.width),
      dashCols: grid.gridTemplateColumns.split(' ').length,
      kpiCols: kpis.gridTemplateColumns.split(' ').length,
      brandBg: brand.backgroundColor,
      topbarBg: cs('.topbar').backgroundColor
    }
  })()`)
  check('侧栏宽 218', layout.sidebarW === 218, layout.sidebarW)
  check('仪表盘 3 列网格', layout.dashCols === 3, layout.dashCols)
  check('KPI 4 列网格', layout.kpiCols === 4, layout.kpiCols)
  check('侧栏 Logo 品牌橙', layout.brandBg === 'rgb(255, 90, 45)', layout.brandBg)

  const pass = checks.filter((c) => c.ok).length
  console.log(`\n===== 后台冒烟测试 ${pass}/${checks.length} 通过 =====`)
  for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.extra ? `   ← ${c.extra}` : ''}`)
  console.log(consoleErrors.length ? `\n控制台错误 ${consoleErrors.length} 条：\n` + consoleErrors.map((e) => '  ! ' + e).join('\n') : '\n控制台错误：无')

  ws.close()
  process.exit(pass === checks.length && consoleErrors.length === 0 ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
