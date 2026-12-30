// 登录模块后端接口测试（纯 Node，直接打 http://127.0.0.1:8080/api）
//
// 用法：
//   1) pnpm server:python
//   2) node scripts/smoke-auth-api.mjs
//
// 覆盖：登录（管理员/买家/角色校验/密码错/账号不存在）、注册、/me 鉴权、
//       账号列表权限、管理员建号、删除账号（含不能删自己）、停用后无法登录
const HOST = process.env.API_HOST || 'http://127.0.0.1:8080'

const results = []
const check = (name, ok, extra = '') => results.push({ name, ok: Boolean(ok), extra: extra === undefined ? '' : String(extra) })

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
  return { status: res.status, payload }
}

const stamp = Date.now().toString().slice(-6)
const newUserAccount = `buyer${stamp}@test.com`
const newAdminAccount = `admin${stamp}@test.com`

async function main() {
  /* ---------- 健康检查 ---------- */
  const health = await call('/health')
  check('健康检查可用', health.status === 200 && health.payload?.data?.service === 'shiguang-mall-python', health.payload?.data?.service)

  /* ---------- 管理员登录 ---------- */
  const adminLogin = await call('/auth/login', {
    method: 'POST',
    body: { account: 'admin@shiguang.com', password: 'admin123', loginAs: 'admin' }
  })
  const adminToken = adminLogin.payload?.data?.token
  // 清掉登录失败计数，避免多次跑测试把管理员账号锁住
  await call('/admin/demo/reset', { method: 'POST', token: adminToken })
  check('管理员登录成功', adminLogin.status === 200 && Boolean(adminToken), adminLogin.payload?.message)
  check('返回角色为 admin', adminLogin.payload?.data?.user?.role === 'admin', adminLogin.payload?.data?.user?.role)
  check('响应不含密码字段', !JSON.stringify(adminLogin.payload).includes('password'), '')
  check('返回票据有效期', adminLogin.payload?.data?.expiresIn > 0, adminLogin.payload?.data?.expiresIn)

  /* ---------- 买家登录 & 角色校验 ---------- */
  const userLogin = await call('/auth/login', {
    method: 'POST',
    body: { account: '13800004210', password: '123456', loginAs: 'user' }
  })
  const userToken = userLogin.payload?.data?.token
  check('买家登录成功', userLogin.status === 200 && Boolean(userToken), userLogin.payload?.message)

  const userAsAdmin = await call('/auth/login', {
    method: 'POST',
    body: { account: '13800004210', password: '123456', loginAs: 'admin' }
  })
  check('买家账号走后台登录被拒', userAsAdmin.status === 403 && userAsAdmin.payload.message.includes('不是管理员'), userAsAdmin.payload?.message)

  const adminAsUser = await call('/auth/login', {
    method: 'POST',
    body: { account: 'admin@shiguang.com', password: 'admin123', loginAs: 'user' }
  })
  check('管理员账号走买家登录被拒', adminAsUser.status === 403 && adminAsUser.payload.message.includes('不是买家'), adminAsUser.payload?.message)

  const wrongPwd = await call('/auth/login', {
    method: 'POST',
    body: { account: 'admin@shiguang.com', password: 'nope' }
  })
  check('密码错误被拒', wrongPwd.status === 400 && wrongPwd.payload.message.includes('账号或密码不正确'), wrongPwd.payload?.message)

  const noAccount = await call('/auth/login', { method: 'POST', body: { account: 'ghost@test.com', password: '123456' } })
  check('账号不存在被拒', noAccount.status === 400 && noAccount.payload.message.includes('账号或密码不正确'), noAccount.payload?.message)

  /* ---------- /me 鉴权 ---------- */
  const me = await call('/auth/me', { token: adminToken })
  check('/me 返回当前账号', me.status === 200 && me.payload?.data?.account === 'admin@shiguang.com', me.payload?.data?.account)
  const meNoToken = await call('/auth/me')
  check('无票据访问 /me 返回 401', meNoToken.status === 401, meNoToken.status)
  const meBadToken = await call('/auth/me', { token: 'tampered.token' })
  check('伪造票据返回 401', meBadToken.status === 401, meBadToken.status)

  /* ---------- 账号列表权限 ---------- */
  const listNoToken = await call('/admin/accounts')
  check('无票据查账号列表 401', listNoToken.status === 401, listNoToken.status)
  const listAsUser = await call('/admin/accounts', { token: userToken })
  check('买家查账号列表 403', listAsUser.status === 403, listAsUser.status)
  const listAsAdmin = await call('/admin/accounts', { token: adminToken })
  check('管理员可查账号列表', listAsAdmin.status === 200 && Array.isArray(listAsAdmin.payload.data.list), listAsAdmin.payload?.data?.total)
  check('列表带分页与统计', listAsAdmin.payload?.data?.pages >= 1 && listAsAdmin.payload?.data?.summary?.total >= 2, JSON.stringify(listAsAdmin.payload?.data?.summary))

  /* ---------- 买家自助注册 ---------- */
  const reg = await call('/auth/register', {
    method: 'POST',
    body: { account: newUserAccount, password: 'buyer123456', name: '注册测试买家' }
  })
  check('买家注册成功并直接返回票据', reg.status === 200 && Boolean(reg.payload?.data?.token), reg.payload?.message)
  check('注册账号角色为 user', reg.payload?.data?.user?.role === 'user', reg.payload?.data?.user?.role)

  const regDup = await call('/auth/register', {
    method: 'POST',
    body: { account: newUserAccount, password: 'buyer123456', name: '重复注册' }
  })
  check('重复注册被拒 409', regDup.status === 409, regDup.payload?.message)

  const regWeak = await call('/auth/register', { method: 'POST', body: { account: `weak${stamp}@test.com`, password: '123' } })
  check('弱密码被拒', regWeak.status === 400 && regWeak.payload.message.includes('6 位'), regWeak.payload?.message)

  const regLogin = await call('/auth/login', {
    method: 'POST',
    body: { account: newUserAccount, password: 'buyer123456', loginAs: 'user' }
  })
  check('新注册账号可登录', regLogin.status === 200, regLogin.payload?.message)

  /* ---------- 管理员建号（含建管理员） ---------- */
  const created = await call('/admin/accounts', {
    method: 'POST',
    token: adminToken,
    body: { account: newAdminAccount, password: 'admin123456', name: '新建管理员', role: 'admin' }
  })
  const createdId = created.payload?.data?.id
  check('管理员新建管理员账号成功', created.status === 200 && created.payload?.data?.role === 'admin', created.payload?.message)

  const createdDup = await call('/admin/accounts', {
    method: 'POST',
    token: adminToken,
    body: { account: newAdminAccount, password: 'admin123456', name: '重复', role: 'user' }
  })
  check('重复账号新建被拒 409', createdDup.status === 409, createdDup.payload?.message)

  const createdBadRole = await call('/admin/accounts', {
    method: 'POST',
    token: adminToken,
    body: { account: `x${stamp}@test.com`, password: 'admin123456', name: '角色缺失', role: 'boss' }
  })
  check('非法角色被拒', createdBadRole.status === 400, createdBadRole.payload?.message)

  const adminNewLogin = await call('/auth/login', {
    method: 'POST',
    body: { account: newAdminAccount, password: 'admin123456', loginAs: 'admin' }
  })
  check('新建的管理员能登录后台', adminNewLogin.status === 200, adminNewLogin.payload?.message)
  const newAdminToken = adminNewLogin.payload?.data?.token

  /* ---------- 搜索 & 角色筛选 ---------- */
  const search = await call(`/admin/accounts?keyword=${encodeURIComponent(newAdminAccount)}`, { token: adminToken })
  check('按账号搜索命中 1 条', search.payload?.data?.total === 1, search.payload?.data?.total)
  const filtered = await call('/admin/accounts?role=admin', { token: adminToken })
  check('按角色筛选只返回管理员', filtered.payload?.data.list.every((a) => a.role === 'admin'), filtered.payload?.data?.total)

  /* ---------- 删除账号 ---------- */
  const delSelf = await call('/admin/accounts/1', { method: 'DELETE', token: adminToken })
  check('不能删除当前登录的账号', delSelf.status === 400 && delSelf.payload.message.includes('当前登录'), delSelf.payload?.message)

  const delOther = await call(`/admin/accounts/${createdId}`, { method: 'DELETE', token: adminToken })
  check('管理员可删除其它账号', delOther.status === 200, delOther.payload?.message)

  const delAgain = await call('/admin/accounts/999999', { method: 'DELETE', token: adminToken })
  check('删除不存在的账号 404', delAgain.status === 404, delAgain.status)

  const loginDeleted = await call('/auth/login', {
    method: 'POST',
    body: { account: newAdminAccount, password: 'admin123456', loginAs: 'admin' }
  })
  check('被删除账号无法登录', loginDeleted.status === 400, loginDeleted.payload?.message)

  /* ---------- 停用账号 ---------- */
  const regId = reg.payload?.data?.user?.id
  const disableSelf = await call('/admin/accounts/1/status', {
    method: 'PATCH',
    body: { status: '已禁用' },
    token: adminToken
  })
  check('不能停用当前登录的账号', disableSelf.status === 400, disableSelf.payload?.message)

  const disableAsUser = await call(`/admin/accounts/${regId}/status`, {
    method: 'PATCH',
    body: { status: '已禁用' },
    token: reg.payload?.data?.token
  })
  check('买家无权停用账号（403）', disableAsUser.status === 403, disableAsUser.payload?.message)

  const disable = await call(`/admin/accounts/${regId}/status`, {
    method: 'PATCH',
    body: { status: '已禁用' },
    token: adminToken
  })
  check('管理员可停用账号', disable.status === 200 && disable.payload?.data?.status === '已禁用', disable.payload?.message)

  const loginDisabled = await call('/auth/login', {
    method: 'POST',
    body: { account: newUserAccount, password: 'buyer123456', loginAs: 'user' }
  })
  check('停用后无法登录', loginDisabled.status === 403 && loginDisabled.payload.message.includes('禁用'), loginDisabled.payload?.message)

  const meDisabled = await call('/auth/me', { token: reg.payload?.data?.token })
  check('停用后旧票据失效', meDisabled.status === 401, meDisabled.status)

  /* ---------- 清理 ---------- */
  await call(`/admin/accounts/${regId}`, { method: 'DELETE', token: adminToken })
  const afterCleanup = await call(`/admin/accounts?keyword=${encodeURIComponent(newUserAccount)}`, { token: adminToken })
  check('测试账号已清理', afterCleanup.payload?.data?.total === 0, afterCleanup.payload?.data?.total)

  const pass = results.filter((r) => r.ok).length
  console.log(`\n===== 登录后端接口测试 ${pass}/${results.length} 通过 =====`)
  for (const r of results) console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${r.name}${r.extra ? `   ← ${r.extra}` : ''}`)
  process.exit(pass === results.length ? 0 : 1)
}

main().catch((e) => {
  console.error('测试脚本异常:', e)
  process.exit(2)
})


