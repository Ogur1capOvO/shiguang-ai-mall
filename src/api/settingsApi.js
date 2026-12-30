/**
 * 店铺设置 + 演示数据（管理员）
 */
import { request } from './http'

export function getSettings(token) {
  return request('/admin/settings', { token })
}

export function saveSettings(token, payload) {
  return request('/admin/settings', { method: 'PUT', token, body: payload })
}

/** 当前库里各表数据量 */
export function getDemoStatus(token) {
  return request('/admin/demo/status', { token })
}

/** 重置演示订单 / 购物车 / 优惠券 */
export function resetDemo(token) {
  return request('/admin/demo/reset', { method: 'POST', token })
}
