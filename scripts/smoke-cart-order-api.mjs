// 阶段 2 接口测试：购物车 / 下单结算 / 订单管理 / 优惠券
//
// 前置：pnpm server:python（默认 8080）
// 用法：node scripts/smoke-cart-order-api.mjs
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

const admin = async () =>
  (await call('/auth/login', { method: 'POST', body: { account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' } })).data.token
const buyer = async (account = '13800004210', password = '123456') =>
  (await call('/auth/login', { method: 'POST', body: { account, password, loginAs: 'user' } })).data

async function main() {
  const adminToken = await admin()
  await call('/admin/demo/reset', { method: 'POST', token: adminToken })
  const buyerLogin = await buyer()
  const buyerToken = buyerLogin.token
  check('管理员/买家都能登录', Boolean(adminToken) && Boolean(buyerToken))

  /* ---------- 优惠券 ---------- */
  const coupons = await call('/shop/coupons')
  check('商城可见 3 张进行中的券', coupons.data?.length === 3, coupons.data?.length)

  /* ---------- 购物车：先清空 ---------- */
  const before = await call('/app/cart', { token: buyerToken })
  check('买家购物车初始为空', Array.isArray(before.data) && before.data.length === 0, before.data?.length)

  /* 加购：耳机 雾黑/标准版 ×2 */
  const added = await call('/app/cart', {
    method: 'POST',
    token: buyerToken,
    body: { productId: 1, spec: { 颜色: '雾黑', 版本: '标准版' }, qty: 2 }
  })
  check('加入购物车成功', added.status === 200, added.payload?.message)
  check('购物车行带规格与价格', added.data?.spec === '颜色：雾黑 / 版本：标准版' && Number(added.data?.price) === 299,
    `${added.data?.spec} / ${added.data?.price}`)
  check('购物车行未失效', added.data?.invalid === false, added.data?.invalid)

  const again = await call('/app/cart', {
    method: 'POST',
    token: buyerToken,
    body: { productId: 1, spec: { 颜色: '雾黑', 版本: '标准版' }, qty: 1 }
  })
  check('同 SKU 再加购会合并数量', again.data?.qty === 3, again.data?.qty)

  const offShelf = await call('/app/cart', { method: 'POST', token: buyerToken, body: { productId: 8, qty: 1 } })
  check('已下架商品不能加购', offShelf.status === 400, offShelf.payload?.message)

  /* 改数量 / 勾选 */
  const rowId = added.data.id
  const updated = await call(`/app/cart/${rowId}`, { method: 'PATCH', token: buyerToken, body: { qty: 2 } })
  check('修改数量成功', updated.data?.qty === 2, updated.data?.qty)

  const unchecked = await call(`/app/cart/${rowId}`, { method: 'PATCH', token: buyerToken, body: { checked: false } })
  check('取消勾选成功', unchecked.data?.checked === false, unchecked.data?.checked)

  const emptyCheckout = await call('/app/orders', { method: 'POST', token: buyerToken, body: {} })
  check('未勾选商品时不能下单', emptyCheckout.status === 400, emptyCheckout.payload?.message)

  await call(`/app/cart/${rowId}`, { method: 'PATCH', token: buyerToken, body: { checked: true } })

  /* ---------- 下单结算 ---------- */
  const stockBefore = (await call('/shop/products/1')).data.product
  const skuBefore = stockBefore.skus.find((s) => s.spec['颜色'] === '雾黑' && s.spec['版本'] === '标准版')

  const order = await call('/app/orders', {
    method: 'POST',
    token: buyerToken,
    body: { receiverName: '林小满', receiverPhone: '13800004210', address: '陕西省西安市 雁塔区' }
  })
  const orderNo = order.data?.orderNo
  check('下单成功并返回订单号', order.status === 200 && orderNo?.startsWith('#SG'), orderNo)
  check('订单金额 = 598 - 最优券 100', Number(order.data?.itemsAmount) === 598 && Number(order.data?.discount) === 100 && Number(order.data?.amount) === 498,
    `${order.data?.itemsAmount}/${order.data?.discount}/${order.data?.amount}`)
  check('订单状态为待付款', order.data?.status === '待付款', order.data?.status)
  check('订单明细 1 条', order.data?.items?.length === 1, order.data?.items?.length)

  const cartAfter = await call('/app/cart', { token: buyerToken })
  check('下单后购物车清空', cartAfter.data?.length === 0, cartAfter.data?.length)

  const productAfter = (await call('/shop/products/1')).data.product
  const skuAfter = productAfter.skus.find((s) => s.spec['颜色'] === '雾黑' && s.spec['版本'] === '标准版')
  check('下单后 SKU 库存 -2', skuAfter.stock === skuBefore.stock - 2, `${skuBefore.stock} → ${skuAfter.stock}`)
  check('下单后商品总库存 -2', productAfter.stock === stockBefore.stock - 2, `${stockBefore.stock} → ${productAfter.stock}`)
  check('下单后销量 +2', productAfter.sales === stockBefore.sales + 2, `${stockBefore.sales} → ${productAfter.sales}`)

  /* ---------- 我的订单 / 个人中心 ---------- */
  const mine = await call('/app/orders', { token: buyerToken })
  check('我的订单包含新订单', mine.data?.some((o) => o.orderNo === orderNo), mine.data?.length)
  const profile = await call('/app/profile', { token: buyerToken })
  check('个人中心返回账号信息', profile.data?.user?.name === '林小满', profile.data?.user?.name)
  check('个人中心订单计数包含待付款', profile.data?.counts?.waitPay >= 1, profile.data?.counts?.waitPay)
  check('个人中心最近订单 3 条', profile.data?.orders?.length === 3, profile.data?.orders?.length)

  /* ---------- 后台订单管理 ---------- */
  const adminList = await call('/admin/orders', { token: adminToken })
  check('后台订单总数 9（8 种子 + 1 新单）', adminList.data?.total === 9, adminList.data?.total)
  check('页签计数齐全', adminList.data?.statuses?.length === 6, JSON.stringify(adminList.data?.counts))

  const pending = await call('/admin/orders?status=' + encodeURIComponent('待发货'), { token: adminToken })
  const toShip = pending.data.list[0]
  const shipped = await call(`/admin/orders/${encodeURIComponent(toShip.orderNo)}/ship`, { method: 'PATCH', token: adminToken })
  check('发货成功', shipped.data?.status === '已发货', shipped.data?.status)
  const shipAgain = await call(`/admin/orders/${encodeURIComponent(toShip.orderNo)}/ship`, { method: 'PATCH', token: adminToken })
  check('重复发货被拒', shipAgain.status === 400, shipAgain.payload?.message)

  const urged = await call(`/admin/orders/${encodeURIComponent(orderNo)}/urge`, { method: 'PATCH', token: adminToken })
  check('催付接口可用', urged.status === 200, urged.payload?.message)

  const detail = await call(`/admin/orders/${encodeURIComponent(orderNo)}`, { token: adminToken })
  check('订单详情可查', detail.data?.orderNo === orderNo && detail.data?.items?.length === 1, detail.data?.orderNo)

  const buyerForbidden = await call('/admin/orders', { token: buyerToken })
  check('买家访问订单管理 403', buyerForbidden.status === 403, buyerForbidden.status)

  /* ---------- 清理：删掉测试订单并核对库存还原 ---------- */
  const deleted = await call(`/admin/orders/${encodeURIComponent(orderNo)}`, { method: 'DELETE', token: adminToken })
  check('删除订单成功', deleted.status === 200, deleted.payload?.message)
  const restored = (await call('/shop/products/1')).data.product
  check('删单后库存还原', restored.stock === stockBefore.stock, `${restored.stock} vs ${stockBefore.stock}`)
  const listAfter = await call('/admin/orders', { token: adminToken })
  check('清理后订单数回到 8', listAfter.data?.total === 8, listAfter.data?.total)

  const pass = results.filter((r) => r.ok).length
  console.log(`\n===== 阶段2 购物车/订单接口测试 ${pass}/${results.length} 通过 =====`)
  for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.extra ? `   ← ${r.extra}` : ''}`)
  process.exit(pass === results.length ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
