/**
 * 商城端接口（匿名可访问）
 * 响应形状与后端 DTO 一致，页面直接消费
 */
import { request } from './http'

/** 后端分类字段 → 前端模板字段（key/short 沿用旧结构） */
function mapCategory(c) {
  return { key: c.id, id: c.id, name: c.name, short: c.iconText, color: c.color }
}

/**
 * 首页：分类 + 热销 + 限时特惠 + 新品 + 优惠券
 * @returns {Promise<{categories:Array, hot:Array, deals:Array, fresh:Array, coupons:Array}>}
 */
export async function getHomeData() {
  const data = await request('/shop/home')
  return {
    categories: (data?.categories || []).map(mapCategory),
    hot: data?.hot || [],
    deals: data?.deals || [],
    fresh: data?.fresh || [],
    coupons: data?.coupons || []
  }
}

/** 列表页筛选选项 */
export async function getFilters() {
  const data = await request('/shop/filters')
  return {
    categories: (data?.categories || []).map(mapCategory),
    brands: data?.brands || [],
    services: data?.services || [],
    priceRanges: data?.priceRanges || []
  }
}

/**
 * 商品列表
 * @param {{keyword?:string, category?:string, price?:string, brand?:string, service?:string,
 *          tag?:string, sort?:string, page?:number, size?:number}} params
 */
export function getProducts(params = {}) {
  return request('/shop/products', { query: params })
}

/** 商品详情：{ product, recommend } */
export function getProduct(id) {
  return request(`/shop/products/${id}`)
}

/** 猜你喜欢 / 为你推荐 */
export function getRecommend(size = 4, excludeId = null) {
  return request('/shop/products/recommend', { query: { size, excludeId } })
}

/** 随机商品（首页「换一批」用） */
export async function getRandomProducts(size = 8) {
  const res = await request('/shop/products', { query: { sort: 'random', size } })
  return res?.list || []
}

/** 购物车页的凑单推荐（价格偏低的小件） */
export async function getCartRecommend(size = 4) {
  const list = await getRecommend(size * 2)
  return (list || []).sort((a, b) => Number(a.price) - Number(b.price)).slice(0, size)
}
