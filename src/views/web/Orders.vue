<script setup>
/**
 * 买家 · 我的订单
 *  状态页签（全部 / 待付款 / 待发货 / 待收货 / 已完成 / 已取消）
 *  订单卡片：商品、金额、状态、操作
 *  动作：去支付（模拟支付弹窗）、取消订单、提醒发货、确认收货、再来一单、订单详情
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import {
  cancelOrder,
  myOrders,
  myProfile,
  payOrder,
  receiveOrder,
  reorder
} from '@/api/orderApi'
import { formatDate, money } from '@/utils/format'
import { useUiStore } from '@/stores/ui'
import { useWebAuthStore } from '@/stores/webAuth'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const auth = useWebAuthStore()

const loading = ref(true)
const orders = ref([])
const counts = ref({})
const paying = ref(null)
const busy = ref(false)

/** status 是后端状态；countKey 对应个人中心计数 */
const tabs = [
  { value: '', label: '全部', countKey: '' },
  { value: '待付款', label: '待付款', countKey: 'waitPay' },
  { value: '待发货', label: '待发货', countKey: 'waitShip' },
  { value: '待收货', label: '待收货', countKey: 'waitReceive' },
  { value: '已完成', label: '已完成', countKey: '' },
  { value: '已取消', label: '已取消', countKey: '' }
]

const activeTab = computed(() => String(route.query.status || ''))

/** 后端状态 → 买家视角文案（已发货 = 待收货） */
const statusText = (order) => (order.status === '已发货' ? '待收货' : order.status)

function tagType(order) {
  return (
    {
      待付款: 'red',
      待发货: 'amber',
      待收货: 'blue',
      已完成: 'green',
      已取消: 'gray'
    }[statusText(order)] || 'gray'
  )
}

async function load() {
  loading.value = true
  try {
    const [list, profile] = await Promise.all([
      myOrders(auth.token, activeTab.value),
      myProfile(auth.token)
    ])
    orders.value = list || []
    counts.value = profile?.counts || {}
  } catch (e) {
    ui.toast(e?.message || '订单加载失败', 'warn')
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(() => route.query.status, load)

function switchTab(value) {
  router.push({ path: '/orders', query: value ? { status: value } : {} })
}

/* ---------------- 支付 ---------------- */
function openPay(order) {
  paying.value = order
}

function closePay() {
  if (!busy.value) paying.value = null
}

async function confirmPay() {
  if (!paying.value || busy.value) return
  const target = paying.value
  busy.value = true
  try {
    await payOrder(auth.token, target.orderNo)
    ui.toast(`支付成功：${money(target.amount)}`)
    paying.value = null
    await load()
  } catch (e) {
    ui.toast(e?.message || '支付失败', 'warn')
  } finally {
    busy.value = false
  }
}

/* ---------------- 收货 / 取消 / 再来一单 ---------------- */
async function doReceive(order) {
  if (!window.confirm(`确认已收到「${order.items[0]?.name || '商品'}」吗？确认后交易完成。`)) return
  try {
    await receiveOrder(auth.token, order.orderNo)
    ui.toast('已确认收货，交易完成')
    await load()
  } catch (e) {
    ui.toast(e?.message || '确认收货失败', 'warn')
  }
}

async function doCancel(order) {
  if (!window.confirm('确定取消这笔订单吗？库存会退回。')) return
  try {
    await cancelOrder(auth.token, order.orderNo)
    ui.toast('订单已取消')
    await load()
  } catch (e) {
    ui.toast(e?.message || '取消失败', 'warn')
  }
}

async function doReorder(order) {
  try {
    const res = await reorder(auth.token, order.orderNo)
    ui.toast(`已加入购物车 ${res?.count || 0} 件商品`)
    if (res?.count > 0) router.push('/cart')
  } catch (e) {
    ui.toast(e?.message || '再来一单失败', 'warn')
  }
}

function remindShip(order) {
  ui.toast(`已提醒商家尽快发货（${order.orderNo}）`)
}

function viewLogistics() {
  ui.toast('物流信息：顺丰 SF 单号（演示）', 'warn')
}

const goDetail = (order) => router.push(`/orders/${encodeURIComponent(order.orderNo)}`)
const totalQty = (order) => order.items.reduce((n, i) => n + i.qty, 0)
</script>

<template>
  <div class="crumb">
    <span @click="router.push('/')">首页</span> /
    <span @click="router.push('/mine')">个人中心</span> /
    <b>我的订单</b>
  </div>

  <main class="web-main orders-main">
    <!-- 状态页签 -->
    <div class="order-tabs">
      <a
        v-for="tab in tabs"
        :key="tab.label"
        :class="{ active: activeTab === tab.value }"
        @click="switchTab(tab.value)"
      >
        {{ tab.label }}
        <b v-if="tab.countKey && counts[tab.countKey]">{{ counts[tab.countKey] }}</b>
      </a>
    </div>

    <!-- 骨架 -->
    <div v-if="loading" class="order-cards">
      <div v-for="i in 3" :key="`sk-${i}`" class="order-card">
        <div class="oc-head"><div class="sk sk-line" style="width: 40%" /></div>
        <div class="sk" style="height: 64px; margin: 14px 18px" />
      </div>
    </div>

    <!-- 空态 -->
    <div v-else-if="!orders.length" class="empty">
      <div class="empty-ico"><Icon name="order" /></div>
      {{ activeTab ? `没有「${activeTab}」的订单` : '还没有订单，去挑点喜欢的吧' }}
      <a @click="router.push('/products')">去逛逛 ›</a>
    </div>

    <!-- 订单卡片 -->
    <div v-else class="order-cards">
      <article v-for="order in orders" :key="order.orderNo" class="order-card">
        <header class="oc-head">
          <span class="oc-no">{{ order.orderNo }}</span>
          <span class="oc-time">{{ formatDate(order.createdAt, true) }}</span>
          <span class="tag" :class="tagType(order)">{{ statusText(order) }}</span>
        </header>

        <div class="oc-body" @click="goDetail(order)">
          <div
            v-for="item in order.items"
            :key="`${order.orderNo}-${item.productId}-${item.spec}`"
            class="oc-item"
          >
            <div class="oc-thumb" :style="{ backgroundImage: `url(${item.cover})` }" />
            <div class="oc-info">
              <b>{{ item.name }}</b>
              <span class="sub">{{ item.spec }}</span>
            </div>
            <span class="oc-qty">×{{ item.qty }}</span>
            <b class="oc-price">{{ money(item.price) }}</b>
          </div>
        </div>

        <footer class="oc-foot">
          <span class="oc-amount">
            共 {{ totalQty(order) }} 件 · 实付 <b>{{ money(order.amount) }}</b>
            <em v-if="Number(order.discount) > 0">已优惠 {{ money(order.discount) }}</em>
          </span>
          <div class="oc-actions">
            <button class="btn-ghost sm" @click="goDetail(order)">订单详情</button>
            <template v-if="order.status === '待付款'">
              <button class="btn-ghost sm" @click="doCancel(order)">取消订单</button>
              <button class="btn-primary sm" @click="openPay(order)">去支付</button>
            </template>
            <template v-else-if="order.status === '待发货'">
              <button class="btn-ghost sm" @click="doCancel(order)">取消订单</button>
              <button class="btn-primary sm" @click="remindShip(order)">提醒发货</button>
            </template>
            <template v-else-if="order.status === '已发货'">
              <button class="btn-ghost sm" @click="viewLogistics">查看物流</button>
              <button class="btn-primary sm" @click="doReceive(order)">确认收货</button>
            </template>
            <template v-else-if="order.status === '已完成'">
              <button class="btn-primary sm" @click="doReorder(order)">再来一单</button>
            </template>
            <template v-else>
              <span class="oc-canceled">订单已取消</span>
            </template>
          </div>
        </footer>
      </article>
    </div>
  </main>

  <!-- 支付弹窗（模拟支付） -->
  <div v-if="paying" class="modal-mask" @click.self="closePay">
    <div class="modal-card pay-card">
      <button type="button" class="modal-close" aria-label="关闭" @click="closePay">
        <Icon name="close" />
      </button>
      <h2>订单支付</h2>
      <p class="modal-sub">{{ paying.orderNo }}</p>
      <div class="pay-amount">¥<b>{{ Number(paying.amount) }}</b></div>
      <div class="pay-method"><span class="pay-dot" /> 模拟支付（演示环境，不产生真实扣款）</div>
      <p class="modal-hint">支付成功后订单进入「待发货」，由商家发货</p>
      <button class="btn-primary btn-lg" :disabled="busy" @click="confirmPay">
        {{ busy ? '支付中…' : `确认支付 ¥${Number(paying.amount)}` }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.orders-main {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
</style>
