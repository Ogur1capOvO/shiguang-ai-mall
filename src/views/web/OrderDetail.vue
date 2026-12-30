<script setup>
/**
 * 买家 · 订单详情
 *  商品明细 / 收货信息 / 金额明细 / 状态时间线 / 同列表一致的操作按钮
 */
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import { cancelOrder, myOrder, payOrder, receiveOrder, reorder } from '@/api/orderApi'
import { formatDate, money } from '@/utils/format'
import { useUiStore } from '@/stores/ui'
import { useWebAuthStore } from '@/stores/webAuth'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const auth = useWebAuthStore()

const loading = ref(true)
const order = ref(null)
const busy = ref(false)
const paying = ref(false)

const statusText = computed(() => (order.value?.status === '已发货' ? '待收货' : order.value?.status || ''))

const tagType = computed(
  () =>
    ({
      待付款: 'red',
      待发货: 'amber',
      待收货: 'blue',
      已完成: 'green',
      已取消: 'gray'
    })[statusText.value] || 'gray'
)

/** 时间线：下单 → 付款 → 发货 → 完成（已取消则只显示到取消） */
const timeline = computed(() => {
  if (!order.value) return []
  const o = order.value
  const steps = [
    { label: '提交订单', time: o.createdAt, done: true },
    { label: '完成支付', time: o.paidAt, done: Boolean(o.paidAt) },
    { label: '商家发货', time: o.shippedAt, done: Boolean(o.shippedAt) },
    { label: '确认收货', time: o.finishedAt, done: Boolean(o.finishedAt) }
  ]
  if (o.status === '已取消') {
    return [
      { label: '提交订单', time: o.createdAt, done: true },
      { label: '取消订单', time: o.canceledAt, done: true, cancel: true }
    ]
  }
  return steps
})

async function load() {
  loading.value = true
  try {
    order.value = await myOrder(auth.token, route.params.orderNo)
  } catch (e) {
    ui.toast(e?.message || '订单加载失败', 'warn')
    router.replace('/orders')
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function confirmPay() {
  if (busy.value) return
  busy.value = true
  try {
    await payOrder(auth.token, order.value.orderNo)
    ui.toast('支付成功，等待商家发货')
    paying.value = false
    await load()
  } catch (e) {
    ui.toast(e?.message || '支付失败', 'warn')
  } finally {
    busy.value = false
  }
}

async function doReceive() {
  if (!window.confirm('确认已收到商品吗？确认后交易完成。')) return
  try {
    await receiveOrder(auth.token, order.value.orderNo)
    ui.toast('已确认收货，交易完成')
    await load()
  } catch (e) {
    ui.toast(e?.message || '确认收货失败', 'warn')
  }
}

async function doCancel() {
  if (!window.confirm('确定取消这笔订单吗？库存会退回。')) return
  try {
    await cancelOrder(auth.token, order.value.orderNo)
    ui.toast('订单已取消')
    await load()
  } catch (e) {
    ui.toast(e?.message || '取消失败', 'warn')
  }
}

async function doReorder() {
  try {
    const res = await reorder(auth.token, order.value.orderNo)
    ui.toast(`已加入购物车 ${res?.count || 0} 件商品`)
    if (res?.count > 0) router.push('/cart')
  } catch (e) {
    ui.toast(e?.message || '再来一单失败', 'warn')
  }
}
</script>

<template>
  <div class="crumb">
    <span @click="router.push('/')">首页</span> /
    <span @click="router.push('/orders')">我的订单</span> /
    <b>{{ order?.orderNo || '订单详情' }}</b>
  </div>

  <main class="web-main od-main">
    <div v-if="loading" class="sk" style="height: 320px" />

    <template v-else-if="order">
      <!-- 状态条 -->
      <section class="od-status" :class="order.status === '已取消' ? 'canceled' : ''">
        <div>
          <b>{{ statusText }}</b>
          <span>
            {{
              order.status === '待付款'
                ? '请尽快完成支付，超时订单会自动关闭'
                : order.status === '待发货'
                  ? '商家正在备货，请耐心等待'
                  : order.status === '已发货'
                    ? '包裹已寄出，收到后请确认收货'
                    : order.status === '已完成'
                      ? '交易已完成，感谢你的支持'
                      : '订单已取消，库存已退回'
            }}
          </span>
        </div>
        <div class="od-status-actions">
          <template v-if="order.status === '待付款'">
            <button class="btn-ghost sm" @click="doCancel">取消订单</button>
            <button class="btn-primary sm" @click="paying = true">去支付</button>
          </template>
          <template v-else-if="order.status === '待发货'">
            <button class="btn-ghost sm" @click="ui.toast('已提醒商家尽快发货', 'warn')">提醒发货</button>
            <button class="btn-ghost sm" @click="doCancel">取消订单</button>
          </template>
          <template v-else-if="order.status === '已发货'">
            <button class="btn-ghost sm" @click="ui.toast('物流信息：顺丰 SF 单号（演示）', 'warn')">查看物流</button>
            <button class="btn-primary sm" @click="doReceive">确认收货</button>
          </template>
          <template v-else-if="order.status === '已完成'">
            <button class="btn-primary sm" @click="doReorder">再来一单</button>
          </template>
        </div>
      </section>

      <!-- 时间线 -->
      <section class="od-block">
        <h3 class="od-title">订单进度</h3>
        <div class="od-timeline">
          <div v-for="(step, i) in timeline" :key="i" class="od-step" :class="{ done: step.done, cancel: step.cancel }">
            <i />
            <div>
              <b>{{ step.label }}</b>
              <span>{{ step.time ? formatDate(step.time, true) : '—' }}</span>
            </div>
          </div>
        </div>
      </section>

      <!-- 商品 -->
      <section class="od-block">
        <h3 class="od-title">商品明细</h3>
        <div v-for="item in order.items" :key="`${item.productId}-${item.spec}`" class="od-item">
          <div class="od-thumb" :style="{ backgroundImage: `url(${item.cover})` }" />
          <div class="od-info">
            <b>{{ item.name }}</b>
            <span class="sub">{{ item.spec }}</span>
          </div>
          <span class="od-qty">×{{ item.qty }}</span>
          <b class="od-price">{{ money(item.price * item.qty) }}</b>
        </div>
      </section>

      <!-- 收货与金额 -->
      <section class="od-block od-two">
        <div>
          <h3 class="od-title">收货信息</h3>
          <p class="od-line"><span>收货人</span>{{ order.buyerName || '—' }}</p>
          <p class="od-line"><span>联系电话</span>{{ order.buyerPhone || '—' }}</p>
          <p class="od-line"><span>收货地址</span>{{ order.address || '—' }}</p>
          <p class="od-line"><span>订单备注</span>{{ order.remark || '无' }}</p>
        </div>
        <div>
          <h3 class="od-title">金额明细</h3>
          <p class="od-line"><span>商品合计</span>{{ money(order.itemsAmount ?? order.amount) }}</p>
          <p class="od-line"><span>优惠</span>{{ Number(order.discount) > 0 ? `-${money(order.discount)}` : '—' }}</p>
          <p class="od-line"><span>运费</span>¥0</p>
          <p class="od-line total"><span>实付金额</span><b>{{ money(order.amount) }}</b></p>
        </div>
      </section>

      <p class="od-back"><a @click="router.push('/orders')">‹ 返回我的订单</a></p>
    </template>
  </main>

  <!-- 支付弹窗 -->
  <div v-if="paying && order" class="modal-mask" @click.self="paying = false">
    <div class="modal-card pay-card">
      <button type="button" class="modal-close" aria-label="关闭" @click="paying = false">
        <Icon name="close" />
      </button>
      <h2>订单支付</h2>
      <p class="modal-sub">{{ order.orderNo }}</p>
      <div class="pay-amount">¥<b>{{ Number(order.amount) }}</b></div>
      <div class="pay-method"><span class="pay-dot" /> 模拟支付（演示环境，不产生真实扣款）</div>
      <button class="btn-primary btn-lg" :disabled="busy" @click="confirmPay">
        {{ busy ? '支付中…' : `确认支付 ¥${Number(order.amount)}` }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.od-main {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.od-back a {
  font-size: 13px;
  color: var(--brand);
  cursor: pointer;
}
</style>
