<script setup>
/**
 * 个人中心：用户卡 + 数据概览 + 订单状态入口 + 订单列表 + 我的服务
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import { myProfile } from '@/api/orderApi'
import { formatDate, money } from '@/utils/format'
import { useUiStore } from '@/stores/ui'
import { useWebAuthStore } from '@/stores/webAuth'

const ui = useUiStore()
const webAuth = useWebAuthStore()
const router = useRouter()

const data = ref(null)

onMounted(async () => {
  try {
    data.value = await myProfile(webAuth.token)
  } catch (e) {
    ui.toast(e?.message || '个人中心加载失败', 'warn')
  }
})

/** 订单行：把后端 OrderVO 拍平成页面需要的形状 */
const orderRows = computed(() =>
  (data.value?.orders || []).map((o) => ({
    orderNo: o.orderNo,
    title: (o.items || []).map((i) => i.name).join('、'),
    thumb: o.items?.[0]?.cover,
    amount: o.amount,
    status: o.status === '已发货' ? '待收货' : o.status,
    createdAt: o.createdAt
  }))
)

const user = computed(() => data.value?.user || webAuth.user || {})
const counts = computed(() => data.value?.counts || {})

/** 我的订单：状态入口 */
const orderStates = computed(() => [
  { key: 'waitPay', label: '待付款', icon: 'lock', count: counts.value.waitPay || 0 },
  { key: 'waitShip', label: '待发货', icon: 'product', count: counts.value.waitShip || 0 },
  { key: 'waitReceive', label: '待收货', icon: 'truck', count: counts.value.waitReceive || 0 },
  { key: 'waitComment', label: '待评价', icon: 'check', count: counts.value.waitComment || 0 },
  { key: 'aftersale', label: '退款售后', icon: 'setting', count: counts.value.aftersale || 0 }
])

/** 我的服务 */
const services = [
  { label: '收货地址', icon: 'location' },
  { label: '优惠券', icon: 'ticket' },
  { label: '我的收藏', icon: 'star' },
  { label: '我的足迹', icon: 'clock' },
  { label: '联系客服', icon: 'headset' },
  { label: '帮助中心', icon: 'help' }
]

const meta = computed(() => [
  { label: '收藏', value: counts.value.collect ?? 0 },
  { label: '足迹', value: counts.value.footprint ?? 0 },
  { label: '优惠券', value: counts.value.coupon ?? 0 },
  { label: '积分', value: counts.value.points ?? 0 },
  { label: '地址', value: counts.value.address ?? 0 }
])

function tagType(status) {
  return (
    {
      待付款: 'red',
      待发货: 'amber',
      待收货: 'blue',
      已完成: 'green',
      已取消: 'gray'
    }[status] || 'gray'
  )
}

/** 订单状态入口：跳到我的订单对应页签 */
function goOrders(state) {
  const statusMap = {
    waitPay: '待付款',
    waitShip: '待发货',
    waitReceive: '待收货',
    waitComment: '已完成',
    aftersale: '退款售后'
  }
  const status = statusMap[state.key]
  if (status === '退款售后') {
    ui.toast('退款售后暂未开放，可在订单详情联系客服', 'warn')
    return
  }
  router.push({ path: '/orders', query: { status } })
}

function notReady(what) {
  ui.toast(`「${what}」在演示版里先留个入口`, 'warn')
}

function logout() {
  if (!window.confirm('确定退出当前账号吗？')) return
  webAuth.logout()
  ui.toast('已退出登录')
  router.push('/')
}
</script>

<template>
  <main class="web-main mine-main">
    <!-- 用户卡 -->
    <div class="mine-user">
      <div class="mu-card">
        <div class="mu-avatar">{{ user.avatar || '林' }}</div>
        <div class="mu-info">
          <b>{{ user.name || '未登录' }}</b>
          <span>{{ user.level }} · 成长值 {{ (user.growth || 0).toLocaleString('zh-CN') }}</span>
        </div>
        <button class="mu-btn" @click="notReady('编辑资料')">编辑资料</button>
        <button class="mu-btn ghost" @click="logout">退出登录</button>
      </div>

      <div class="mu-meta">
        <div v-for="m in meta" :key="m.label">
          <b>{{ Number(m.value).toLocaleString('zh-CN') }}</b>
          <span>{{ m.label }}</span>
        </div>
      </div>
    </div>

    <!-- 我的订单 -->
    <div class="mine-order">
      <div class="mo-head">
        <b>我的订单</b>
        <span>近 3 个月订单记录</span>
        <a @click="router.push('/orders')">全部订单 ›</a>
      </div>

      <div class="os-grid">
        <a v-for="s in orderStates" :key="s.key" @click="goOrders(s)">
          <Icon :name="s.icon" />
          <span>{{ s.label }}</span>
          <em v-if="s.count">{{ s.count }}</em>
        </a>
      </div>

      <div v-if="!data" class="order-list">
        <div v-for="i in 3" :key="i" class="ol-row">
          <div class="sk" style="width: 56px; height: 56px; border-radius: 10px" />
          <div style="flex: 1">
            <div class="sk sk-line" style="width: 40%" />
          </div>
        </div>
      </div>

      <div v-else-if="!orderRows.length" class="empty">
        <div class="empty-ico"><Icon name="order" /></div>
        还没有订单
        <a @click="router.push('/products')">去逛逛 ›</a>
      </div>

      <div v-else class="order-list">
        <div v-for="o in orderRows" :key="o.orderNo" class="ol-row">
          <div class="ol-img" :style="{ backgroundImage: `url(${o.thumb})` }" />
          <div class="ol-info">
            <b>{{ o.title }}</b>
            <span class="sub">{{ formatDate(o.createdAt, true) }} 下单 · {{ o.orderNo }}</span>
          </div>
          <div class="ol-amt">{{ money(o.amount) }}</div>
          <span class="tag" :class="tagType(o.status)">{{ o.status }}</span>
          <a @click="router.push(`/orders/${encodeURIComponent(o.orderNo)}`)">查看详情 ›</a>
        </div>
      </div>
    </div>

    <!-- 我的服务 -->
    <div class="mine-service">
      <div class="ms-head"><b>我的服务</b></div>
      <div class="ms-grid">
        <a v-for="s in services" :key="s.label" @click="notReady(s.label)">
          <Icon :name="s.icon" />
          <span>{{ s.label }}</span>
        </a>
      </div>
    </div>
  </main>
</template>

<style scoped>
.mu-card .mu-btn {
  border: none;
  font-family: inherit;
}
.mu-card .mu-btn.ghost {
  margin-left: 10px;
  background: transparent;
}
.mu-card .mu-btn.ghost:hover {
  background: rgba(255, 255, 255, 0.18);
}
.ms-head {
  margin-bottom: 6px;
}
.ms-head b {
  font-size: 16px;
}
.os-grid a {
  background: none;
  border: none;
}
.mine-order .mo-head a {
  cursor: pointer;
}
</style>
