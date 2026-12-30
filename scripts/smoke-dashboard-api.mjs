// 阶段 3 接口测试：仪表盘聚合 + 会员管理 + 登录页经营数据
//
// 前置：pnpm server:python（默认 8080）
// 用法：node scripts/smoke-dashboard-api.mjs
const HOST = process.env.API_HOST || 'http://127.0.0.1:8080'

const results = []
const check = (name, ok, extra = '') =>
  results.push({ name, ok: Boolean(ok), extra: extra === undefined ? '' : String(extra) })

async function call(path, { method = 'GET', body, token } = {}) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(HOST + '/api' + path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body)
  })
  let payload = null
  try {
    payload = await res.json()
  } catch {
    payload = null
  }
  return { status: res.status, payload, data: payload?.data }
}

async function main() {
  const adminToken = (await call('/auth/login', {
    method: 'POST',
    body: { account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' }
  })).data.token
  const buyerToken = (await call('/auth/login', {
    method: 'POST',
    body: { account: '13800004210', password: '123456', loginAs: 'user' }
  })).data.token

  // 从干净基线开始
  await call('/admin/demo/reset', { method: 'POST', token: adminToken })

  /* ---------------- 仪表盘 ---------------- */
  const dash = await call('/admin/dashboard', { token: adminToken })
  const d = dash.data || {}
  check('仪表盘接口可用', dash.status === 200, dash.payload?.message)
  check('KPI 4 张', d.kpis?.length === 4, d.kpis?.length)
  check('今日销售额为数字', Number(d.kpis?.[0]?.value) >= 0, d.kpis?.[0]?.value)
  check('今日订单数来自真实订单', Number(d.kpis?.[1]?.value) === 2, d.kpis?.[1]?.value)
  // 新增用户 = 今天注册的会员数（种子会员可能是前几天建的，所以动态算）
  const membersAll = await call('/admin/members?size=50', { token: adminToken })
  const now = new Date()
  const todayText = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
  const expectedNewUsers = membersAll.data.list.filter((m) => m.createdAt === todayText).length
  check('新增用户数 = 今日注册会员数', Number(d.kpis?.[2]?.value) === expectedNewUsers, `${d.kpis?.[2]?.value} vs ${expectedNewUsers}`)
  check('待发货订单 2 单', Number(d.kpis?.[3]?.value) === 2, d.kpis?.[3]?.value)

  check('趋势 14 个点', d.trend?.length === 14, d.trend?.length)
  check('趋势点含日期/金额/订单数', /^\d{2}\/\d{2}$/.test(d.trend[0].date) && 'amount' in d.trend[0] && 'orders' in d.trend[0],
    JSON.stringify(d.trend[0]))
  check('今日趋势与 KPI 一致', Number(d.trend[13].amount) === Number(d.kpis[0].value),
    `${d.trend[13].amount} vs ${d.kpis[0].value}`)
  const trendSum = d.trend.reduce((s, p) => s + Number(p.amount), 0)
  check('近 14 天金额 ≥ 本周金额', trendSum >= Number(d.weekAmount), `${trendSum} >= ${d.weekAmount}`)

  check('分类占比有数据', d.categoryShare?.length >= 3, JSON.stringify(d.categoryShare?.map((c) => c.name)))
  const percentSum = d.categoryShare.reduce((s, c) => s + Number(c.percent), 0)
  check('占比合计约 100%', Math.abs(percentSum - 100) <= 2, percentSum)
  check('分类占比带颜色', d.categoryShare.every((c) => /^#/.test(c.color)), d.categoryShare?.[0]?.color)

  check('待处理订单 3 条', d.pending?.length === 3, d.pending?.length)
  check('待处理订单只有待付款/待发货', d.pending.every((o) => ['待付款', '待发货'].includes(o.status)),
    JSON.stringify(d.pending?.map((o) => o.status)))
  check('热销 Top5 五行', d.top?.length === 5, d.top?.length)
  check('Top5 按销量降序', d.top.every((p, i) => i === 0 || d.top[i - 1].sales >= p.sales),
    JSON.stringify(d.top?.map((p) => p.sales)))
  check('Top5 带封面与库存', d.top.every((p) => p.cover && p.stock !== undefined), d.top?.[0]?.name)

  /* ---------------- 登录页经营数据（匿名） ---------------- */
  const summary = await call('/shop/login-summary')
  check('登录页经营数据可匿名访问', summary.status === 200, summary.status)
  check('今日销售额与仪表盘一致', Number(summary.data.todayAmount) === Number(d.kpis[0].value),
    `${summary.data?.todayAmount} vs ${d.kpis[0].value}`)
  check('订单处理率为 0-100', Number(summary.data.orderRate) >= 0 && Number(summary.data.orderRate) <= 100, summary.data?.orderRate)

  /* ---------------- 会员管理 ---------------- */
  const members = await call('/admin/members', { token: adminToken })
  const buyerAccounts = (await call('/admin/accounts?role=user&size=50', { token: adminToken })).data.total
  check('会员数与买家账号数一致', members.data?.total === buyerAccounts, `${members.data?.total} vs ${buyerAccounts}`)
  check('会员统计含禁用数', members.data?.summary?.disabled >= 1, members.data?.summary?.disabled)
  check('首屏 8 行', members.data?.list?.length === 8, members.data?.list?.length)
  check('按消费额降序', members.data.list.every((m, i) => i === 0 || Number(members.data.list[i - 1].spent) >= Number(m.spent)),
    JSON.stringify(members.data.list.map((m) => Number(m.spent))))
  const top = members.data.list[0]
  check('消费额最高是林小满（3 单）', top.name === '林小满' && top.orderCount === 3, `${top.name}/${top.orderCount}`)
  check('会员行带等级与成长值', Boolean(top.level) && top.growth >= 0, `${top.level}/${top.growth}`)

  const gold = await call('/admin/members?level=' + encodeURIComponent('黄金会员'), { token: adminToken })
  check('按等级筛选：黄金会员 3 位', gold.data?.total === 3, gold.data?.total)
  check('筛选结果等级正确', gold.data.list.every((m) => m.level === '黄金会员'), JSON.stringify(gold.data.list.map((m) => m.level)))

  const search = await call('/admin/members?keyword=' + encodeURIComponent('王雨桐'), { token: adminToken })
  check('搜索会员命中 1 位', search.data?.total === 1 && search.data.list[0].name === '王雨桐', search.data?.total)

  /* ---------------- 会员启停 ---------------- */
  const target = search.data.list[0]
  // 先归一到「正常」，避免上一次运行留下的状态干扰
  if (target.status !== '正常') {
    await call(`/admin/members/${target.accountId}/status`, { method: 'PATCH', token: adminToken })
  }
  const disabled = await call(`/admin/members/${target.accountId}/status`, { method: 'PATCH', token: adminToken })
  check('禁用会员成功', disabled.data?.status === '已禁用', disabled.data?.status)
  const loginBlocked = await call('/auth/login', {
    method: 'POST',
    body: { account: target.phone, password: '123456', loginAs: 'user' }
  })
  check('禁用后该会员无法登录', loginBlocked.status === 403, loginBlocked.payload?.message)
  const enabled = await call(`/admin/members/${target.accountId}/status`, { method: 'PATCH', token: adminToken })
  check('恢复会员成功', enabled.data?.status === '正常', enabled.data?.status)

  const asBuyer = await call('/admin/members', { token: buyerToken })
  check('买家访问会员管理 403', asBuyer.status === 403, asBuyer.status)
  const noToken = await call('/admin/dashboard')
  check('未登录访问仪表盘 401', noToken.status === 401, noToken.status)

  const pass = results.filter((r) => r.ok).length
  console.log(`\n===== 阶段3 仪表盘/会员接口测试 ${pass}/${results.length} 通过 =====`)
  for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.extra ? `   ← ${r.extra}` : ''}`)
  process.exit(pass === results.length ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
