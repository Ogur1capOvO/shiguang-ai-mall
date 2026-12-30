/**
 * 优惠券：商城只读进行中的券；后台可新增与启停
 */
import { request } from './http'

export function getShopCoupons() {
  return request('/shop/coupons')
}

export function getAdminCoupons(token) {
  return request('/admin/coupons', { token })
}

export function createCoupon(token, payload) {
  return request('/admin/coupons', { method: 'POST', token, body: payload })
}

export function toggleCoupon(token, id) {
  return request(`/admin/coupons/${id}/status`, { method: 'PATCH', token })
}
