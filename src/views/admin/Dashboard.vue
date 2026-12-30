<script setup>
/**
 * 后台 · 数据概览
 * 设计稿里的 KPI / 折线 / 环形 / 待处理订单 / 热销 Top5 全部接到 mock 数据
 */
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import LineChart from '@/components/admin/LineChart.vue'
import DonutChart from '@/components/admin/DonutChart.vue'
import { getDashboard } from '@/api/dashboardApi'
import { money, stockLevel } from '@/utils/format'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const loading = ref(true)
const data = ref(null)
const chartMode = ref('amount') // amount | orders

onMounted(async () => {
  try {
    data.value = await getDashboard(auth.token)
  } catch (e) {
    data.value = { kpis: [], trend: [], categoryShare: [], pending: [], top: [], weekAmount: 0 }
  } finally {
    loading.value = false
  }
})

const kpis = computed(() =>
  (data.value?.kpis || []).map((k) => ({
    ...k,
    display: k.unit === '¥' ? money(k.value) : k.value.toLocaleString('zh-CN')
  }))
)

const trend = computed(() => data.value?.trend || [])

function tagOf(status) {
  return status === '待付款' ? 'red' : 'amber'
}

function stockTag(p) {
  const level = stockLevel(p.stock, p.offShelf)
  return { key: level.key === 'gray' ? 'gray' : level.key, text: level.text }
}

function goOrders(status) {
  router.push({ path: '/admin/orders', query: status ? { status } : {} })
}
</script>

<template>
  <!-- KPI -->
  <div class="kpis">
    <template v-if="loading">
      <div v-for="i in 4" :key="i" class="kpi sk" style="height: 84px" />
    </template>
    <div v-for="k in kpis" v-else :key="k.label" class="kpi">
      <div class="kpi-icon" :class="k.tone">{{ k.icon }}</div>
      <div>
        <span>{{ k.label }}</span>
        <b>{{ k.display }}</b>
        <em :class="{ warn: k.tone === 'a' }">{{ k.trend }}</em>
      </div>
    </div>
  </div>

  <div v-if="loading" class="dash-grid">
    <div class="panel span2 sk" />
    <div class="panel sk" />
    <div class="panel sk" />
    <div class="panel span2 sk" />
  </div>

  <div v-else class="dash-grid">
    <!-- 销售趋势 -->
    <div class="panel span2">
      <div class="panel-head">
        <h3>销售趋势（近 14 天）</h3>
        <div class="seg">
          <span :class="{ on: chartMode === 'amount' }" @click="chartMode = 'amount'">销售额</span>
          <span :class="{ on: chartMode === 'orders' }" @click="chartMode = 'orders'">订单量</span>
        </div>
      </div>
      <LineChart :data="trend" :mode="chartMode" />
    </div>

    <!-- 分类占比 -->
    <div class="panel">
      <div class="panel-head"><h3>分类销售占比</h3></div>
      <DonutChart
        :items="data.categoryShare"
        :center-value="money(data.weekAmount)"
        center-label="本周销售"
      />
    </div>

    <!-- 待处理订单 -->
    <div class="panel">
      <div class="panel-head">
        <h3>待处理订单</h3>
        <a @click="goOrders()">查看全部</a>
      </div>
      <ul class="mini-orders">
        <li v-for="o in data.pending" :key="o.orderNo" @click="goOrders(o.status)">
          <div class="mo-thumb" :style="{ backgroundImage: `url(${o.thumb})` }" />
          <div class="mo-info">
            <b>{{ o.name }}</b>
            <span>{{ o.orderNo }}</span>
          </div>
          <span class="tag" :class="tagOf(o.status)">{{ o.status }}</span>
        </li>
      </ul>
    </div>

    <!-- 热销 Top5 -->
    <div class="panel span2">
      <div class="panel-head">
        <h3>热销商品 Top 5</h3>
        <a @click="router.push('/admin/products')">商品管理</a>
      </div>
      <table class="mini-table">
        <thead>
          <tr>
            <th>商品</th>
            <th>销量</th>
            <th>销售额</th>
            <th>库存</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in data.top" :key="p.id">
            <td>
              <div class="cell-prod">
                <div class="mo-thumb" :style="{ backgroundImage: `url(${p.cover})` }" />
                {{ p.name }}
              </div>
            </td>
            <td>{{ p.sales.toLocaleString('zh-CN') }}</td>
            <td>{{ money(p.amount) }}</td>
            <td>
              <span class="tag" :class="stockTag(p).key">{{ stockTag(p).text }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.kpi em.warn {
  color: var(--amber);
}
.mini-orders li {
  cursor: pointer;
}
.panel-head a {
  cursor: pointer;
}
.seg span {
  cursor: pointer;
}
</style>
