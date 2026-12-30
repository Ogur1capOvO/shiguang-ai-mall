// 买家端订单流转接口测试：付款 → 商家发货 → 确认收货，以及取消 / 再来一单 / 越权保护
//
// 前置：pnpm server:python（默认 8080）
// 用法：node scripts/smoke-buyer-order-api.mjs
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

const login = async (account, password, loginAs) =>
  (await call('/auth/login', { method: 'POST', body: { account, password, loginAs } })).data

async function main() {
  const adminToken = (await login('admin@shiguang.com', 'admin123', 'admin')).token
  await call('/admin/demo/reset', { method: 'POST', token: adminToken })

  const buyerA = await login('13800004210', '123456', 'user')
  const buyerB = await login('13812344210', '123456', 'user')
  check('两个买家账号可登录', Boolean(buyerA?.token) && Boolean(buyerB?.token), `${buyerA?.user?.name} / ${buyerB?.user?.name}`)

  const tokenA = buyerA.token
  const tokenB = buyerB.token

  // 清空 A 的购物车
  const cart = await call('/app/cart', { token: tokenA })
  for (const row of cart.data || []) await call(`/app/cart/${row.id}`, { method: 'DELETE', token: tokenA })

  /* ---------- 构造两笔待付款订单 ---------- */
  const skuStock = async () => (await call('/shop/products/1')).data.product.stock

  const stock0 = await skuStock()

  await call('/app/cart', {
    method: 'POST',
    token: tokenA,
    body: { productId: 1, spec: { 颜色: '雾黑', 版本: '标准版' }, qty: 1 }
  })
  const order1 = await call('/app/orders', {
    method: 'POST',
    token: tokenA,
    body: { receiverName: '林小满', receiverPhone: '13800004210', address: '陕西省西安市 雁塔区' }
  })
  const no1 = order1.data?.orderNo
  check('下单 1 成功（待付款）', order1.status === 200 && order1.data?.status === '待付款', `${no1} / ${order1.data?.status}`)

  await call('/app/cart', {
    method: 'POST',
    token: tokenA,
    body: { productId: 1, spec: { 颜色: '雾黑', 版本: '标准版' }, qty: 2 }
  })
  const order2 = await call('/app/orders', {
    method: 'POST',
    token: tokenA,
    body: { receiverName: '林小满', receiverPhone: '13800004210', address: '陕西省西安市 雁塔区' }
  })
  const no2 = order2.data?.orderNo
  check('下单 2 成功（待付款）', order2.status === 200 && order2.data?.status === '待付款', no2)
  check('下单后库存累计 -3', (await skuStock()) === stock0 - 3, `${stock0} → ${await skuStock()}`)

  /* ---------- 我的订单列表 / 筛选 ---------- */
  const all = await call('/app/orders', { token: tokenA })
  check('我的订单包含两笔新单', [no1, no2].every((no) => all.data?.some((o) => o.orderNo === no)), all.data?.length)

  const waitPay = await call('/app/orders?status=' + encodeURIComponent('待付款'), { token: tokenA })
  check('待付款筛选命中两单', waitPay.data?.filter((o) => [no1, no2].includes(o.orderNo)).length === 2, waitPay.data?.length)
  check('待付款筛选不含其它状态', waitPay.data?.every((o) => o.status === '待付款'), waitPay.data?.[0]?.status)

  const waitShip = await call('/app/orders?status=' + encodeURIComponent('待发货'), { token: tokenA })
  check('待发货筛选不含新单', !waitShip.data?.some((o) => [no1, no2].includes(o.orderNo)), waitShip.data?.length)

  const onlyB = await call('/app/orders', { token: tokenB })
  check('买家 B 看不到 A 的订单', !onlyB.data?.some((o) => [no1, no2].includes(o.orderNo)), onlyB.data?.length)

  /* ---------- 详情 + 越权 ---------- */
  const detail = await call(`/app/orders/${encodeURIComponent(no1)}`, { token: tokenA })
  check('订单详情可查并带明细', detail.data?.orderNo === no1 && detail.data?.items?.length === 1, detail.data?.items?.length)
  check('详情带 skuId 便于再来一单', detail.data?.items?.[0]?.skuId != null, detail.data?.items?.[0]?.skuId)

  const crossDetail = await call(`/app/orders/${encodeURIComponent(no1)}`, { token: tokenB })
  check('越权查看他人订单 404', crossDetail.status === 404, crossDetail.payload?.message)
  const crossPay = await call(`/app/orders/${encodeURIComponent(no1)}/pay`, { method: 'POST', token: tokenB })
  check('越权支付他人订单 404', crossPay.status === 404, crossPay.payload?.message)

  /* ---------- 付款 ---------- */
  const paid = await call(`/app/orders/${encodeURIComponent(no1)}/pay`, { method: 'POST', token: tokenA })
  check('付款成功进入待发货', paid.data?.status === '待发货', paid.data?.status)
  check('付款记录 paidAt', Boolean(paid.data?.paidAt), paid.data?.paidAt)

  const payAgain = await call(`/app/orders/${encodeURIComponent(no1)}/pay`, { method: 'POST', token: tokenA })
  check('重复付款被拒', payAgain.status === 400, payAgain.payload?.message)

  const receiveTooEarly = await call(`/app/orders/${encodeURIComponent(no1)}/receive`, { method: 'POST', token: tokenA })
  check('未发货不能确认收货', receiveTooEarly.status === 400, receiveTooEarly.payload?.message)

  /* ---------- 商家发货 ---------- */
  const pendingBefore = await call('/admin/orders?status=' + encodeURIComponent('待发货'), { token: adminToken })
  check('后台待发货列表包含已付款订单', pendingBefore.data?.list?.some((o) => o.orderNo === no1), pendingBefore.data?.list?.length)

  const shipFail = await call(`/app/orders/${encodeURIComponent(no1)}/ship`, { method: 'PATCH', token: tokenA })
  check('买家不能自己发货', shipFail.status === 403 || shipFail.status === 404 || shipFail.status === 405, shipFail.status)

  const shipped = await call(`/admin/orders/${encodeURIComponent(no1)}/ship`, { method: 'PATCH', token: adminToken })
  check('商家发货成功', shipped.data?.status === '已发货', shipped.data?.status)

  const waitReceive = await call('/app/orders?status=' + encodeURIComponent('待收货'), { token: tokenA })
  check('买家「待收货」筛选命中已发货单', waitReceive.data?.some((o) => o.orderNo === no1), waitReceive.data?.length)

  /* ---------- 确认收货 ---------- */
  const received = await call(`/app/orders/${encodeURIComponent(no1)}/receive`, { method: 'POST', token: tokenA })
  check('确认收货变为已完成', received.data?.status === '已完成', received.data?.status)
  check('收货记录 finishedAt', Boolean(received.data?.finishedAt), received.data?.finishedAt)

  const receiveAgain = await call(`/app/orders/${encodeURIComponent(no1)}/receive`, { method: 'POST', token: tokenA })
  check('重复确认收货被拒', receiveAgain.status === 400, receiveAgain.payload?.message)

  const cancelDone = await call(`/app/orders/${encodeURIComponent(no1)}/cancel`, { method: 'POST', token: tokenA })
  check('已完成订单不能取消', cancelDone.status === 400, cancelDone.payload?.message)

  const doneList = await call('/app/orders?status=' + encodeURIComponent('已完成'), { token: tokenA })
  check('已完成筛选命中该单', doneList.data?.some((o) => o.orderNo === no1), doneList.data?.length)

  /* ---------- 取消订单：库存退回 ---------- */
  const stockBeforeCancel = await skuStock()
  const canceled = await call(`/app/orders/${encodeURIComponent(no2)}/cancel`, { method: 'POST', token: tokenA })
  check('待付款订单可取消', canceled.data?.status === '已取消', canceled.data?.status)
  check('取消记录 canceledAt', Boolean(canceled.data?.canceledAt), canceled.data?.canceledAt)
  const stockAfterCancel = await skuStock()
  check('取消后库存退回 2', stockAfterCancel === stockBeforeCancel + 2, `${stockBeforeCancel} → ${stockAfterCancel}`)

  const cancelAgain = await call(`/app/orders/${encodeURIComponent(no2)}/cancel`, { method: 'POST', token: tokenA })
  check('重复取消被拒', cancelAgain.status === 400, cancelAgain.payload?.message)

  const canceledList = await call('/app/orders?status=' + encodeURIComponent('已取消'), { token: tokenA })
  check('已取消筛选命中该单', canceledList.data?.some((o) => o.orderNo === no2), canceledList.data?.length)

  /* ---------- 再来一单 ---------- */
  const reorder = await call(`/app/orders/${encodeURIComponent(no1)}/reorder`, { method: 'POST', token: tokenA })
  check('再来一单加入购物车', reorder.status === 200 && reorder.data?.count >= 1, reorder.payload?.message)
  const cartNow = await call('/app/cart', { token: tokenA })
  check('购物车出现该商品', cartNow.data?.some((r) => r.productId === 1), cartNow.data?.length)

  const crossReorder = await call(`/app/orders/${encodeURIComponent(no2)}/reorder`, { method: 'POST', token: tokenB })
  check('越权再来一单 404', crossReorder.status === 404, crossReorder.payload?.message)

  /* ---------- 未登录保护 ---------- */
  const anon = await call('/app/orders')
  check('未登录访问我的订单 401', anon.status === 401, anon.status)

  /* ---------- 清理 ---------- */
  await call('/admin/demo/reset', { method: 'POST', token: adminToken })
  const resetList = await call('/admin/orders', { token: adminToken })
  check('清理后订单回到 8 条种子', resetList.data?.total === 8, resetList.data?.total)

  const pass = results.filter((r) => r.ok).length
  console.log(`\n===== 买家订单流转接口测试 ${pass}/${results.length} 通过 =====`)
  for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.extra ? `   ← ${r.extra}` : ''}`)
  process.exit(pass === results.length ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
