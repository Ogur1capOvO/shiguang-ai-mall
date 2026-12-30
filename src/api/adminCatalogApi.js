/**
 * 后台商品 + 分类接口（需要管理员票据）
 * 页面只需把 token 传进来，其余与旧 mock 的调用方式保持一致
 */
import { request, uploadFile } from './http'

/* ==================== 商品 ==================== */

/** 列表：返回 { list, total, page, size, pages, summary }，行内带 statusInfo */
export async function getAdminProducts(token, params = {}) {
  const data = await request('/admin/products', { token, query: params })
  return {
    ...data,
    // 后端字段叫 status，前端模板用 statusInfo，这里适配一下
    list: (data?.list || []).map((p) => ({ ...p, statusInfo: p.status }))
  }
}

export async function getAdminProduct(token, id) {
  return request(`/admin/products/${id}`, { token })
}

export function createAdminProduct(token, payload) {
  return request('/admin/products', { method: 'POST', token, body: payload })
}

export function updateAdminProduct(token, id, payload) {
  return request(`/admin/products/${id}`, { method: 'PUT', token, body: payload })
}

export function deleteProduct(token, id) {
  return request(`/admin/products/${id}`, { method: 'DELETE', token })
}

export function toggleProductShelf(token, id) {
  return request(`/admin/products/${id}/shelf`, { method: 'PATCH', token })
}

export function batchShelfProducts(token, ids, offShelf) {
  return request('/admin/products/batch/shelf', { method: 'POST', token, body: { ids, offShelf } })
}

export function batchDeleteProducts(token, ids) {
  return request('/admin/products/batch/delete', { method: 'POST', token, body: { ids } })
}

/* ==================== 分类 ==================== */

export async function getAdminCategories(token) {
  const data = await request('/admin/categories', { token })
  return data
}

export async function getAllCategories(token) {
  const data = await getAdminCategories(token)
  return data?.list || []
}

export function createCategory(token, payload) {
  return request('/admin/categories', { method: 'POST', token, body: payload })
}

export function updateCategory(token, id, payload) {
  return request(`/admin/categories/${id}`, { method: 'PUT', token, body: payload })
}

export function moveCategory(token, id, dir) {
  return request(`/admin/categories/${id}/move`, { method: 'PATCH', token, query: { dir } })
}

export function deleteCategory(token, id) {
  return request(`/admin/categories/${id}`, { method: 'DELETE', token })
}

/* ==================== 上传 ==================== */

/** 图片上传：返回 { url, name } */
export function uploadImage(token, file) {
  return uploadFile('/admin/upload', token, file)
}
