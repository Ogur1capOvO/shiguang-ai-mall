/**
 * 账号管理接口（超级管理员，真实后端 /api/admin/accounts）
 */
import { request } from './http'

export function listAccounts(token, params = {}) {
  return request('/admin/accounts', { token, query: params })
}

export function createAccount(token, payload) {
  return request('/admin/accounts', { method: 'POST', token, body: payload })
}

export function deleteAccount(token, id) {
  return request(`/admin/accounts/${id}`, { method: 'DELETE', token })
}

export function setAccountStatus(token, id, status) {
  return request(`/admin/accounts/${id}/status`, { method: 'PATCH', token, body: { status } })
}

export function setAccountRole(token, id, role) {
  return request(`/admin/accounts/${id}/role`, { method: 'PATCH', token, body: { role } })
}

export function resetAccountPassword(token, id, password) {
  return request(`/admin/accounts/${id}/password`, { method: 'PATCH', token, body: { password } })
}
