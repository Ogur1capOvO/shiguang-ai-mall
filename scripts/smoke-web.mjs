// 用户端全链路冒烟测试（纯 Node + CDP，无测试框架依赖）
//
// 用法：
//   1) npm run dev（默认 http://localhost:5273）
//   2) chrome --headless=new --remote-debugging-port=9222 --user-data-dir=%TEMP%\sg-chrome about:blank
//   3) node scripts/smoke-web.mjs
//
// 覆盖：首页渲染 → 菜单/搜索 → 筛选/排序/分页 → 详情规格与加购 → 购物车计算与勾选
//       → 个人中心登录守卫/登录弹窗/退出 → 布局尺寸与设计稿一致性 → 控制台零报错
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

  /* 页面内小工具：按选择器点、按选择器取文本、输入框赋值 */
  const helpers = `
    window.__t = {
      q: (s) => document.querySelector(s),
      all: (s) => [...document.querySelectorAll(s)],
      text: (s) => (document.querySelector(s)?.textContent || '').trim(),
      texts: (s) => [...document.querySelectorAll(s)].map(e => e.textContent.trim()),
      click: (s, i = 0) => { const el = document.querySelectorAll(s)[i]; if (!el) throw new Error('missing ' + s); el.click(); return true },
      clickText: (s, t) => { const el = [...document.querySelectorAll(s)].find(e => e.textContent.trim().replace(/\\s+/g,'').includes(t)); if (!el) throw new Error('missing text ' + t + ' in ' + s); el.click(); return true },
      fill: (s, v) => { const el = document.querySelector(s); const set = Object.getOwnPropertyDescriptor(el instanceof HTMLInputElement ? HTMLInputElement.prototype : HTMLTextAreaElement.prototype, 'value').set; set.call(el, v); el.dispatchEvent(new Event('input', { bubbles: true })); return el.value },
      enter: (s) => { const el = document.querySelector(s); el.dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter', keyCode: 13, bubbles: true })); return true },
      url: () => location.pathname + location.search
    };
  `

  await send('Runtime.enable')
  await send('Page.enable')

  // 清空登录态与购物车，并把演示订单/购物车重置成基线（数据库会持久化，重复跑要自清洁）
  await go('/')
  await js(`(async () => {
    localStorage.clear();
    sessionStorage.clear();
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' })
    });
    const payload = await res.json();
    await fetch('/api/admin/demo/reset', {
      method: 'POST',
      headers: { Authorization: 'Bearer ' + payload.data.token }
    });
    return true;
  })()`)
  await go('/')
  await js(helpers)

  /* ==================== 1. 首页 ==================== */
  check('首页标题', (await js('document.title')) === '首页 · 拾光市集', await js('document.title'))
  check('顶部 Logo', (await js('__t.text(".web-logo")')) === '拾光市集')
  check('顶部菜单 6 项', (await js('__t.all(".web-menu a").length')) === 6, await js('__t.all(".web-menu a").length'))
  check('促销条存在', (await js('!!__t.q(".web-promo")')))
  check('Hero 主标题含满减', /满\s*300\s*减\s*50/.test(await js('__t.text(".web-hero h2")')), await js('__t.text(".web-hero h2")'))

  // ---- 轮播 ----
  check('轮播 3 张', (await js('__t.all(".hero-slide").length')) === 3, await js('__t.all(".hero-slide").length'))
  check('轮播圆点 3 个', (await js('__t.all(".hero-dots i").length')) === 3, await js('__t.all(".hero-dots i").length'))
  check('默认第 1 张高亮', (await js('__t.all(".hero-slide")[0].classList.contains("active")')))
  await js('__t.click(".hero-arrow.next")')
  await sleep(400)
  check('点下一张切换成功', (await js('__t.all(".hero-slide")[1].classList.contains("active")')))
  await js('__t.click(".hero-arrow.prev")')
  await sleep(400)
  check('点上一张切回第 1 张', (await js('__t.all(".hero-slide")[0].classList.contains("active")')))

  // ---- 分类 / 区块 ----
  check('分类入口 6 个', (await js('__t.all(".cat-row .cat").length')) === 6, await js('__t.all(".cat-row .cat").length'))
  check('限时特惠 4 件', (await js('__t.all(".sec-deals .gcard").length')) === 4, await js('__t.all(".sec-deals .gcard").length'))
  check('限时特惠有倒计时', /\d{2}:\d{2}:\d{2}/.test(await js('__t.text(".deal-clock")')), await js('__t.text(".deal-clock")'))
  check('新品首发 4 件', (await js('__t.all(".sec-fresh .gcard").length')) === 4, await js('__t.all(".sec-fresh .gcard").length'))
  check('热门推荐 8 件', (await js('__t.all(".sec-hot .gcard").length')) === 8, await js('__t.all(".sec-hot .gcard").length'))
  const couponCount = await js(`fetch('/api/shop/coupons').then(r => r.json()).then(d => d.data.length)`)
  check('优惠券区数量与后端一致', (await js('__t.all(".sec-coupons .coupon-card").length')) === couponCount,
    `${await js('__t.all(".sec-coupons .coupon-card").length')} vs ${couponCount}`)
  check('优惠券展示金额', (await js('__t.text(".cp-amt")')).includes('¥'), await js('__t.text(".cp-amt")'))

  // ---- 为你推荐：换一批 ----
  const recBefore = await js('__t.all(".sec-recommend .gcard").map(a => a.getAttribute("href"))')
  await js('__t.click(".shuffle-btn")')
  await sleep(1500)
  const recAfter = await js('__t.all(".sec-recommend .gcard").map(a => a.getAttribute("href"))')
  check('换一批后有商品', recAfter.length > 0, recAfter.length)
  check('换一批内容变化', JSON.stringify(recBefore) !== JSON.stringify(recAfter), `${recBefore.slice(0, 3)} → ${recAfter.slice(0, 3)}`)
  check('购物车徽标为空车时不显示', (await js('__t.all(".web-actions .cart em").length')) === 0, await js('__t.all(".web-actions .cart em").length'))
  check('页脚存在', (await js('!!__t.q(".web-foot")')))
  check('未登录显示「登录」', (await js('__t.text(".web-actions .login")')) === '登录')

  /* ==================== 2. 菜单 → 分类筛选 ==================== */
  await js('__t.clickText(".web-menu a", "数码")')
  await sleep(900)
  check('菜单跳到分类列表', (await js('__t.url()')) === '/products?category=%E6%95%B0%E7%A0%81%E7%94%B5%E5%AD%90', await js('__t.url()'))
  const digitalCount = await js(`fetch('/api/shop/products?category=' + encodeURIComponent('数码电子') + '&size=50').then(r => r.json()).then(d => d.data.total)`)
  check('分类命中数与后端一致', Number(await js('__t.text(".lt-note b")')) === digitalCount, `${await js('__t.text(".lt-note b")')} vs ${digitalCount}`)
  check('左侧分类高亮', (await js('__t.text(".wf-group a.on")')) === '数码电子', await js('__t.text(".wf-group a.on")'))
  check('面包屑显示分类', (await js('__t.text(".crumb b")')) === '数码电子')

  /* ==================== 3. 搜索 ==================== */
  await js('__t.fill(".web-search input", "耳机")')
  await js('__t.enter(".web-search input")')
  await sleep(900)
  check('搜索进入列表页', (await js('__t.url()')).includes('keyword=') && (await js('location.pathname')) === '/products', await js('__t.url()'))
  check('搜索结果 3 件', (await js('__t.text(".lt-note b")')) === '3', await js('__t.text(".lt-note b")'))
  check('面包屑显示关键词', (await js('__t.text(".crumb b")')).includes('耳机'), await js('__t.text(".crumb b")'))

  /* ==================== 4. 筛选 + 排序 + 分页 ==================== */
  await go('/products')
  await js(helpers)
  const onSaleTotal = await js(`fetch('/api/shop/products?size=1').then(r => r.json()).then(d => d.data.total)`)
  check('在售商品数与后端一致', Number(await js('__t.text(".lt-note b")')) === onSaleTotal, `${await js('__t.text(".lt-note b")')} vs ${onSaleTotal}`)
  check('分页数正确', (await js('__t.text(".pagination span")')).includes(`/${Math.max(1, Math.ceil(onSaleTotal / 8))} 页`), await js('__t.text(".pagination span")'))

  await js('__t.clickText(".wf-group a", "¥200-¥499")')
  await sleep(800)
  check('价格区间写进 URL', (await js('__t.url()')).includes('price=200-499'), await js('__t.url()'))
  const priceCount = Number(await js('__t.text(".lt-note b")'))
  const priceTotal = await js(`fetch('/api/shop/products?price=200-499&size=1').then(r => r.json()).then(d => d.data.total)`)
  check('价格筛选结果与后端一致', priceCount === priceTotal, `${priceCount} vs ${priceTotal}`)
  check('价格筛选高亮', (await js('__t.text(".web-filter .wf-group:nth-child(2) a.on")')) === '¥200 - ¥499', await js('__t.text(".web-filter .wf-group:nth-child(2) a.on")'))

  await js('__t.clickText(".lt-tabs a", "价格")')
  await sleep(700)
  check('价格升序写进 URL', (await js('__t.url()')).includes('sort=price-asc'), await js('__t.url()'))
  const ascPrices = await js('__t.all(".g-price").map(e => Number(e.textContent.replace(/[^0-9.]/g,"").slice(0,3)))')
  check('价格升序排列正确', ascPrices.every((v, i) => i === 0 || ascPrices[i - 1] <= v), JSON.stringify(ascPrices))

  await js('__t.clickText(".lt-tabs a", "价格")')
  await sleep(700)
  check('再点切降序', (await js('__t.url()')).includes('sort=price-desc'), await js('__t.url()'))
  const descPrices = await js('__t.all(".g-price").map(e => Number(e.textContent.replace(/[^0-9.]/g,"").slice(0,3)))')
  check('价格降序排列正确', descPrices.every((v, i) => i === 0 || descPrices[i - 1] >= v), JSON.stringify(descPrices))

  await go('/products')
  await js(helpers)
  await js('__t.clickText(".pg-btns button", "2")')
  await sleep(800)
  check('翻到第 2 页', (await js('__t.url()')).includes('page=2'), await js('__t.url()'))
  check('第 2 页第 1 页标记', (await js('__t.text(".pg-btns button.on")')) === '2', await js('__t.text(".pg-btns button.on")'))

  await js('__t.clickText(".lt-tabs a", "新品")')
  await sleep(800)
  const ids = await js('__t.all(".gcard").map(a => a.getAttribute("href"))')
  const maxId = await js("fetch('/api/shop/products?size=50').then(r => r.json()).then(d => Math.max(...d.data.list.map(p => p.id)))")
  check('新品排序按 id 倒序', ids[0] === '/product/' + maxId, `${ids[0]} vs /product/${maxId}`)

  /* ==================== 5. 详情页 ==================== */
  await go('/product/1')
  await js(helpers)
  check('详情标题正确', (await js('__t.text(".detail-info h1")')) === '无线蓝牙耳机 · 雾黑', await js('__t.text(".detail-info h1")'))
  check('详情价 ¥299', (await js('__t.text(".di-price b")')).replace(/\s/g, '') === '¥299', await js('__t.text(".di-price b")'))
  check('缩略图 4 张', (await js('__t.all(".dg-thumbs span").length')) === 4, await js('__t.all(".dg-thumbs span").length'))
  check('规格组 2 组', (await js('__t.all(".detail-info .di-row").length')) >= 3, await js('__t.all(".detail-info .di-row").length'))
  check('猜你喜欢 4 个', (await js('__t.all(".rec-block .gcard").length')) === 4, await js('__t.all(".rec-block .gcard").length'))

  await js('__t.clickText(".chips i", "降噪Pro")')
  await sleep(300)
  check('选规格后价格 +100', (await js('__t.text(".di-price b")')).replace(/\s/g, '') === '¥399', await js('__t.text(".di-price b")'))
  check('规格高亮跟随', (await js('__t.text(".chips i.on + i, .chips .on")')) !== '', await js('__t.text(".chips .on")'))

  await js('__t.click(".stepper button", 1)')
  await sleep(250)
  check('数量步进到 2', (await js('__t.text(".stepper b")')) === '2', await js('__t.text(".stepper b")'))

  await js('__t.clickText(".dg-thumbs span", "")')
  await js('__t.click(".dg-thumbs span", 2)')
  await sleep(200)
  check('缩略图切换高亮', (await js('__t.all(".dg-thumbs span")[2].classList.contains("on")')))

  await js('__t.click(".add-cart")')
  await sleep(500)
  check('加购提示弹出', (await js('__t.all(".toast").length')) >= 1, await js('__t.all(".toast").length'))
  check('加购后徽标 = 2', (await js('__t.text(".web-actions .cart em")')) === '2', await js('__t.text(".web-actions .cart em")'))

  await js('__t.click(".di-fav")')
  await sleep(300)
  check('收藏切换', (await js('__t.text(".di-fav")')) === '已收藏', await js('__t.text(".di-fav")'))

  /* ==================== 6. 购物车（游客本地车，前面已从详情页加购 2 件） ==================== */
  await go('/cart')
  await js(helpers)
  check('购物车 1 行（详情页加购）', (await js('__t.all(".cs-row").length')) === 1, await js('__t.all(".cs-row").length'))
  check('已选 2 件', (await js('__t.text(".cs-total b")')) === '2', await js('__t.text(".cs-total b")'))
  const payable = await js('__t.text(".cs-total .amt")')
  check('合计已扣优惠（798-100=698）', payable.replace(/,/g, '') === '698', payable)
  check('显示已优惠且标明券', (await js('__t.text(".cs-total .sub")')).includes('满 500 减 100'), await js('__t.text(".cs-total .sub")'))
  check('优惠券条来自服务端', (await js('__t.text(".cart-coupon")')).includes('满 300 减 50'), await js('__t.text(".cart-coupon")'))

  // 全选取消 → 已选 0
  await js('__t.click(".cs-head .dcheck")')
  await sleep(400)
  check('取消全选后已选 0', (await js('__t.text(".cs-total b")')) === '0', await js('__t.text(".cs-total b")'))
  check('取消全选后应付 0', (await js('__t.text(".cs-total .amt")')).replace(/,/g, '') === '0', await js('__t.text(".cs-total .amt")'))

  await js('__t.click(".cs-head .dcheck")')
  await sleep(400)
  check('重新全选恢复 2 件', (await js('__t.text(".cs-total b")')) === '2', await js('__t.text(".cs-total b")'))

  // 第一行数量 +1
  const beforeQty = await js('__t.text(".cs-row .stepper b")')
  await js('__t.click(".cs-row .stepper button", 1)')
  await sleep(350)
  const afterQty = await js('__t.text(".cs-row .stepper b")')
  check('行内数量 +1 生效', Number(afterQty) === Number(beforeQty) + 1, `${beforeQty} → ${afterQty}`)
  const unitPrice = Number((await js('__t.text(".cs-row .cs-price b")')).replace(/[^0-9]/g, ''))
  check('小计随数量变化', (await js('__t.text(".cs-row .cs-subtotal b")')).replace(/[^0-9]/g, '') === String(unitPrice * Number(afterQty)), `${unitPrice} × ${afterQty} = ${await js('__t.text(".cs-row .cs-subtotal b")')}`)

  // 未登录去结算 → 弹登录框
  await js('__t.clickText(".cart-settle button", "去结算")')
  await sleep(500)
  check('未登录结算弹登录框', (await js('!!__t.q(".modal-card")')))

  /* ==================== 7. 个人中心（登录守卫 → 登录） ==================== */
  await go('/mine')
  await js(helpers)
  check('未登录被挡在个人中心外', (await js('location.pathname')) === '/', await js('location.pathname'))
  check('守卫自动弹登录框', (await js('!!__t.q(".modal-card")')))

  await js('__t.fill(".modal-card input", "123")')
  await js('__t.click(".modal-card button[type=submit]")')
  await sleep(600)
  check('手机号不合法时提示', (await js('__t.text(".modal-err")')).includes('手机号'), await js('__t.text(".modal-err")'))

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
  await sleep(1200)
  check('登录成功停留在原意图页', (await js('location.pathname')) === '/mine', await js('location.pathname'))
  check('个人中心显示用户名', (await js('__t.text(".mu-info b")')) === '林小满', await js('__t.text(".mu-info b")'))
  check('数据概览 5 项', (await js('__t.all(".mu-meta div").length')) === 5, await js('__t.all(".mu-meta div").length'))
  check('订单状态入口 5 个', (await js('__t.all(".os-grid a").length')) === 5, await js('__t.all(".os-grid a").length'))
  check('订单列表 3 行', (await js('__t.all(".ol-row").length')) === 3, await js('__t.all(".ol-row").length'))
  check('服务入口 6 个', (await js('__t.all(".ms-grid a").length')) === 6, await js('__t.all(".ms-grid a").length'))
  check('顶栏显示登录用户名', (await js('__t.text(".web-actions .user-name")')).includes('林小满'), await js('__t.text(".web-actions .user-name")'))

  /* ==================== 8. 布局与设计稿一致性 ==================== */
  await go('/')
  await js(helpers)
  const layout = await js(`(() => {
    const box = (s) => { const el = document.querySelector(s); if (!el) return null; const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return { w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.x), bg: cs.backgroundColor, bgImg: cs.backgroundImage, font: cs.fontFamily, size: cs.fontSize, radius: cs.borderRadius, pad: cs.padding } };
    const cards = [...document.querySelectorAll('.sec-hot .gcard')].map(e => Math.round(e.getBoundingClientRect().width));
    const grid = document.querySelector('.web-grid');
    return {
      vw: innerWidth,
      top: box('.web-top'), logo: box('.web-logo'), hero: box('.web-hero'),
      footer: box('.web-foot'), firstCard: box('.gcard'), cards,
      promo: box('.web-promo'), badge: box('.web-actions .cart em'),
      cols: getComputedStyle(grid).gridTemplateColumns.split(' ').length,
      mainPad: getComputedStyle(document.querySelector('.web-main')).paddingLeft
    }
  })()`)
  check('顶栏内边距 14/40', layout.top.pad === '14px 40px', layout.top.pad)
  check('顶栏高度合理（<80）', layout.top.h > 50 && layout.top.h < 80, layout.top.h)
  check('Logo 24px 衬线', layout.logo.size === '24px' && /Noto Serif SC/.test(layout.logo.font), `${layout.logo.size} / ${layout.logo.font}`)
  check('Hero 高度 210', layout.hero.h === 210, layout.hero.h)
  check('Hero 橙色渐变', layout.hero.bgImg.includes('linear-gradient'), layout.hero.bgImg.slice(0, 34))
  check('促销条品牌橙', layout.promo.bg === 'rgb(255, 90, 45)', layout.promo.bg)
  check('页脚深色底', layout.footer.bg === 'rgb(42, 46, 51)', layout.footer.bg)
  check('商品网格 4 列', layout.cols === 4 && layout.cards.length === 8, `cols=${layout.cols}, cards=${layout.cards.length}`)
  check('内容区左右 40px 内边距', layout.mainPad === '40px', layout.mainPad)
  check('商品卡圆角 14', layout.firstCard.radius === '14px', layout.firstCard.radius)
  check('商品卡角标配色正确', ['rgb(255, 90, 45)', 'rgb(122, 90, 248)'].includes(await js('getComputedStyle(__t.q(".sec-hot .g-tag")).backgroundColor')), await js('getComputedStyle(__t.q(".sec-hot .g-tag")).backgroundColor'))

  /* 控制台错误 */
  const pass = checks.filter((c) => c.ok).length
  console.log(`\n===== 用户端冒烟测试 ${pass}/${checks.length} 通过 =====`)
  for (const c of checks) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.extra ? `   ← ${c.extra}` : ''}`)
  console.log(consoleErrors.length ? `\n控制台错误 ${consoleErrors.length} 条：\n` + consoleErrors.map((e) => '  ! ' + e).join('\n') : '\n控制台错误：无')

  ws.close()
  process.exit(pass === checks.length && consoleErrors.length === 0 ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})

