<script setup>
/**
 * 用户端商品列表 / 搜索
 * 关键点：筛选、排序、页码全部同步到 URL query（可刷新、可回退、可分享）
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ProductCard from '@/components/web/ProductCard.vue'
import DPagination from '@/components/base/DPagination.vue'
import Icon from '@/components/base/Icon.vue'
import { getFilters, getProducts } from '@/api/shopApi'

const route = useRoute()
const router = useRouter()

const filters = ref({ categories: [], brands: [], services: [], priceRanges: [] })
const result = ref({ list: [], total: 0, page: 1, pages: 1 })
const loading = ref(true)
const viewMode = ref('grid') // grid | list

/** URL query 是唯一真相 */
const q = computed(() => ({
  keyword: String(route.query.keyword || ''),
  category: String(route.query.category || ''),
  price: String(route.query.price || ''),
  brand: String(route.query.brand || ''),
  service: String(route.query.service || ''),
  tag: String(route.query.tag || ''),
  sort: String(route.query.sort || 'all'),
  page: Number(route.query.page || 1)
}))

onMounted(async () => {
  filters.value = await getFilters()
})

async function load() {
  loading.value = true
  result.value = await getProducts({
    keyword: q.value.keyword,
    category: q.value.category,
    price: q.value.price,
    brand: q.value.brand,
    service: q.value.service,
    tag: q.value.tag,
    sort: q.value.sort,
    page: q.value.page,
    size: 8
  })
  loading.value = false
}

watch(() => route.fullPath, load, { immediate: true })

/** 改筛选：合并 query 并把页码重置到 1 */
function setQuery(patch) {
  const next = { ...route.query, ...patch }
  if (!('page' in patch)) delete next.page
  Object.keys(next).forEach((k) => {
    if (next[k] === '' || next[k] === undefined || next[k] === null) delete next[k]
  })
  router.push({ path: '/products', query: next })
}

function setPrice(value) {
  setQuery({ price: q.value.price === value ? '' : value })
}

const sortTabs = computed(() => [
  { key: 'all', label: '综合' },
  { key: 'sales', label: '销量' },
  {
    key: q.value.sort === 'price-desc' ? 'price-desc' : 'price-asc',
    label: '价格',
    arrow: q.value.sort === 'price-desc' ? '↑' : '↓',
    isPrice: true
  },
  { key: 'new', label: '新品' }
])

function clickSort(tab) {
  if (tab.isPrice) {
    setQuery({ sort: q.value.sort === 'price-asc' ? 'price-desc' : 'price-asc' })
    return
  }
  setQuery({ sort: tab.key === 'all' ? '' : tab.key })
}

const isSortActive = (tab) =>
  tab.isPrice ? q.value.sort.startsWith('price') : (q.value.sort || 'all') === tab.key

const crumbTitle = computed(() => {
  if (q.value.keyword) return `“${q.value.keyword}”`
  return q.value.category || '全部商品'
})

function resetAll() {
  router.push({ path: '/products' })
}
</script>

<template>
  <div class="crumb">
    <span @click="router.push('/')">首页</span> /
    <template v-if="q.category && q.keyword">
      <router-link :to="{ path: '/products', query: { category: q.category } }">{{ q.category }}</router-link> /
    </template>
    <b>{{ crumbTitle }}</b>
  </div>

  <main class="web-main list-main">
    <!-- 左侧筛选 -->
    <aside class="web-filter">
      <div class="wf-group">
        <h4>商品分类</h4>
        <a :class="{ on: !q.category }" @click="setQuery({ category: '' })">全部商品</a>
        <a
          v-for="c in filters.categories"
          :key="c.key"
          :class="{ on: q.category === c.name }"
          @click="setQuery({ category: c.name })"
        >
          {{ c.name }}
        </a>
      </div>

      <div class="wf-group">
        <h4>价格区间</h4>
        <a
          v-for="p in filters.priceRanges"
          :key="p.value"
          :class="{ on: q.price === p.value }"
          @click="setPrice(p.value)"
        >
          {{ p.label }}
        </a>
      </div>

      <div class="wf-group">
        <h4>品牌</h4>
        <a :class="{ on: !q.brand }" @click="setQuery({ brand: '' })">不限</a>
        <a
          v-for="b in filters.brands"
          :key="b"
          :class="{ on: q.brand === b }"
          @click="setQuery({ brand: q.brand === b ? '' : b })"
        >
          {{ b }}
        </a>
      </div>

      <div class="wf-group">
        <h4>服务</h4>
        <a
          v-for="s in filters.services"
          :key="s"
          :class="{ on: q.service === s }"
          @click="setQuery({ service: q.service === s ? '' : s })"
        >
          {{ s }}
        </a>
      </div>

      <button class="reset-btn" @click="resetAll">清空筛选条件</button>
    </aside>

    <!-- 右侧列表 -->
    <div class="list-main-r">
      <div class="list-toolbar">
        <div class="lt-tabs">
          <a
            v-for="tab in sortTabs"
            :key="tab.key"
            :class="{ active: isSortActive(tab) }"
            @click="clickSort(tab)"
          >
            {{ tab.label }} <span v-if="tab.arrow">{{ tab.arrow }}</span>
          </a>
        </div>
        <span class="lt-note">共找到 <b>{{ result.total }}</b> 件相关商品</span>
        <div class="lt-view">
          <span :class="{ on: viewMode === 'grid' }" title="网格" @click="viewMode = 'grid'">▦</span>
          <span :class="{ on: viewMode === 'list' }" title="列表" @click="viewMode = 'list'">☰</span>
        </div>
      </div>

      <div v-if="loading" class="grid web-grid list-grid">
        <div v-for="i in 8" :key="i" class="sk-card">
          <div class="sk sk-img" />
          <div class="sk-body">
            <div class="sk sk-line" />
            <div class="sk sk-line short" />
          </div>
        </div>
      </div>

      <div v-else-if="!result.list.length" class="empty">
        <div class="empty-ico"><Icon name="search" /></div>
        没有找到符合条件的商品
        <a @click="resetAll">清空筛选条件</a>
      </div>

      <div v-else class="grid web-grid list-grid" :class="{ 'view-list': viewMode === 'list' }">
        <ProductCard v-for="p in result.list" :key="p.id" :product="p" />
      </div>

      <DPagination
        v-if="result.total > result.size"
        class="web-pg"
        :total="result.total"
        :page="result.page"
        :size="result.size"
        @update:page="(p) => setQuery({ page: p })"
      />
    </div>
  </main>
</template>

<style scoped>
.wf-group a {
  cursor: pointer;
}
.reset-btn {
  margin-top: 16px;
  font-size: 13px;
  color: var(--mut);
  text-align: left;
  padding: 8px 0;
}
.reset-btn:hover {
  color: var(--brand);
}
.lt-tabs a {
  cursor: pointer;
}
.lt-view span {
  cursor: pointer;
}
</style>
