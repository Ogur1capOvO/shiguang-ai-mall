<script setup>
/**
 * 后台 · 商品管理
 * 搜索 / 分类 / 状态 / 排序 + 分页 + 多选批量 + 上下架 + 删除
 * 筛选条件同步到 URL query，刷新和前进后退都不会丢
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import DCheck from '@/components/base/DCheck.vue'
import DPagination from '@/components/base/DPagination.vue'
import {
  batchDeleteProducts,
  batchShelfProducts,
  deleteProduct,
  getAdminProducts,
  getAllCategories,
  toggleProductShelf
} from '@/api/adminCatalogApi'
import { money } from '@/utils/format'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const auth = useAuthStore()

const loading = ref(true)
const result = ref({ list: [], total: 0, page: 1, pages: 1, size: 8, summary: {} })
const selected = ref(new Set())
const categories = ref([])
const statuses = ['在售', '低库存', '缺货', '已下架']

const q = computed(() => ({
  keyword: String(route.query.keyword || ''),
  categoryId: String(route.query.categoryId || ''),
  status: String(route.query.status || ''),
  sort: String(route.query.sort || ''),
  page: Number(route.query.page || 1)
}))

onMounted(async () => {
  categories.value = await getAllCategories(auth.token)
})

async function load() {
  loading.value = true
  result.value = await getAdminProducts(auth.token, {
    keyword: q.value.keyword,
    categoryId: q.value.categoryId,
    status: q.value.status,
    sort: q.value.sort,
    page: q.value.page,
    size: 8
  })
  // 清掉不在当前页的勾选
  const ids = new Set(result.value.list.map((p) => p.id))
  selected.value = new Set([...selected.value].filter((id) => ids.has(id)))
  loading.value = false
}

watch(() => route.fullPath, load, { immediate: true })

function setQuery(patch) {
  const next = { ...route.query, ...patch }
  if (!('page' in patch)) delete next.page
  Object.keys(next).forEach((k) => {
    if (next[k] === '' || next[k] === undefined || next[k] === null) delete next[k]
  })
  router.push({ path: '/admin/products', query: next })
}

/* ---------------- 多选 ---------------- */
const pageIds = computed(() => result.value.list.map((p) => p.id))
const allChecked = computed(() => pageIds.value.length > 0 && pageIds.value.every((id) => selected.value.has(id)))

function toggleRow(id) {
  const next = new Set(selected.value)
  next.has(id) ? next.delete(id) : next.add(id)
  selected.value = next
}

function toggleAll() {
  selected.value = allChecked.value ? new Set() : new Set(pageIds.value)
}

/* ---------------- 行操作 ---------------- */
async function toggleShelf(product) {
  const res = await toggleProductShelf(auth.token, product.id)
  ui.toast(`${product.name} 已${res.offShelf ? '下架' : '上架'}`)
  load()
}

async function removeProduct(product) {
  if (!window.confirm(`确定删除「${product.name}」吗？删除后不可恢复。`)) return
  await deleteProduct(auth.token, product.id)
  ui.toast('已删除商品')
  if (result.value.list.length === 1 && q.value.page > 1) setQuery({ page: q.value.page - 1 })
  else load()
}

async function batchShelf(offShelf) {
  const ids = [...selected.value]
  await batchShelfProducts(auth.token, ids, offShelf)
  ui.toast(`已${offShelf ? '下架' : '上架'} ${ids.length} 件商品`)
  selected.value = new Set()
  load()
}

async function batchDelete() {
  const ids = [...selected.value]
  if (!window.confirm(`确定删除选中的 ${ids.length} 件商品吗？`)) return
  await batchDeleteProducts(auth.token, ids)
  ui.toast(`已删除 ${ids.length} 件商品`)
  selected.value = new Set()
  load()
}

function editProduct(product) {
  router.push(`/admin/products/${product.id}/edit`)
}

function resetFilters() {
  router.push({ path: '/admin/products' })
}
</script>

<template>
  <Teleport defer to="#tb-actions-extra">
    <button class="btn-primary" @click="router.push('/admin/products/new')">＋ 新增商品</button>
  </Teleport>

  <!-- 筛选条 -->
  <div class="filter-bar">
    <div class="f-group">
      <select class="select" :value="q.categoryId" @change="setQuery({ categoryId: $event.target.value })">
        <option value="">全部分类</option>
        <option v-for="c in categories" :key="c.id" :value="String(c.id)">{{ c.name }}</option>
      </select>
    </div>
    <div class="f-group">
      <select class="select" :value="q.status" @change="setQuery({ status: $event.target.value })">
        <option value="">全部状态</option>
        <option v-for="s in statuses" :key="s" :value="s">{{ s }}</option>
      </select>
    </div>
    <div class="f-group">
      <select class="select" :value="q.sort" @change="setQuery({ sort: $event.target.value })">
        <option value="">排序：默认</option>
        <option value="sales">销量</option>
        <option value="price">价格</option>
        <option value="stock">库存从低到高</option>
      </select>
    </div>
    <button class="f-reset" @click="resetFilters">重置</button>
    <div class="f-spacer" />
    <span class="f-note">
      共筛选出 <b>{{ result.total }}</b> 条结果
      <template v-if="q.keyword">（关键词「{{ q.keyword }}」）</template>
      · 在售 {{ result.summary.onSale }} / {{ result.summary.total }}
    </span>
  </div>

  <!-- 批量操作条 -->
  <div v-if="selected.size" class="bulk-bar">
    已选 <b>{{ selected.size }}</b> 件商品
    <div class="bulk-actions">
      <button @click="batchShelf(false)">批量上架</button>
      <button @click="batchShelf(true)">批量下架</button>
      <button class="danger" @click="batchDelete">批量删除</button>
      <button @click="selected = new Set()">取消选择</button>
    </div>
  </div>

  <!-- 表格 -->
  <table class="data-table">
    <thead>
      <tr>
        <th style="width: 34px">
          <DCheck :model-value="allChecked" @update:model-value="toggleAll" />
        </th>
        <th>商品</th>
        <th>分类</th>
        <th>售价</th>
        <th>库存</th>
        <th>销量</th>
        <th>状态</th>
        <th>操作</th>
      </tr>
    </thead>
    <tbody>
      <template v-if="loading">
        <tr v-for="i in 6" :key="`sk-${i}`">
          <td><div class="sk" style="width: 17px; height: 17px" /></td>
          <td colspan="7"><div class="sk sk-line" style="width: 70%" /></td>
        </tr>
      </template>

      <tr v-else-if="!result.list.length">
        <td colspan="8">
          <div class="empty">
            <div class="empty-ico"><Icon name="search" /></div>
            没有符合条件的商品
            <a @click="resetFilters">重置筛选</a>
          </div>
        </td>
      </tr>

      <template v-if="!loading && result.list.length">
      <tr v-for="p in result.list" :key="p.id">
        <td><DCheck :model-value="selected.has(p.id)" @update:model-value="toggleRow(p.id)" /></td>
        <td>
          <div class="cell-prod">
            <div class="pd-thumb" :style="{ backgroundImage: `url(${p.cover})` }" />
            <div>
              <b>{{ p.name }}</b>
              <span class="sub">SKU: {{ p.sku }}</span>
            </div>
          </div>
        </td>
        <td>{{ p.category }}</td>
        <td><b>{{ money(p.price) }}</b></td>
        <td>
          <span v-if="p.stock <= 0" class="st-zero">{{ p.stock }}</span>
          <span v-else-if="p.stock < 100" class="st-low">{{ p.stock }}</span>
          <template v-else>{{ p.stock.toLocaleString('zh-CN') }}</template>
        </td>
        <td>{{ p.sales.toLocaleString('zh-CN') }}</td>
        <td><span class="tag" :class="p.statusInfo.key">{{ p.statusInfo.text }}</span></td>
        <td>
          <span class="ops">
            <i @click="editProduct(p)">编辑</i>
            <i @click="toggleShelf(p)">{{ p.offShelf ? '上架' : '下架' }}</i>
            <i class="del" @click="removeProduct(p)">删除</i>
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
</template>

<style scoped>
.f-reset {
  font-size: 13px;
  color: var(--mut);
  padding: 8px 4px;
}
.f-reset:hover {
  color: var(--brand);
}
.f-note b {
  color: var(--brand);
}
</style>
