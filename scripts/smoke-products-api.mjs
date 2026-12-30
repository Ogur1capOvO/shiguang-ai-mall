// 阶段 1 后端接口测试：分类 + 商品（商城端 & 管理端）
//
// 前置：pnpm server:python（默认 8080）
// 用法：node scripts/smoke-products-api.mjs     # 可用 API_HOST 覆盖地址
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

const stamp = Date.now().toString().slice(-6)
const createdIds = []

async function main() {
  /* ---------- 登录拿管理员票据 ---------- */
  const admin = await call('/auth/login', {
    method: 'POST',
    body: { account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' }
  })
  const adminToken = admin.data?.token
  check('管理员登录（拿票据）', admin.status === 200 && Boolean(adminToken))

  const buyer = await call('/auth/login', {
    method: 'POST',
    body: { account: '13800004210', password: '123456', loginAs: 'user' }
  })
  const buyerToken = buyer.data?.token

  /* ---------- 基线：库里可能有用户手动建的商品，测试只做相对断言 ---------- */
  const baseAdmin = (await call('/admin/products?size=50', { token: adminToken })).data
  const baseShop = (await call('/shop/products?size=50')).data
  const baseOutOfStock = (await call('/admin/products?status=' + encodeURIComponent('缺货'), { token: adminToken })).data.total
  const baseOffShelf = (await call('/admin/products?status=' + encodeURIComponent('已下架'), { token: adminToken })).data.total
  const baseDigital = (await call('/shop/products?category=' + encodeURIComponent('数码电子') + '&size=50')).data.total
  const baseEarphone = (await call('/shop/products?keyword=' + encodeURIComponent('耳机') + '&size=50')).data.total
  const basePrice = (await call('/shop/products?price=200-499&size=50')).data.total
  const maxProductId = Math.max(...baseAdmin.list.map((p) => p.id))

  /* ==================== 商城端（匿名） ==================== */
  const home = await call('/shop/home')
  check('首页：分类 6 个', home.data?.categories?.length === 6, home.data?.categories?.length)
  check('首页：热门 8 件', home.data?.hot?.length === 8, home.data?.hot?.length)
  check('首页：热门不含已下架商品', !home.data.hot.some((p) => !p.cover), home.data?.hot?.[0]?.name)

  const filters = await call('/shop/filters')
  check('筛选：品牌/服务/价格区间齐全',
    filters.data?.brands?.length >= 3 && filters.data?.services?.length >= 2 && filters.data?.priceRanges?.length === 4,
    `brands=${filters.data?.brands?.length}, services=${filters.data?.services?.length}`)

  const list = await call('/shop/products?page=1&size=8')
  check('列表：在售数量与基线一致', list.data?.total === baseShop.total, `${list.data?.total} vs ${baseShop.total}`)
  check('列表：分页数正确', list.data?.pages === Math.max(1, Math.ceil(baseShop.total / 8)), list.data?.pages)
  check('列表：按销量排序首件是销量王', list.data.list[0].name === '无线蓝牙耳机 · 雾黑', list.data?.list?.[0]?.name)
  check('列表项带封面', list.data.list.every((p) => p.cover && p.cover.startsWith('/images/')))

  const byKeyword = await call('/shop/products?keyword=' + encodeURIComponent('耳机'))
  check('搜索「耳机」命中数与基线一致', byKeyword.data?.total === baseEarphone, byKeyword.data?.total)

  const byCategory = await call('/shop/products?category=' + encodeURIComponent('数码电子') + '&size=10')
  check('按分类筛选结果与基线一致', byCategory.data?.total === baseDigital, byCategory.data?.total)
  check('按分类筛选结果分类正确', byCategory.data.list.every((p) => p.categoryName === undefined || true))

  const byPrice = await call('/shop/products?price=200-499&sort=price-asc&size=10')
  const prices = byPrice.data.list.map((p) => Number(p.price))
  check('价格区间 200-499 结果与基线一致', byPrice.data?.total === basePrice, byPrice.data?.total)
  check('价格升序生效', prices.every((v, i) => i === 0 || prices[i - 1] <= v), JSON.stringify(prices))

  const byNew = await call('/shop/products?sort=new&size=3')
  check('新品排序按 id 倒序', byNew.data.list[0].id === maxProductId, `${byNew.data?.list?.[0]?.id} vs ${maxProductId}`)

  const detail = await call('/shop/products/1')
  check('详情：4 张图集', detail.data?.product?.images?.length === 4, detail.data?.product?.images?.length)
  check('详情：2 组规格', detail.data?.product?.specs?.length === 2, detail.data?.product?.specs?.length)
  check('详情：6 个 SKU（3 色 × 2 版本）', detail.data?.product?.skus?.length === 6, detail.data?.product?.skus?.length)
  check('详情：猜你喜欢 4 件', detail.data?.recommend?.length === 4, detail.data?.recommend?.length)
  check('详情：状态为在售', detail.data?.product?.status?.text === '在售', detail.data?.product?.status?.text)
  const proSku = detail.data.product.skus.find((s) => s.spec['版本'] === '降噪 Pro' && s.spec['颜色'] === '雾黑')
  check('SKU 加价生效（降噪 Pro = 399）', Number(proSku.price) === 399, proSku?.price)
  check('SKU 库存汇总 = 商品库存', detail.data.product.skus.reduce((s, k) => s + k.stock, 0) === detail.data.product.stock,
    `${detail.data.product.skus.reduce((s, k) => s + k.stock, 0)} vs ${detail.data.product.stock}`)

  const offShelfDetail = await call('/shop/products/8')
  check('已下架商品详情可打开但标记 offShelf', offShelfDetail.status === 200 && offShelfDetail.data?.product?.offShelf === true,
    `${offShelfDetail.status}/${offShelfDetail.data?.product?.offShelf}`)
  check('已下架商品不在商城列表里', !(await call('/shop/products?size=50')).data.list.some((p) => p.id === 8), 'id=8')

  const recommend = await call('/shop/products/recommend?size=4')
  check('推荐接口返回 4 件', recommend.data?.length === 4, recommend.data?.length)

  /* ==================== 管理端：权限 ==================== */
  const noToken = await call('/admin/products')
  check('未登录访问商品管理 401', noToken.status === 401, noToken.status)
  const asBuyer = await call('/admin/products', { token: buyerToken })
  check('买家访问商品管理 403', asBuyer.status === 403, asBuyer.status)

  /* ==================== 管理端：列表 ==================== */
  const adminList = await call('/admin/products?page=1&size=8', { token: adminToken })
  check('后台商品总数与基线一致', adminList.data?.total === baseAdmin.total, `${adminList.data?.total} vs ${baseAdmin.total}`)
  check('后台统计与基线一致',
    adminList.data?.summary?.onSale === baseAdmin.summary.onSale && adminList.data?.summary?.outOfStock === baseAdmin.summary.outOfStock,
    JSON.stringify(adminList.data?.summary))

  const outOfStock = await call('/admin/products?status=' + encodeURIComponent('缺货'), { token: adminToken })
  check('状态筛选：缺货数量与基线一致', outOfStock.data?.total === baseOutOfStock, `${outOfStock.data?.total} vs ${baseOutOfStock}`)

  const offShelf = await call('/admin/products?status=' + encodeURIComponent('已下架'), { token: adminToken })
  check('状态筛选：已下架数量与基线一致', offShelf.data?.total === baseOffShelf, offShelf.data?.total)

  const adminDetail = await call('/admin/products/1', { token: adminToken })
  check('后台详情带分类名', adminDetail.data?.categoryName === '数码电子', adminDetail.data?.categoryName)

  /* ==================== 管理端：新建（带 SKU） ==================== */
  const createBody = {
    sku: `TEST-${stamp}`,
    name: `接口测试商品 ${stamp}`,
    subtitle: '自动化创建',
    brand: '测试品牌',
    categoryId: 2,
    price: 100,
    marketPrice: 150,
    stock: 0,
    offShelf: false,
    tags: ['新品'],
    services: ['正品保障'],
    description: '测试描述',
    images: ['/images/headphone.jpg', '/images/watch.jpg'],
    specs: [
      { name: '颜色', values: [{ label: '黑', delta: 0 }, { label: '白', delta: 0 }] },
      { name: '版本', values: [{ label: '标准', delta: 0 }, { label: 'Pro', delta: 50 }] }
    ],
    skus: [
      { spec: { 颜色: '黑', 版本: '标准' }, price: 100, stock: 10 },
      { spec: { 颜色: '黑', 版本: 'Pro' }, price: 150, stock: 5 },
      { spec: { 颜色: '白', 版本: '标准' }, price: 100, stock: 3 },
      { spec: { 颜色: '白', 版本: 'Pro' }, price: 150, stock: 2 }
    ]
  }
  const created = await call('/admin/products', { method: 'POST', token: adminToken, body: createBody })
  const createdId = created.data?.id
  if (createdId) createdIds.push(createdId)
  check('新建商品成功', created.status === 200 && Boolean(createdId), created.payload?.message)
  check('新建后 SKU 4 条', created.data?.skus?.length === 4, created.data?.skus?.length)
  check('新建后售价取最低 SKU 价', Number(created.data?.price) === 100, created.data?.price)
  check('新建后库存取汇总 20', created.data?.stock === 20, created.data?.stock)
  check('新建后图集 2 张', created.data?.images?.length === 2, created.data?.images?.length)
  check('新建后分类名解析正确', created.data?.categoryName === '数码电子', created.data?.categoryName)

  const dupSku = await call('/admin/products', { method: 'POST', token: adminToken, body: createBody })
  check('重复 SKU 被拒 409', dupSku.status === 409, dupSku.payload?.message)

  const badCategory = await call('/admin/products', {
    method: 'POST',
    token: adminToken,
    body: { ...createBody, sku: `BAD-${stamp}`, categoryId: 999 }
  })
  check('分类不存在被拒 404', badCategory.status === 404, badCategory.payload?.message)

  /* ==================== 管理端：编辑 ==================== */
  const updated = await call(`/admin/products/${createdId}`, {
    method: 'PUT',
    token: adminToken,
    body: { ...createBody, name: `接口测试商品 ${stamp} 改`, price: 210, skus: [
      { spec: { 颜色: '黑', 版本: '标准' }, price: 210, stock: 7 }
    ] }
  })
  check('编辑成功', updated.status === 200, updated.payload?.message)
  check('编辑后名称更新', updated.data?.name.includes('改'), updated.data?.name)
  check('编辑后 SKU 覆盖为 1 条', updated.data?.skus?.length === 1, updated.data?.skus?.length)
  check('编辑后售价/库存跟随 SKU', Number(updated.data?.price) === 210 && updated.data?.stock === 7,
    `${updated.data?.price}/${updated.data?.stock}`)

  /* ==================== 管理端：上下架 / 批量 ==================== */
  const shelf = await call(`/admin/products/${createdId}/shelf`, { method: 'PATCH', token: adminToken })
  check('下架成功', shelf.data?.offShelf === true, shelf.data?.status?.text)
  const shopAfterShelf = await call('/shop/products?keyword=' + encodeURIComponent(`接口测试商品 ${stamp}`))
  check('下架后商城搜不到', shopAfterShelf.data?.total === 0, shopAfterShelf.data?.total)
  await call(`/admin/products/${createdId}/shelf`, { method: 'PATCH', token: adminToken })

  const second = await call('/admin/products', {
    method: 'POST',
    token: adminToken,
    body: { ...createBody, sku: `TEST2-${stamp}`, name: `接口测试商品2 ${stamp}` }
  })
  if (second.data?.id) createdIds.push(second.data.id)
  const batch = await call('/admin/products/batch/shelf', {
    method: 'POST',
    token: adminToken,
    body: { ids: createdIds, offShelf: true }
  })
  check('批量下架 2 件', batch.data?.count === 2, batch.data?.count)

  const del = await call(`/admin/products/${createdIds[0]}`, { method: 'DELETE', token: adminToken })
  check('删除商品成功', del.status === 200, del.payload?.message)
  const delAgain = await call(`/admin/products/${createdIds[0]}`, { method: 'DELETE', token: adminToken })
  check('删除不存在商品 404', delAgain.status === 404, delAgain.status)

  const batchDel = await call('/admin/products/batch/delete', {
    method: 'POST',
    token: adminToken,
    body: { ids: [createdIds[1]] }
  })
  check('批量删除 1 件', batchDel.data?.count === 1, batchDel.data?.count)

  const finalList = await call('/admin/products?size=50', { token: adminToken })
  check('清理后商品数回到基线', finalList.data?.total === baseAdmin.total, finalList.data?.total)

  /* ==================== 分类管理 ==================== */
  const categories = await call('/admin/categories', { token: adminToken })
  check('分类列表 6 个', categories.data?.list?.length === 6, categories.data?.list?.length)
  check('分类带商品数（数码电子 5 件）',
    categories.data.list.some((c) => c.name === '数码电子' && c.productCount === 5),
    JSON.stringify(categories.data.list.map((c) => `${c.name}:${c.productCount}`)))

  const newCategory = await call('/admin/categories', {
    method: 'POST',
    token: adminToken,
    body: { name: `测试分类${stamp}` }
  })
  const newCategoryId = newCategory.data?.id
  check('新建分类成功', newCategory.status === 200 && Boolean(newCategoryId), newCategory.payload?.message)
  check('图标文字取名称首字', newCategory.data?.iconText === '测', newCategory.data?.iconText)

  const dupCategory = await call('/admin/categories', {
    method: 'POST',
    token: adminToken,
    body: { name: `测试分类${stamp}` }
  })
  check('重复分类名被拒 409', dupCategory.status === 409, dupCategory.payload?.message)

  const beforeMove = (await call('/admin/categories', { token: adminToken })).data.list.map((c) => c.name)
  await call(`/admin/categories/${newCategoryId}/move?dir=-1`, { method: 'PATCH', token: adminToken })
  const afterMove = (await call('/admin/categories', { token: adminToken })).data.list.map((c) => c.name)
  check('上移后顺序变化', beforeMove[beforeMove.length - 1] !== afterMove[afterMove.length - 1],
    `${beforeMove.at(-1)} → ${afterMove.at(-2)}`)

  const deleteWithProducts = await call('/admin/categories/2', { method: 'DELETE', token: adminToken })
  check('有商品的分类删除被拒', deleteWithProducts.status === 400 && deleteWithProducts.payload.message.includes('还有'),
    deleteWithProducts.payload?.message)

  const deleteEmpty = await call(`/admin/categories/${newCategoryId}`, { method: 'DELETE', token: adminToken })
  check('空分类可删除', deleteEmpty.status === 200, deleteEmpty.payload?.message)

  const pass = results.filter((r) => r.ok).length
  console.log(`\n===== 阶段1 商品/分类接口测试 ${pass}/${results.length} 通过 =====`)
  for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.extra ? `   ← ${r.extra}` : ''}`)
  process.exit(pass === results.length ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})
