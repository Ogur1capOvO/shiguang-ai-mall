/**
 * 统一 HTTP 层（真实后端）
 *  - 开发环境走 Vite 代理，默认 /api → http://127.0.0.1:8080
 *  - 统一解包 { code, message, data }；code !== 0 一律抛 ApiError
 *  - 网络不通时给出可操作的提示（后端没启动）
 */
const BASE = '/api'

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function request(path, { method = 'GET', body, token, query } = {}) {
  const url = new URL(BASE + path, window.location.origin)
  if (query) {
    Object.entries(query).forEach(([key, value]) => {
      if (value !== '' && value !== undefined && value !== null) url.searchParams.set(key, String(value))
    })
  }

  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let res
  try {
    res = await fetch(url, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    })
  } catch {
    throw new ApiError('无法连接服务器，请先执行 pnpm server:python', 0)
  }

  let payload = null
  try {
    payload = await res.json()
  } catch {
    payload = null
  }

  if (!res.ok || (payload && payload.code !== 0)) {
    throw new ApiError(payload?.message || `请求失败（HTTP ${res.status}）`, res.status)
  }
  return payload?.data ?? null
}

/** 文件上传（multipart/form-data） */
export async function uploadFile(path, token, file) {
  const form = new FormData()
  form.append('file', file)

  let res
  try {
    res = await fetch(BASE + path, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form
    })
  } catch {
    throw new ApiError('无法连接服务器，请先执行 pnpm server:python', 0)
  }

  let payload = null
  try {
    payload = await res.json()
  } catch {
    payload = null
  }
  if (!res.ok || (payload && payload.code !== 0)) {
    throw new ApiError(payload?.message || `上传失败（HTTP ${res.status}）`, res.status)
  }
  return payload?.data ?? null
}
