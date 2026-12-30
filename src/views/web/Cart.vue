<script setup>
/**
 * 购物车：单选/全选、数量、删除、失效商品、优惠券自动匹配、去结算
 * 合计逻辑全部来自 stores/cart.js 的 getter，页面只负责展示
 */
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ProductCard from '@/components/web/ProductCard.vue'
import DCheck from '@/components/base/DCheck.vue'
import DStepper from '@/components/base/DStepper.vue'
import Icon from '@/components/base/Icon.vue'
import { getCartRecommend } from '@/api/shopApi'
import { money } from '@/utils/format'
import { useCartStore } from '@/stores/cart'
import { useUiStore } from '@/stores/ui'
import { useWebAuthStore } from '@/stores/webAuth'

const cart = useCartStore()
const ui = useUiStore()
const webAuth = useWebAuthStore()
const router = useRouter()

const recommend = ref([])

const couponText = ref('')

onMounted(async () => {
  await cart.init()
  couponText.value = cart.coupons.map((c) => c.label).join(' · ') || '暂无可用优惠券'
  recommend.value = await getCartRecommend(4)
})

function onQty(id, qty) {
  cart.setQty(id, qty)
}

function removeItem(id) {
  cart.remove(id)
  ui.toast('已从购物车移除')
}

function removeChecked() {
  if (!cart.checkedItems.length) {
    ui.toast('请先勾选要删除的商品', 'warn')
    return
  }
  if (!window.confirm(`确定删除选中的 ${cart.checkedItems.length} 件商品吗？`)) return
  cart.removeChecked()
  ui.toast('已删除选中商品')
}

async function settle() {
  if (!cart.checkedItems.length) {
    ui.toast('请先勾选要结算的商品', 'warn')
    return
  }
  if (!webAuth.isLogged) {
    ui.toast('登录后才能结算', 'warn')
    ui.openLogin('settle')
    return
  }
  try {
    const order = await cart.checkout({})
    if (!order) return
    ui.toast(`下单成功：${order.orderNo} · 应付 ${money(order.amount)}`)
    router.push('/mine')
  } catch (e) {
    ui.toast(e?.message || '下单失败', 'warn')
  }
}
</script>

<template>
  <div class="crumb">
    <span @click="router.push('/')">首页</span> / <b>购物车</b>
  </div>

  <main class="web-main cart-main">
    <!-- 优惠券条 -->
    <div class="cart-coupon">
      <span>领券</span>
      {{ couponText }}
      <em @click="ui.toast('优惠券已自动匹配，无需手动领取（演示）')">去领券 ›</em>
    </div>

    <!-- 空车 -->
    <div v-if="!cart.items.length" class="empty">
      <div class="empty-ico"><Icon name="cart" /></div>
      购物车还是空的
      <a @click="router.push('/products')">去挑几件心仪好物 ›</a>
    </div>

    <template v-else>
      <div class="cart-sheet">
        <div class="cs-head">
          <DCheck
            :model-value="cart.allChecked"
            label="全选"
            @update:model-value="cart.toggleAll($event)"
          />
          <span class="cs-c1">商品</span>
          <span class="cs-c2">单价</span>
          <span class="cs-c3">数量</span>
          <span class="cs-c4">小计</span>
          <span class="cs-c5">操作</span>
        </div>

        <div
          v-for="item in cart.items"
          :key="item.id"
          class="cs-row"
          :class="{ disabled: item.invalid }"
        >
          <DCheck
            :model-value="item.checked"
            :disabled="item.invalid"
            :label="item.invalid ? '失效' : ''"
            @update:model-value="cart.toggle(item.id)"
          />

          <div class="cs-prod">
            <div class="cs-img" :style="{ backgroundImage: `url(${item.cover})` }" />
            <div>
              <b>{{ item.name }}</b>
              <span class="sub">{{ item.spec }}</span>
            </div>
          </div>

          <div class="cs-price">
            <del>{{ money(item.marketPrice) }}</del>
            <b>{{ money(item.price) }}</b>
          </div>

          <div class="cs-qty">
            <DStepper
              mini
              :model-value="item.qty"
              :disabled="item.invalid"
              @update:model-value="onQty(item.id, $event)"
            />
          </div>

          <div class="cs-subtotal"><b>{{ money(item.price * item.qty) }}</b></div>

          <div class="cs-ops">
            <i @click="cart.moveToFavorites(item.id); ui.toast('已移入收藏（演示）')">移入收藏</i>
            <i class="del" @click="removeItem(item.id)">删除</i>
          </div>
        </div>
      </div>

      <!-- 结算条 -->
      <div class="cart-settle">
        <DCheck
          :model-value="cart.allChecked"
          label="全选"
          @update:model-value="cart.toggleAll($event)"
        />
        <span class="cs-remove" @click="removeChecked">删除选中</span>

        <div class="cs-total">
          已选 <b>{{ cart.selectedCount }}</b> 件 · 合计
          <span v-if="cart.saved > 0" class="old">{{ money(cart.originalTotal) }}</span>
          <i>¥</i><b class="amt">{{ cart.payable.toLocaleString('zh-CN') }}</b>
          <span v-if="cart.saved > 0" class="sub">
            已优惠 ¥{{ cart.saved.toLocaleString('zh-CN') }}
            <template v-if="cart.bestCoupon">（含{{ cart.bestCoupon.label }}）</template>
          </span>
        </div>
        <button @click="settle">去结算</button>
      </div>
    </template>

    <!-- 推荐 -->
    <div class="rec-block" style="padding-left: 0; padding-right: 0; border-top: none">
      <div class="p-sec-head"><h3>为你推荐</h3></div>
      <div class="grid web-grid">
        <ProductCard v-for="p in recommend" :key="p.id" :product="p" :show-sales="false" />
      </div>
    </div>
  </main>
</template>

<style scoped>
.cs-head :deep(.dcheck-label),
.cart-settle :deep(.dcheck-label) {
  font-weight: 500;
  color: var(--ink-2);
}
.cs-remove {
  cursor: pointer;
}
</style>
