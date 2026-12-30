import { defineStore } from 'pinia'
import * as cartApi from '@/api/cartApi'
import { createOrder } from '@/api/orderApi'
import { getShopCoupons } from '@/api/couponApi'
import { useWebAuthStore } from './webAuth'

const GUEST_KEY = 'sg_cart'

/**
 * 购物车（混合模式）
 *  - 未登录：本地 localStorage（游客加购）
 *  - 已登录：服务端 sp_cart_item（结算由后端校验库存、算满减、扣库存）
 *  - 登录时把本地购物车合并进账号
 */

function readGuestCart() {
  try {
    const raw = localStorage.getItem(GUEST_KEY)
    const list = raw ? JSON.parse(raw) : []
    return Array.isArray(list) ? list : []
  } catch {
    return []
  }
}

export const useCartStore = defineStore('cart', {
  state: () => ({
    items: readGuestCart(),
    coupons: [],
    ready: false,
    busy: false
  }),

  getters: {
    isServer: () => useWebAuthStore().isLogged,

    /** 顶栏徽标：有效商品件数 */
    count: (state) => state.items.filter((i) => !i.invalid).reduce((sum, i) => sum + i.qty, 0),

    validItems: (state) => state.items.filter((i) => !i.invalid),

    checkedItems: (state) => state.items.filter((i) => i.checked && !i.invalid),

    allChecked: (state) => {
      const valid = state.items.filter((i) => !i.invalid)
      return valid.length > 0 && valid.every((i) => i.checked)
    },

    selectedCount() {
      return this.checkedItems.reduce((sum, i) => sum + i.qty, 0)
    },

    subtotal() {
      return this.checkedItems.reduce((sum, i) => sum + Number(i.price) * i.qty, 0)
    },

    originalTotal() {
      return this.checkedItems.reduce((sum, i) => sum + Number(i.marketPrice || i.price) * i.qty, 0)
    },

    /** 命中的最优券（与后端 CouponService.bestFor 规则一致：门槛够、优惠最大） */
    bestCoupon(state) {
      const amount = this.subtotal
      return (
        state.coupons
          .filter((c) => c.status === '进行中' && amount >= Number(c.threshold))
          .sort((a, b) => Number(b.minus) - Number(a.minus))[0] || null
      )
    },

    couponDiscount() {
      return this.bestCoupon ? Number(this.bestCoupon.minus) : 0
    },

    saved() {
      return Math.max(0, this.originalTotal - this.subtotal) + this.couponDiscount
    },

    payable() {
      return Math.max(0, this.subtotal - this.couponDiscount)
    }
  },

  actions: {
    persistGuest() {
      if (!this.isServer) {
        localStorage.setItem(GUEST_KEY, JSON.stringify(this.items))
      }
    },

    /** 进入购物车/首页时刷新（游客与登录都调） */
    async init() {
      this.coupons = await getShopCoupons().catch(() => [])
      if (this.isServer) {
        const token = useWebAuthStore().token
        this.items = (await cartApi.getCart(token)) || []
        localStorage.removeItem(GUEST_KEY)
      } else {
        this.items = readGuestCart()
      }
      this.ready = true
    },

    /** 登录后：把游客购物车合并进账号，再以服务端为准 */
    async mergeGuestCart() {
      const guest = readGuestCart()
      const auth = useWebAuthStore()
      if (guest.length) {
        await cartApi
          .mergeCart(
            auth.token,
            guest.map((item) => ({
              productId: item.productId,
              skuId: item.skuId || undefined,
              specKey: item.specKey || undefined,
              spec: item.specMap || undefined,
              qty: item.qty
            }))
          )
          .catch(() => null)
      }
      localStorage.removeItem(GUEST_KEY)
      await this.init()
    },

    /**
     * 加入购物车
     * @param {object} product 商品（含 id/name/cover/price/marketPrice）
     * @param {{spec?:string, specMap?:object, skuId?:number, qty?:number}} opts
     */
    async add(product, { spec = '', specMap = null, skuId = null, qty = 1 } = {}) {
      if (this.isServer) {
        const token = useWebAuthStore().token
        await cartApi.addToCart(token, {
          productId: product.id,
          skuId: skuId || undefined,
          spec: skuId ? undefined : specMap || undefined,
          qty
        })
        this.items = (await cartApi.getCart(token)) || []
        return
      }

      const id = skuId ? `sku-${skuId}` : `${product.id}-${spec}`
      const hit = this.items.find((i) => i.id === id)
      if (hit) {
        hit.qty = Math.min(99, hit.qty + qty)
        hit.checked = true
      } else {
        this.items.unshift({
          id,
          productId: product.id,
          skuId,
          name: product.name,
          spec: spec || '默认规格',
          specMap,
          specKey: spec,
          cover: product.cover,
          price: product.price,
          marketPrice: product.marketPrice,
          qty,
          checked: true,
          invalid: false
        })
      }
      this.persistGuest()
    },

    async setQty(id, qty) {
      if (this.isServer) {
        const token = useWebAuthStore().token
        await cartApi.updateCartItem(token, id, { qty })
        this.items = (await cartApi.getCart(token)) || []
        return
      }
      const item = this.items.find((i) => i.id === id)
      if (!item) return
      item.qty = Math.max(1, Math.min(99, Number(qty) || 1))
      this.persistGuest()
    },

    async toggle(id) {
      if (this.isServer) {
        const token = useWebAuthStore().token
        const item = this.items.find((i) => i.id === id)
        if (!item || item.invalid) return
        await cartApi.updateCartItem(token, id, { checked: !item.checked })
        this.items = (await cartApi.getCart(token)) || []
        return
      }
      const item = this.items.find((i) => i.id === id)
      if (!item || item.invalid) return
      item.checked = !item.checked
      this.persistGuest()
    },

    async toggleAll(checked) {
      const next = typeof checked === 'boolean' ? checked : !this.allChecked
      if (this.isServer) {
        const token = useWebAuthStore().token
        await cartApi.checkAllCartItems(token, next)
        this.items = (await cartApi.getCart(token)) || []
        return
      }
      this.items.forEach((i) => {
        if (!i.invalid) i.checked = next
      })
      this.persistGuest()
    },

    async remove(id) {
      if (this.isServer) {
        const token = useWebAuthStore().token
        await cartApi.removeCartItem(token, id)
        this.items = (await cartApi.getCart(token)) || []
        return
      }
      this.items = this.items.filter((i) => i.id !== id)
      this.persistGuest()
    },

    async removeChecked() {
      if (this.isServer) {
        const token = useWebAuthStore().token
        const res = await cartApi.removeCheckedCartItems(token)
        this.items = (await cartApi.getCart(token)) || []
        return res?.count || 0
      }
      const n = this.checkedItems.length
      this.items = this.items.filter((i) => !(i.checked && !i.invalid))
      this.persistGuest()
      return n
    },

    /** 移入收藏（演示：仅从购物车移除） */
    async moveToFavorites(id) {
      await this.remove(id)
    },

    /** 结算：已登录走服务端下单，返回订单；未登录返回 null（由页面弹登录） */
    async checkout(payload = {}) {
      const auth = useWebAuthStore()
      if (!auth.isLogged) return null
      this.busy = true
      try {
        const order = await createOrder(auth.token, payload)
        this.items = (await cartApi.getCart(auth.token)) || []
        return order
      } finally {
        this.busy = false
      }
    }
  }
})
