// 后台第二阶段（用户 / 分类 / 营销 / 设置）冒烟测试（纯 Node + CDP）
//
// 用法：
//   1) npm run dev
//   2) chrome --headless=new --remote-debugging-port=9222 --user-data-dir=%TEMP%\sg-chrome about:blank
//   3) node scripts/smoke-admin2.mjs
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
  const go = async (path, wait = 1000) => {
    await send('Page.navigate', { url: APP + path })
    await sleep(wait)
  }
  /** 页内跳转（不刷新，保住内存里的 mock 数据） */
  const spa = async (path, wait = 1200) => {
    await js(`history.pushState({}, '', ${JSON.stringify(path)}); window.dispatchEvent(new PopStateEvent('popstate')); true`)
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
      enter: (s) => { const el = document.querySelector(s); el.dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter', keyCode: 13, bubbles: true })); return true },
      url: () => location.pathname + location.search
    };
    window.confirm = () => true;
  `

  await send('Runtime.enable')
  await send('Page.enable')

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

  /** 删除名字里包含关键字的分类（数据库持久化，重复跑要自清洁） */
  const cleanupCategories = async (keyword) => js(`(async () => {
    const token = localStorage.getItem('sg_admin_token');
    const res = await fetch('/api/admin/categories', { headers: { Authorization: 'Bearer ' + token } }).then(r => r.json());
    let n = 0;
    for (const c of (res.data?.list || [])) {
      if (c.name.includes(${JSON.stringify(keyword)})) {
        const del = await fetch('/api/admin/categories/' + c.id, { method: 'DELETE', headers: { Authorization: 'Bearer ' + token } }).then(r => r.json());
        if (del.code === 0) n++;
      }
    }
    return n;
  })()`)
  await cleanupCategories('测试分类')
  await cleanupCategories('耳机音响')

  /* ==================== 1. 用户管理 ==================== */
  await go('/admin/users', 1300)
  await js(helpers)
  const memberTotal = await js(`(async () => {
    const token = localStorage.getItem('sg_admin_token');
    const res = await fetch('/api/admin/members?size=1', { headers: { Authorization: 'Bearer ' + token } }).then(r => r.json());
    return res.data.total;
  })()`)
  check('会员总数与接口一致', Number(await js('__t.text(".f-note b")')) === memberTotal, `${await js('__t.text(".f-note b")')} vs ${memberTotal}`)
  check('首屏 8 行', (await js('__t.all(".data-table tbody tr").length')) === 8, await js('__t.all(".data-table tbody tr").length'))
  check('按消费额降序（首行消费最高）', (await js('__t.text(".data-table tbody .cell-prod b")')) === '林小满', await js('__t.text(".data-table tbody .cell-prod b")'))
  check('等级标签渲染', ['普通会员','白银会员','黄金会员','钻石会员'].includes(await js('__t.text(".data-table tbody tr td:nth-child(3) .tag")')), await js('__t.text(".data-table tbody tr td:nth-child(3) .tag")'))

  // 等级筛选
  await js('__t.select(".filter-bar select", "黄金会员")')
  await sleep(900)
  check('黄金会员 3 位', (await js('__t.all(".data-table tbody tr").length')) === 3, await js('__t.all(".data-table tbody tr").length'))
  check('筛选后全是黄金会员', (await js('__t.texts(".data-table tbody tr td:nth-child(3) .tag")')).every((t) => t === '黄金会员'), JSON.stringify(await js('__t.texts(".data-table tbody tr td:nth-child(3) .tag")')))

  // 搜索（顶栏）
  await js('__t.select(".filter-bar select", "")')
  await sleep(700)
  await js('__t.fill(".search input", "王雨桐")')
  await js('__t.enter(".search input")')
  await sleep(900)
  check('搜索命中 1 位', (await js('__t.all(".data-table tbody tr").length')) === 1, await js('__t.all(".data-table tbody tr").length'))
  check('搜索结果是王雨桐', (await js('__t.text(".data-table tbody .cell-prod b")')) === '王雨桐')

  // 详情抽屉
  await js('__t.clickText(".data-table tbody .ops i", "详情")')
  await sleep(400)
  check('会员详情抽屉打开', Boolean(await js('__t.q(".drawer")')), await js('__t.text(".drawer h3")'))
  check('抽屉显示累计消费', (await js('__t.all(".drawer .d-row").length')) >= 6, await js('__t.all(".drawer .d-row").length'))
  await js('__t.clickText(".drawer .btn-ghost", "关闭")')
  await sleep(300)

  // 禁用
  await js('__t.clickText(".data-table tbody .ops i", "禁用")')
  await sleep(1000)
  check('禁用后状态变灰', (await js('__t.text(".data-table tbody tr td:nth-child(7) .tag")')) === '已禁用', await js('__t.text(".data-table tbody tr td:nth-child(7) .tag")'))
  check('禁用有 toast', (await js('__t.texts(".toast")')).some((t) => t.includes('禁用')), JSON.stringify(await js('__t.texts(".toast")')))

  // 恢复，避免污染后续运行
  await js('__t.clickText(".data-table tbody .ops i", "启用")')
  await sleep(1000)
  check('会员可恢复', (await js('__t.text(".data-table tbody tr td:nth-child(7) .tag")')) === '正常', await js('__t.text(".data-table tbody tr td:nth-child(7) .tag")'))

  /* ==================== 2. 分类管理 ==================== */
  await spa('/admin/categories', 1400)
  await js(helpers)
  check('分类 6 个', (await js('__t.all(".data-table tbody tr").length')) === 6, await js('__t.all(".data-table tbody tr").length'))
  check('数码电子商品数正确（5 件）', (await js('__t.text(".data-table tbody tr:nth-child(2) td:nth-child(4)")')).includes('5'), await js('__t.text(".data-table tbody tr:nth-child(2) td:nth-child(4)")'))

  // 新增分类
  await js('__t.clickText("#tb-actions-extra button", "新增分类")')
  await sleep(400)
  check('新增分类弹窗打开', Boolean(await js('__t.q(".modal-card")')))
  await js('__t.fill(".modal-card .f-input input", "耳机音响")')
  await js('__t.clickText(".modal-card button", "保存")')
  await sleep(1200)
  check('新分类写入列表（7 个）', (await js('__t.all(".data-table tbody tr").length')) === 7, await js('__t.all(".data-table tbody tr").length'))
  check('新分类在最末', (await js('__t.texts(".data-table tbody .cell-prod")')).some((t) => t.includes('耳机音响')), JSON.stringify((await js('__t.texts(".data-table tbody .cell-prod")')).slice(-2)))

  // 排序上移
  const orderBefore = await js('__t.texts(".data-table tbody .cell-prod")')
  await js("__t.all('.data-table tbody tr').at(-1).querySelector('.sort-btns button').click(); true")
  await sleep(900)
  const orderAfter = await js('__t.texts(".data-table tbody .cell-prod")')
  check('上移后顺序变化', JSON.stringify(orderBefore) !== JSON.stringify(orderAfter), `before=${JSON.stringify(orderBefore)}\nafter=${JSON.stringify(orderAfter)}`)

  // 停用
  await js("__t.all('.data-table tbody tr').at(-1).querySelectorAll('.ops i')[1].click(); true")
  await sleep(900)
  check('分类可停用', (await js('__t.all(".data-table tbody tr .tag.gray").length')) >= 1, await js('__t.all(".data-table tbody tr .tag.gray").length'))

  // 再启用回来（用户端筛选只展示启用的分类，后面要验证它出现）
  await js("__t.all('.data-table tbody tr').at(-1).querySelectorAll('.ops i')[1].click(); true")
  await sleep(900)
  check('分类可重新启用', (await js('__t.all(".data-table tbody tr .tag.gray").length')) === 0, await js('__t.all(".data-table tbody tr .tag.gray").length'))

  // 删除有商品的分类 → 被拦
  await js("__t.all('.data-table tbody tr')[1].querySelectorAll('.ops i')[2].click(); true")
  await sleep(900)
  check('有商品的分类删除被拦', (await js('__t.texts(".toast")')).some((t) => t.includes('还有')), JSON.stringify(await js('__t.texts(".toast")')))

  /* ==================== 3. 营销中心 ==================== */
  await spa('/admin/marketing', 1400)
  await js(helpers)
  check('优惠券 4 张', (await js('__t.all(".data-table tbody tr").length')) === 4, await js('__t.all(".data-table tbody tr").length'))
  check('核销率有进度条', (await js('__t.all(".rate-bar").length')) === 4, await js('__t.all(".rate-bar").length'))

  await js('__t.clickText("#tb-actions-extra button", "新建优惠券")')
  await sleep(400)
  check('新建券弹窗打开', Boolean(await js('__t.q(".modal-card")')))

  // 门槛小于优惠 → 报错
  await js('__t.fill(".modal-card label.field:nth-of-type(1) input", "10")')
  await js('__t.fill(".modal-card label.field:nth-of-type(2) input", "20")')
  await js('__t.clickText(".modal-card button", "创建")')
  await sleep(900)
  check('门槛小于优惠金额被拦', (await js('__t.text(".modal-err")')).includes('门槛'), await js('__t.text(".modal-err")'))

  await js('__t.fill(".modal-card label.field:nth-of-type(1) input", "600")')
  await js('__t.fill(".modal-card label.field:nth-of-type(2) input", "120")')
  await js('__t.clickText(".modal-card button", "创建")')
  await sleep(1200)
  check('新券写入列表（5 张）', (await js('__t.all(".data-table tbody tr").length')) === 5, await js('__t.all(".data-table tbody tr").length'))
  check('新券名称正确', (await js('__t.texts(".data-table tbody tr .cell-prod b")')).includes('满 600 减 120'), JSON.stringify(await js('__t.texts(".data-table tbody tr .cell-prod b")')))

  const activeBefore = await js('__t.text(".data-table tbody tr:last-child .tag")')
  await js("__t.all('.data-table tbody tr').at(-1).querySelector('.ops i').click(); true")
  await sleep(900)
  check('优惠券可启停', (await js('__t.text(".data-table tbody tr:last-child .tag")')) !== activeBefore, `${activeBefore} → ${await js('__t.text(".data-table tbody tr:last-child .tag")')}`)

  /* ==================== 4. 设置 ==================== */
  await spa('/admin/settings', 1400)
  await js(helpers)
  check('设置页 4 个卡片（含演示数据）', (await js('__t.all(".form-card").length')) === 4, await js('__t.all(".form-card").length'))
  check('演示数据卡片存在', (await js('__t.texts(".fc-head span")')).includes('演示数据'), JSON.stringify(await js('__t.texts(".fc-head span")')))
  check('回填店铺名称', (await js('__t.q(".form-card .inp")?.value')) === '拾光市集', await js('__t.q(".form-card .inp")?.value'))

  await js('__t.fill(".form-card .inp", "拾光市集 · 二号店")')
  await sleep(200)
  check('改动后出现未保存提示', Boolean(await js('__t.q(".dirty-tip")')))
  await js('__t.clickText("#tb-actions-extra button", "保存设置")')
  await sleep(1000)
  check('保存有 toast', (await js('__t.texts(".toast")')).some((t) => t.includes('已保存')), JSON.stringify(await js('__t.texts(".toast")')))
  check('保存后未保存提示消失', !(await js('__t.q(".dirty-tip")')))
  check('保存后输入框值保留', (await js('__t.q(".form-card .inp")?.value')) === '拾光市集 · 二号店')

  // 空名称校验
  await js('__t.fill(".form-card .inp", "")')
  await js('__t.clickText("#tb-actions-extra button", "保存设置")')
  await sleep(700)
  check('空店名被拦', (await js('__t.texts(".toast")')).some((t) => t.includes('不能为空')), JSON.stringify(await js('__t.texts(".toast")')))

  // 还原店名，避免污染后续运行
  await js(`(async () => {
    const token = localStorage.getItem('sg_admin_token');
    const current = await fetch('/api/admin/settings', { headers: { Authorization: 'Bearer ' + token } }).then(r => r.json());
    const body = { ...current.data, name: '拾光市集' };
    await fetch('/api/admin/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
      body: JSON.stringify(body)
    });
    return true;
  })()`)

  /* ==================== 5. 跨端联动：新分类出现在用户端筛选 ==================== */
  // mock 数据在内存里，所以这里用 pushState + popstate 做"页内"跳转，避免整页刷新把数据重置
  await js(`history.pushState({}, '', '/products'); window.dispatchEvent(new PopStateEvent('popstate')); true`)
  await sleep(1500)
  const filterNames = await js('__t.texts(".web-filter .wf-group:nth-child(1) a")')
  check('用户端筛选出现新分类', filterNames.some((t) => t.includes('耳机音响')), JSON.stringify(filterNames))

  await cleanupCategories('耳机音响')

  const pass = checks.filter((c) => c.ok).length
  console.log(`\n===== 后台二期冒烟测试 ${pass}/${checks.length} 通过 =====`)
  for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.extra ? `   ← ${c.extra}` : ''}`)
  console.log(consoleErrors.length ? `\n控制台错误 ${consoleErrors.length} 条：\n` + consoleErrors.map((e) => '  ! ' + e).join('\n') : '\n控制台错误：无')

  ws.close()
  process.exit(pass === checks.length && consoleErrors.length === 0 ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})

