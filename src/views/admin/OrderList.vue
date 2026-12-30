<script setup>
/**
 * 后台 · 订单管理
 * 状态页签（含实时计数）+ 搜索 + 分页 + 发货 / 催付 / 查看物流 + 详情抽屉
 */
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import DPagination from '@/components/base/DPagination.vue'
import {
  deleteOrder,
  getAdminOrder,
  getAdminOrders,
  shipOrder,
  urgeOrder
} from '@/api/orderApi'
import { formatDate, money } from '@/utils/format'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const auth = useAuthStore()

const loading = ref(true)
const result = ref({ list: [], total: 0, page: 1, pages: 1, size: 8, counts: {}, statuses: [] })
const detail = ref(null)

const status = computed(() => String(route.query.status || '全部'))
const page = computed(() => Number(route.query.page || 1))
const keyword = computed(() => String(route.query.keyword || ''))

async function load() {
  loading.value = true
  try {
    result.value = await getAdminOrders(auth.token, {
      status: status.value,
      keyword: keyword.value,
      page: page.value,
      size: 8
    })
  } catch (e) {
    ui.toast(e?.message || '订单加载失败', 'warn')
  } finally {
    loading.value = false
  }
}

async function openDetail(order) {
  try {
    detail.value = await getAdminOrder(auth.token, order.orderNo)
  } catch (e) {
    ui.toast(e?.message || '订单详情加载失败', 'warn')
  }
}

async function removeOrder(order) {
  if (!window.confirm(`确定删除订单 ${order.orderNo} 吗？未发货订单的库存会退回去。`)) return
  try {
    await deleteOrder(auth.token, order.orderNo)
    ui.toast('订单已删除')
    detail.value = null
    load()
  } catch (e) {
    ui.toast(e?.message || '删除失败', 'warn')
  }
}

watch(() => route.fullPath, load, { immediate: true })

function setQuery(patch) {
  const next = { ...route.query, ...patch }
  if (!('page' in patch)) delete next.page
  Object.keys(next).forEach((k) => {
    if (next[k] === '' || next[k] === undefined || next[k] === null) delete next[k]
  })
  router.push({ path: '/admin/orders', query: next })
}

const tabs = computed(() =>
  (result.value.statuses || []).map((s) => ({ status: s, count: result.value.counts?.[s] ?? 0 }))
)

function tagType(s) {
  return (
    {
      待付款: 'red',
      待发货: 'amber',
      已发货: 'blue',
      已完成: 'green',
      已取消: 'gray'
    }[s] || 'gray'
  )
}

async function ship(order) {
  try {
    await shipOrder(auth.token, order.orderNo)
    ui.toast(`订单 ${order.orderNo} 已发货`)
    if (detail.value?.orderNo === order.orderNo) detail.value.status = '已发货'
    await load()
  } catch (e) {
    ui.toast(e?.message || '发货失败', 'warn')
  }
}

async function urge(order) {
  try {
    await urgeOrder(auth.token, order.orderNo)
    ui.toast(`已向 ${order.buyerName || '买家'} 发送催付提醒（演示）`)
  } catch (e) {
    ui.toast(e?.message || '催付失败', 'warn')
  }
}

function exportOrders() {
  ui.toast(`已导出当前筛选下 ${result.value.total} 条订单（演示，未生成文件）`)
}
</script>

<template>
  <Teleport defer to="#tb-actions-extra">
    <button class="btn-primary" @click="exportOrders">导出订单</button>
  </Teleport>

  <!-- 状态页签 -->
  <div class="order-tabs">
    <a
      v-for="t in tabs"
      :key="t.status"
      :class="{ active: status === t.status }"
      @click="setQuery({ status: t.status === '全部' ? '' : t.status })"
    >
      {{ t.status }} <b>{{ t.count }}</b>
    </a>
  </div>

  <table class="data-table order-table">
    <thead>
      <tr>
        <th>订单号</th>
        <th>商品</th>
        <th>买家</th>
        <th>实付金额</th>
        <th>状态</th>
        <th>下单时间</th>
        <th>操作</th>
      </tr>
    </thead>
    <tbody>
      <template v-if="loading">
        <tr v-for="i in 6" :key="`sk-${i}`">
          <td colspan="7"><div class="sk sk-line" style="width: 80%" /></td>
        </tr>
      </template>

      <tr v-else-if="!result.list.length">
        <td colspan="7">
          <div class="empty">
            <div class="empty-ico"><Icon name="order" /></div>
            该状态下没有订单
            <a @click="setQuery({ status: '', keyword: '' })">查看全部订单</a>
          </div>
        </td>
      </tr>

      <template v-else>
        <tr v-for="o in result.list" :key="o.orderNo">
          <td class="ord-no">{{ o.orderNo }}</td>
          <td>
            <div class="cell-prod">
              <div class="pd-thumb sm" :style="{ backgroundImage: `url(${o.items[0].cover})` }" />
              <div>
                <b>{{ o.items[0].name }}</b>
                <span class="sub">
                  ×{{ o.items[0].qty }}<template v-if="o.items[0].spec"> · {{ o.items[0].spec }}</template>
                </span>
              </div>
            </div>
          </td>
          <td>
            {{ o.buyerName }}<span class="sub">{{ o.buyerPhone }}</span>
          </td>
          <td><b>{{ money(o.amount) }}</b></td>
          <td><span class="tag" :class="tagType(o.status)">{{ o.status }}</span></td>
          <td>{{ formatDate(o.createdAt) }}</td>
          <td>
            <span class="ops">
              <template v-if="o.status === '待发货'">
                <i @click="ship(o)">发货</i>
              </template>
              <template v-else-if="o.status === '待付款'">
                <i @click="urge(o)">催付</i>
              </template>
              <template v-else-if="o.status === '已发货'">
                <i @click="ui.toast('物流信息：顺丰 SF' + o.orderNo.slice(-8) + '（演示）', 'warn')">查看物流</i>
              </template>
              <i @click="openDetail(o)">详情</i>
            </span>
          </td>
        </tr>
      </template>
    </tbody>
  </table>

  <DPagination
    v-if="result.total > result.size"
    :total="result.total"
    :page="result.page"
    :size="result.size"
    @update:page="(p) => setQuery({ page: p })"
  />

  <!-- 订单详情抽屉 -->
  <div v-if="detail" class="drawer-mask" @click.self="detail = null">
    <aside class="drawer">
      <div class="drawer-head">
        <h3>订单详情</h3>
        <p class="d-sub">{{ detail.orderNo }}</p>
        <button class="icon-btn d-close" @click="detail = null"><Icon name="close" /></button>
      </div>

      <div class="d-row"><span>订单状态</span><b><span class="tag" :class="tagType(detail.status)">{{ detail.status }}</span></b></div>
      <div class="d-row"><span>下单时间</span>{{ formatDate(detail.createdAt, true) }}</div>
      <div class="d-row"><span>买家</span>{{ detail.buyerName }}（{{ detail.buyerPhone }}）</div>
      <div class="d-row"><span>收货地址</span>陕西省西安市 雁塔区 某某路 8 号</div>

      <div class="d-items">
        <div v-for="(item, i) in detail.items" :key="i" class="d-item">
          <div class="d-thumb" :style="{ backgroundImage: `url(${item.cover})` }" />
          <div class="d-info">
            <b>{{ item.name }}</b>
            <span>{{ item.spec }} · ×{{ item.qty }}</span>
          </div>
          <b>{{ money(item.price * item.qty) }}</b>
        </div>
      </div>

      <div class="d-row"><span>商品合计</span>{{ money(detail.itemsAmount ?? detail.amount) }}</div>
      <div class="d-row" v-if="Number(detail.discount) > 0"><span>优惠</span><b style="color: var(--brand)">-{{ money(detail.discount) }}</b></div>
      <div class="d-row"><span>运费</span>¥0</div>
      <div class="d-row"><span>实付金额</span><b style="color: var(--brand); font-size: 16px">{{ money(detail.amount) }}</b></div>

      <div class="form-actions" style="margin-top: 22px">
        <button v-if="detail.status === '待发货'" class="btn-primary" @click="ship(detail)">发货</button>
        <button v-else-if="detail.status === '待付款'" class="btn-primary" @click="urge(detail)">催付</button>
        <button class="btn-ghost del-order" @click="removeOrder(detail)">删除订单</button>
        <button class="btn-ghost" @click="detail = null">关闭</button>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.order-tabs a b {
  font-weight: 500;
}
.del-order:hover {
  border-color: var(--red);
  color: var(--red);
}
</style>
