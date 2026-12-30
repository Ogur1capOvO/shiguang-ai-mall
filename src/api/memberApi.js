/**
 * 会员管理（管理员）
 */
import { request } from './http'

export function getMembers(token, params = {}) {
  return request('/admin/members', { token, query: params })
}

export function toggleMemberStatus(token, id) {
  return request(`/admin/members/${id}/status`, { method: 'PATCH', token })
}
