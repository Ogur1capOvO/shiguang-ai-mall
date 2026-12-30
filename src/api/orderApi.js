/**
 * 订单 / 个人中心
 */
import { request } from './http'

/* ---------------- 买家 ---------------- */

export function createOrder(token, payload = {}) {
  return request('/app/orders', { method: 'POST', token, body: payload })
}

/** 我的订单（可按状态筛选：待付款 / 待发货 / 待收货 / 已完成 / 已取消） */
export function myOrders(token, status = '') {
  return request('/app/orders', { token, query: status ? { status } : undefined })
}

/** 我的订单详情（只能看自己的） */
export function myOrder(token, orderNo) {
  return request(`/app/orders/${encodeURIComponent(orderNo)}`, { token })
}

/** 付款：待付款 → 待发货 */
export function payOrder(token, orderNo) {
  return request(`/app/orders/${encodeURIComponent(orderNo)}/pay`, { method: 'POST', token })
}

/** 确认收货：已发货 → 已完成 */
export function receiveOrder(token, orderNo) {
  return request(`/app/orders/${encodeURIComponent(orderNo)}/receive`, { method: 'POST', token })
}

/** 再来一单：把订单商品按 SKU 重新加入购物车 */
export function reorder(token, orderNo) {
  return request(`/app/orders/${encodeURIComponent(orderNo)}/reorder`, { method: 'POST', token })
}

/** 取消订单：待付款 / 待发货 → 已取消（库存退回） */
export function cancelOrder(token, orderNo) {
  return request(`/app/orders/${encodeURIComponent(orderNo)}/cancel`, { method: 'POST', token })
}

export function myProfile(token) {
  return request('/app/profile', { token })
}

/* ---------------- 管理端 ---------------- */

export function getAdminOrders(token, params = {}) {
  return request('/admin/orders', { token, query: params })
}

export function getAdminOrder(token, orderNo) {
  return request(`/admin/orders/${encodeURIComponent(orderNo)}`, { token })
}

export function shipOrder(token, orderNo) {
  return request(`/admin/orders/${encodeURIComponent(orderNo)}/ship`, { method: 'PATCH', token })
}

export function urgeOrder(token, orderNo) {
  return request(`/admin/orders/${encodeURIComponent(orderNo)}/urge`, { method: 'PATCH', token })
}

export function deleteOrder(token, orderNo) {
  return request(`/admin/orders/${encodeURIComponent(orderNo)}`, { method: 'DELETE', token })
}
