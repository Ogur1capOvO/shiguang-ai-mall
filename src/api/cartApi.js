/**
 * 购物车（买家，需要登录）
 */
import { request } from './http'

export function getCart(token) {
  return request('/app/cart', { token })
}

/** @param {{productId:number, skuId?:number, spec?:object, specKey?:string, qty?:number}} payload */
export function addToCart(token, payload) {
  return request('/app/cart', { method: 'POST', token, body: payload })
}

export function updateCartItem(token, id, patch) {
  return request(`/app/cart/${id}`, { method: 'PATCH', token, body: patch })
}

export function removeCartItem(token, id) {
  return request(`/app/cart/${id}`, { method: 'DELETE', token })
}

export function removeCheckedCartItems(token) {
  return request('/app/cart', { method: 'DELETE', token })
}

export function checkAllCartItems(token, checked) {
  return request('/app/cart/check-all', { method: 'PATCH', token, query: { checked } })
}

/** 登录后把本地购物车合并到账号 */
export function mergeCart(token, items) {
  return request('/app/cart/merge', { method: 'POST', token, body: { items } })
}
