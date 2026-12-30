/**
 * 登录相关接口（真实后端 /api/auth/*）
 *
 * 管理与买家拆成两个入口：/admin/login 与 /user/login，
 * 服务端各自强制角色，避免同一个接口换个参数就能进后台。
 */
import { request } from './http'

/** 后台管理员登录 */
export function adminLogin(payload) {
  return request('/auth/admin/login', { method: 'POST', body: payload })
}

/** 商城买家登录 */
export function userLogin(payload) {
  return request('/auth/user/login', { method: 'POST', body: payload })
}

/** 兼容入口（角色由 loginAs 决定） */
export function login(payload) {
  return request('/auth/login', { method: 'POST', body: payload })
}

/** 买家自助注册（新建买家账号，注册成功直接返回登录票据） */
export function register(payload) {
  return request('/auth/register', { method: 'POST', body: payload })
}

/** 校验票据并拿最新的账号信息 */
export function me(token) {
  return request('/auth/me', { token })
}
