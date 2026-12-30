<script setup>
/**
 * 后台 · 审计日志（仅超级管理员）
 * 展示后台写操作留痕：谁在什么时候调用了哪个接口、结果状态与耗时
 */
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import DPagination from '@/components/base/DPagination.vue'
import { listAuditLogs } from '@/api/auditApi'
import { ApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const auth = useAuthStore()

const loading = ref(true)
const result = ref({ list: [], total: 0, page: 1, pages: 1, size: 8, summary: {} })

const keyword = computed(() => String(route.query.keyword || ''))
const method = computed(() => String(route.query.method || ''))
const status = computed(() => String(route.query.status || ''))
const startDate = computed(() => String(route.query.startDate || ''))
const endDate = computed(() => String(route.query.endDate || ''))
const page = computed(() => Number(route.query.page || 1))

/** 统一错误处理：票据失效就踢回登录页 */
function handleError(e) {
  if (e instanceof ApiError && e.status === 401) {
    ui.toast('登录状态已失效，请重新登录', 'warn')
    auth.logout()
    router.replace({ name: 'admin-login' })
    return
  }
  ui.toast(e?.message || '操作失败，请稍后再试', 'warn')
}

async function load() {
  loading.value = true
  try {
    result.value = await listAuditLogs(auth.token, {
      keyword: keyword.value,
      method: method.value,
      status: status.value,
      startDate: startDate.value,
      endDate: endDate.value,
      page: page.value,
      size: 8
    })
  } catch (e) {
    handleError(e)
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(() => route.fullPath, load)

function setQuery(patch) {
  const next = { ...route.query, ...patch }
  if (!('page' in patch)) delete next.page
  Object.keys(next).forEach((k) => {
    if (next[k] === '' || next[k] === undefined || next[k] === null) delete next[k]
  })
  router.push({ path: '/admin/audit-logs', query: next })
}

function fmtTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}

function methodTag(value) {
  if (value === 'DELETE') return 'red'
  if (value === 'POST') return 'blue'
  return 'amber'
}

const statusTag = (value) => (Number(value) < 400 ? 'green' : 'red')
</script>

<template>
  <div class="filter-bar">
    <div class="f-group">
      <select class="select" :value="method" @change="setQuery({ method: $event.target.value })">
        <option value="">全部方法</option>
        <option value="POST">POST 新增</option>
        <option value="PUT">PUT 更新</option>
        <option value="PATCH">PATCH 变更</option>
        <option value="DELETE">DELETE 删除</option>
      </select>
      <select class="select" :value="status" @change="setQuery({ status: $event.target.value })">
        <option value="">全部状态</option>
        <option value="200">200 成功</option>
        <option value="400">400 参数错误</option>
        <option value="401">401 未登录</option>
        <option value="403">403 无权限</option>
        <option value="404">404 不存在</option>
        <option value="500">500 服务器错误</option>
      </select>
      <label class="f-date">
        <span>从</span>
        <input
          class="select"
          type="date"
          :value="startDate"
          @change="setQuery({ startDate: $event.target.value })"
        >
      </label>
      <label class="f-date">
        <span>至</span>
        <input
          class="select"
          type="date"
          :value="endDate"
          @change="setQuery({ endDate: $event.target.value })"
        >
      </label>
    </div>
    <button class="f-reset" @click="router.push('/admin/audit-logs')">重置</button>
    <div class="f-spacer" />
    <span class="f-note">
      共 <b>{{ result.summary.total ?? 0 }}</b> 条记录 · 成功 {{ result.summary.success ?? 0 }} ·
      失败 {{ result.summary.failed ?? 0 }}
      <template v-if="keyword">（搜索「{{ keyword }}」）</template>
    </span>
  </div>

  <table class="data-table">
    <thead>
      <tr>
        <th>时间</th>
        <th>操作人</th>
        <th>方法</th>
        <th>接口路径</th>
        <th>状态</th>
        <th>IP</th>
        <th>耗时</th>
      </tr>
    </thead>
    <tbody>
      <template v-if="loading">
        <tr v-for="i in 5" :key="`sk-${i}`">
          <td colspan="7"><div class="sk sk-line" style="width: 70%" /></td>
        </tr>
      </template>

      <tr v-else-if="!result.list.length">
        <td colspan="7">
          <div class="empty">
            <div class="empty-ico"><Icon name="clock" /></div>
            暂无审计记录
            <a @click="router.push('/admin/audit-logs')">清空筛选</a>
          </div>
        </td>
      </tr>

      <template v-else>
        <tr v-for="row in result.list" :key="row.id">
          <td>{{ fmtTime(row.createdAt) }}</td>
          <td>
            <div class="cell-prod">
              <span class="u-avatar">{{ (row.name || row.account || '?').slice(0, 1) }}</span>
              <div>
                <b>{{ row.name || '未知账号' }}</b>
                <span class="sub">{{ row.account || '—' }}</span>
              </div>
            </div>
          </td>
          <td><span class="tag" :class="methodTag(row.method)">{{ row.method }}</span></td>
          <td class="path-cell">{{ row.path }}</td>
          <td><span class="tag" :class="statusTag(row.status)">{{ row.status }}</span></td>
          <td>{{ row.ip || '—' }}</td>
          <td>{{ row.costMs }} ms</td>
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
.f-date {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--mut);
}
.f-date .select {
  width: 148px;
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
.path-cell {
  font-family: ui-monospace, Consolas, monospace;
  font-size: 12px;
  color: var(--ink);
  max-width: 280px;
  word-break: break-all;
}
</style>
