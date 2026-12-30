// 阶段 4 接口测试：店铺设置 + 演示数据
//
// 前置：pnpm server:python（默认 8080）
// 用法：node scripts/smoke-settings-api.mjs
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

  /* ---------------- 店铺设置 ---------------- */
  const noToken = await call('/admin/settings')
  check('未登录读设置 401', noToken.status === 401, noToken.status)
  const asBuyer = await call('/admin/settings', { token: buyerToken })
  check('买家读设置 403', asBuyer.status === 403, asBuyer.status)

  const settings = await call('/admin/settings', { token: adminToken })
  check('设置接口可用', settings.status === 200, settings.payload?.message)
  check('返回店铺名称', typeof settings.data?.name === 'string' && settings.data.name.length > 0, settings.data?.name)
  check('返回交易与售后字段',
    settings.data?.shippingFee !== undefined && settings.data?.noReasonDays !== undefined && settings.data?.stockWarn !== undefined,
    JSON.stringify({ fee: settings.data?.shippingFee, days: settings.data?.noReasonDays, warn: settings.data?.stockWarn }))
  check('返回布尔开关', typeof settings.data?.allowGuestCart === 'boolean' && typeof settings.data?.invoice === 'boolean',
    `${settings.data?.allowGuestCart}/${settings.data?.invoice}`)

  const updated = await call('/admin/settings', {
    method: 'PUT',
    token: adminToken,
    body: {
      name: '拾光市集 · 接口测试',
      slogan: '测试标语',
      servicePhone: '400-000-0000',
      workTime: '每天 10:00 - 20:00',
      freeShipThreshold: 128,
      shippingFee: 12,
      noReasonDays: 15,
      autoConfirmDays: 7,
      stockWarn: 50,
      allowGuestCart: false,
      invoice: true,
      remark: '接口测试写入'
    }
  })
  check('保存设置成功', updated.status === 200, updated.payload?.message)
  check('保存后名称已更新', updated.data?.name === '拾光市集 · 接口测试', updated.data?.name)
  check('保存后数值生效', Number(updated.data?.shippingFee) === 12 && Number(updated.data?.freeShipThreshold) === 128,
    `${updated.data?.shippingFee}/${updated.data?.freeShipThreshold}`)

  const reread = await call('/admin/settings', { token: adminToken })
  check('重新读取是保存后的值', reread.data?.name === '拾光市集 · 接口测试' && Number(reread.data?.noReasonDays) === 15,
    `${reread.data?.name}/${reread.data?.noReasonDays}`)
  check('布尔开关持久化', reread.data?.allowGuestCart === false, reread.data?.allowGuestCart)

  const emptyName = await call('/admin/settings', { method: 'PUT', token: adminToken, body: { name: '  ' } })
  check('空店名被拒 400', emptyName.status === 400 && emptyName.payload.message.includes('店铺名称'), emptyName.payload?.message)

  const badFee = await call('/admin/settings', {
    method: 'PUT',
    token: adminToken,
    body: { name: '拾光市集', shippingFee: -1 }
  })
  check('负数运费被拒 400', badFee.status === 400, badFee.payload?.message)

  // 还原成默认值
  await call('/admin/settings', {
    method: 'PUT',
    token: adminToken,
    body: {
      name: '拾光市集',
      slogan: '让每一次开箱，都值得期待',
      servicePhone: '400-820-1024',
      workTime: '每天 09:00 - 21:00',
      freeShipThreshold: 99,
      shippingFee: 8,
      noReasonDays: 7,
      autoConfirmDays: 10,
      stockWarn: 100,
      allowGuestCart: true,
      invoice: true,
      remark: '秋季焕新活动期间，全场满 300 减 50。'
    }
  })
  const restored = await call('/admin/settings', { token: adminToken })
  check('已恢复默认设置', restored.data?.name === '拾光市集' && Number(restored.data?.shippingFee) === 8, restored.data?.name)

  /* ---------------- 演示数据 ---------------- */
  const status = await call('/admin/demo/status', { token: adminToken })
  check('演示数据状态可读', status.status === 200, status.payload?.message)
  check('数据源标记为 MySQL', status.data?.datasource === 'MySQL', status.data?.datasource)
  const buyerAccounts = (await call('/admin/accounts?role=user&size=50', { token: adminToken })).data.total
  check('返回各表数据量',
    status.data?.products >= 16 && status.data?.orders === 8 && status.data?.members === buyerAccounts,
    JSON.stringify({ p: status.data?.products, o: status.data?.orders, m: status.data?.members, buyers: buyerAccounts }))

  const reset = await call('/admin/demo/reset', { method: 'POST', token: adminToken })
  check('重置演示数据成功', reset.status === 200, reset.payload?.message)
  check('重置后订单回到 8 单', reset.data?.orders === 8, reset.data?.orders)
  const afterStatus = await call('/admin/demo/status', { token: adminToken })
  check('重置后购物车已清空', afterStatus.data?.cartItems === 0, afterStatus.data?.cartItems)

  const asBuyerReset = await call('/admin/demo/reset', { method: 'POST', token: buyerToken })
  check('买家无权重置数据 403', asBuyerReset.status === 403, asBuyerReset.status)

  const pass = results.filter((r) => r.ok).length
  console.log(`\n===== 阶段4 设置/演示数据接口测试 ${pass}/${results.length} 通过 =====`)
  for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.extra ? `   ← ${r.extra}` : ''}`)
  process.exit(pass === results.length ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
