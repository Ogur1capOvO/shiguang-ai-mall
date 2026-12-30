<script setup>
/**
 * 后台 · 用户管理
 * 会员列表：搜索（顶栏）/ 等级筛选 / 分页 / 启停用 / 详情抽屉
 */
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import DPagination from '@/components/base/DPagination.vue'
import { getMembers, toggleMemberStatus } from '@/api/memberApi'
import { money } from '@/utils/format'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const auth = useAuthStore()

/** 会员等级是固定枚举 */
const levels = ['普通会员', '白银会员', '黄金会员', '钻石会员']

const loading = ref(true)
const result = ref({ list: [], total: 0, page: 1, pages: 1, size: 8, levels: [], summary: {} })
const detail = ref(null)

const level = computed(() => String(route.query.level || ''))
const page = computed(() => Number(route.query.page || 1))
const keyword = computed(() => String(route.query.keyword || ''))

async function load() {
  loading.value = true
  result.value = await getMembers(auth.token, { keyword: keyword.value, level: level.value, page: page.value, size: 8 })
  loading.value = false
}

watch(() => route.fullPath, load, { immediate: true })

function setQuery(patch) {
  const next = { ...route.query, ...patch }
  if (!('page' in patch)) delete next.page
  Object.keys(next).forEach((k) => {
    if (next[k] === '' || next[k] === undefined || next[k] === null) delete next[k]
  })
  router.push({ path: '/admin/users', query: next })
}

function levelTag(l) {
  return (
    {
      钻石会员: 'red',
      黄金会员: 'amber',
      白银会员: 'blue',
      普通会员: 'gray'
    }[l] || 'gray'
  )
}

async function toggleStatus(user) {
  const res = await toggleMemberStatus(auth.token, user.id)
  ui.toast(`${user.name} 已${res.status === '正常' ? '恢复正常' : '禁用'}`)
  if (detail.value?.id === user.id) detail.value.status = res.status
  load()
}
</script>

<template>
  <!-- 筛选条 -->
  <div class="filter-bar">
    <div class="f-group">
      <select class="select" :value="level" @change="setQuery({ level: $event.target.value })">
        <option value="">全部等级</option>
        <option v-for="l in levels" :key="l" :value="l">{{ l }}</option>
      </select>
    </div>
    <button class="f-reset" @click="router.push('/admin/users')">重置</button>
    <div class="f-spacer" />
    <span class="f-note">
      共 <b>{{ result.summary.total }}</b> 位会员 · 已禁用 {{ result.summary.disabled }} 位 ·
      累计消费 {{ money(result.summary.spent) }}
      <template v-if="keyword">（搜索「{{ keyword }}」）</template>
    </span>
  </div>

  <table class="data-table">
    <thead>
      <tr>
        <th>会员</th>
        <th>手机号</th>
        <th>等级</th>
        <th>订单数</th>
        <th>累计消费</th>
        <th>注册时间</th>
        <th>状态</th>
        <th>操作</th>
      </tr>
    </thead>
    <tbody>
      <template v-if="loading">
        <tr v-for="i in 6" :key="`sk-${i}`">
          <td colspan="8"><div class="sk sk-line" style="width: 75%" /></td>
        </tr>
      </template>

      <tr v-else-if="!result.list.length">
        <td colspan="8">
          <div class="empty">
            <div class="empty-ico"><Icon name="users" /></div>
            没有符合条件的会员
            <a @click="router.push('/admin/users')">清空筛选</a>
          </div>
        </td>
      </tr>

      <template v-else>
        <tr v-for="m in result.list" :key="m.id">
          <td>
            <div class="cell-prod">
              <span class="u-avatar">{{ m.avatar }}</span>
              <div>
                <b>{{ m.name }}</b>
                <span class="sub">ID: {{ m.id }} · 成长值 {{ m.growth.toLocaleString('zh-CN') }}</span>
              </div>
            </div>
          </td>
          <td>{{ m.phone }}</td>
          <td><span class="tag" :class="levelTag(m.level)">{{ m.level }}</span></td>
          <td>{{ m.orderCount }}</td>
          <td><b>{{ money(m.spent) }}</b></td>
          <td>{{ m.createdAt }}</td>
          <td>
            <span class="tag" :class="m.status === '正常' ? 'green' : 'gray'">{{ m.status }}</span>
          </td>
          <td>
            <span class="ops">
              <i @click="detail = m">详情</i>
              <i :class="{ del: m.status === '正常' }" @click="toggleStatus(m)">
                {{ m.status === '正常' ? '禁用' : '启用' }}
              </i>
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

  <!-- 会员详情 -->
  <div v-if="detail" class="drawer-mask" @click.self="detail = null">
    <aside class="drawer">
      <div class="drawer-head">
        <h3>{{ detail.name }}</h3>
        <p class="d-sub">ID: {{ detail.id }} · {{ detail.phone }}</p>
        <button class="icon-btn d-close" @click="detail = null"><Icon name="close" /></button>
      </div>

      <div class="d-row"><span>会员等级</span><b><span class="tag" :class="levelTag(detail.level)">{{ detail.level }}</span></b></div>
      <div class="d-row"><span>账号状态</span><b><span class="tag" :class="detail.status === '正常' ? 'green' : 'gray'">{{ detail.status }}</span></b></div>
      <div class="d-row"><span>成长值</span>{{ detail.growth.toLocaleString('zh-CN') }}</div>
      <div class="d-row"><span>累计订单</span>{{ detail.orderCount ?? 0 }} 单</div>
      <div class="d-row"><span>累计消费</span><b>{{ money(detail.spent) }}</b></div>
      <div class="d-row"><span>注册时间</span>{{ detail.createdAt }}</div>
      <div class="d-row"><span>账号</span>{{ detail.phone }}</div>

      <div class="form-actions" style="margin-top: 22px">
        <button class="btn-primary" @click="toggleStatus(detail)">
          {{ detail.status === '正常' ? '禁用账号' : '恢复账号' }}
        </button>
        <button class="btn-ghost" @click="detail = null">关闭</button>
      </div>
    </aside>
  </div>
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
.u-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--brand-soft);
  color: var(--brand);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 600;
  flex-shrink: 0;
}
</style>
