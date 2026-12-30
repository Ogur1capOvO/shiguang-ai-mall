<script setup>
/**
 * 后台 · 账号管理（真实后端 + SQLite）
 * 仅超级管理员可见：可新建账号、改角色、重置密码、停用/启用、删除账号
 * 护栏由后端兜底：不能操作自己、不能动掉最后一个超管 / 管理员
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import DPagination from '@/components/base/DPagination.vue'
import {
  createAccount,
  deleteAccount,
  listAccounts,
  resetAccountPassword,
  setAccountRole,
  setAccountStatus
} from '@/api/accountsApi'
import { ApiError } from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const auth = useAuthStore()

const loading = ref(true)
const result = ref({ list: [], total: 0, page: 1, pages: 1, size: 8, summary: {} })

const role = computed(() => String(route.query.role || ''))
const keyword = computed(() => String(route.query.keyword || ''))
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
    result.value = await listAccounts(auth.token, {
      keyword: keyword.value,
      role: role.value,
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
  router.push({ path: '/admin/accounts', query: next })
}

const isSelf = (row) => row.id === auth.user?.id
/** 库里只剩一个超管时，禁止删除 / 停用 / 降级 */
const superCount = computed(() => Number(result.value.summary?.supers ?? 0))
const isLastSuper = (row) => row.role === 'super_admin' && superCount.value <= 1

/* ---------------- 新建账号 ---------------- */
const creating = ref(false)
const saving = ref(false)
const errMsg = ref('')
const form = reactive({ account: '', name: '', password: '', role: 'user', phone: '' })

function openCreate() {
  creating.value = true
  Object.assign(form, { account: '', name: '', password: '', role: 'user', phone: '' })
  errMsg.value = ''
}

function closeModal() {
  if (saving.value) return
  creating.value = false
  errMsg.value = ''
}

async function save() {
  if (saving.value) return
  errMsg.value = ''
  if (!form.account.trim()) return (errMsg.value = '请填写登录账号（邮箱或手机号）')
  if (form.password.length < 6) return (errMsg.value = '密码至少 6 位')
  if (!form.name.trim()) return (errMsg.value = '请填写账号名称')

  saving.value = true
  try {
    const created = await createAccount(auth.token, {
      account: form.account.trim(),
      password: form.password,
      name: form.name.trim(),
      role: form.role,
      phone: form.phone.trim()
    })
    creating.value = false
    ui.toast(`账号「${created.account}」创建成功`)
    load()
  } catch (e) {
    errMsg.value = e?.message || '创建失败'
    if (e instanceof ApiError && e.status === 401) handleError(e)
  } finally {
    saving.value = false
  }
}

/* ---------------- 删除 / 启停 ---------------- */
async function remove(row) {
  if (isSelf(row)) {
    ui.toast('不能删除当前登录的账号', 'warn')
    return
  }
  if (isLastSuper(row)) {
    ui.toast('至少要保留一个超级管理员账号', 'warn')
    return
  }
  if (!window.confirm(`确定删除账号「${row.account}」吗？删除后该账号将无法登录。`)) return
  try {
    await deleteAccount(auth.token, row.id)
    ui.toast(`账号「${row.account}」已删除`)
    if (result.value.list.length === 1 && page.value > 1) setQuery({ page: page.value - 1 })
    else load()
  } catch (e) {
    handleError(e)
  }
}

async function toggleStatus(row) {
  const next = row.status === '正常' ? '已禁用' : '正常'
  if (next === '已禁用' && isLastSuper(row)) {
    ui.toast('至少要保留一个可用的超级管理员账号', 'warn')
    return
  }
  try {
    await setAccountStatus(auth.token, row.id, next)
    ui.toast(`「${row.account}」已${next === '已禁用' ? '停用' : '启用'}`)
    load()
  } catch (e) {
    handleError(e)
  }
}

/* ---------------- 改角色 ---------------- */
const roleEditing = ref(false)
const roleTarget = ref(null)
const roleValue = ref('user')
const roleSaving = ref(false)

function openRole(row) {
  if (isSelf(row)) return ui.toast('不能修改当前登录账号的角色', 'warn')
  if (isLastSuper(row)) return ui.toast('至少要保留一个超级管理员账号', 'warn')
  roleTarget.value = row
  roleValue.value = row.role
  roleEditing.value = true
}

async function saveRole() {
  if (roleSaving.value || !roleTarget.value) return
  if (roleValue.value === roleTarget.value.role) {
    roleEditing.value = false
    return
  }
  roleSaving.value = true
  try {
    const account = roleTarget.value.account
    await setAccountRole(auth.token, roleTarget.value.id, roleValue.value)
    ui.toast(`账号「${account}」角色已更新`)
    roleEditing.value = false
    load()
  } catch (e) {
    handleError(e)
  } finally {
    roleSaving.value = false
  }
}

/* ---------------- 重置密码 ---------------- */
const pwdEditing = ref(false)
const pwdTarget = ref(null)
const pwdValue = ref('')
const pwdSaving = ref(false)
const pwdError = ref('')

function openResetPwd(row) {
  if (isSelf(row)) return ui.toast('不能重置当前登录账号的密码', 'warn')
  pwdTarget.value = row
  pwdValue.value = ''
  pwdError.value = ''
  pwdEditing.value = true
}

async function savePwd() {
  if (pwdSaving.value || !pwdTarget.value) return
  pwdError.value = ''
  if (pwdValue.value.length < 6) return (pwdError.value = '新密码至少 6 位')
  pwdSaving.value = true
  try {
    const account = pwdTarget.value.account
    await resetAccountPassword(auth.token, pwdTarget.value.id, pwdValue.value)
    ui.toast(`账号「${account}」密码已重置，旧会话已失效`)
    pwdEditing.value = false
    load()
  } catch (e) {
    pwdError.value = e?.message || '重置失败'
  } finally {
    pwdSaving.value = false
  }
}

function roleTag(r) {
  if (r === 'super_admin') return 'red'
  return r === 'admin' ? 'amber' : 'blue'
}

function roleText(r) {
  if (r === 'super_admin') return '超级管理员'
  return r === 'admin' ? '管理员' : '买家'
}

const avatarOf = (row) => (row.name || row.account).slice(0, 1)
</script>

<template>
  <Teleport defer to="#tb-actions-extra">
    <button class="btn-primary" @click="openCreate">＋ 新建账号</button>
  </Teleport>

  <div class="filter-bar">
    <div class="f-group">
      <select class="select" :value="role" @change="setQuery({ role: $event.target.value })">
        <option value="">全部角色</option>
        <option value="super_admin">超级管理员</option>
        <option value="admin">管理员</option>
        <option value="user">买家</option>
      </select>
    </div>
    <button class="f-reset" @click="router.push('/admin/accounts')">重置</button>
    <div class="f-spacer" />
    <span class="f-note">
      共 <b>{{ result.summary.total ?? 0 }}</b> 个账号 · 超管 {{ result.summary.supers ?? 0 }} ·
      管理员 {{ result.summary.admins ?? 0 }} · 买家 {{ result.summary.users ?? 0 }} · 已停用
      {{ result.summary.disabled ?? 0 }}
      <template v-if="keyword">（搜索「{{ keyword }}」）</template>
    </span>
  </div>

  <table class="data-table">
    <thead>
      <tr>
        <th>账号</th>
        <th>角色</th>
        <th>手机号</th>
        <th>创建时间</th>
        <th>状态</th>
        <th>操作</th>
      </tr>
    </thead>
    <tbody>
      <template v-if="loading">
        <tr v-for="i in 5" :key="`sk-${i}`">
          <td colspan="6"><div class="sk sk-line" style="width: 70%" /></td>
        </tr>
      </template>

      <tr v-else-if="!result.list.length">
        <td colspan="6">
          <div class="empty">
            <div class="empty-ico"><Icon name="lock" /></div>
            没有符合条件的账号
            <a @click="router.push('/admin/accounts')">清空筛选</a>
          </div>
        </td>
      </tr>

      <template v-else>
        <tr v-for="row in result.list" :key="row.id">
          <td>
            <div class="cell-prod">
              <span class="u-avatar">{{ avatarOf(row) }}</span>
              <div>
                <b>
                  {{ row.name }}
                  <span v-if="isSelf(row)" class="self-tag">本人</span>
                </b>
                <span class="sub">{{ row.account }}</span>
              </div>
            </div>
          </td>
          <td><span class="tag" :class="roleTag(row.role)">{{ roleText(row.role) }}</span></td>
          <td>{{ row.phone || '—' }}</td>
          <td>{{ row.createdAt }}</td>
          <td>
            <span class="tag" :class="row.status === '正常' ? 'green' : 'gray'">{{ row.status }}</span>
          </td>
          <td>
            <span class="ops">
              <i @click="openRole(row)">改角色</i>
              <i @click="openResetPwd(row)">重置密码</i>
              <i @click="toggleStatus(row)">{{ row.status === '正常' ? '停用' : '启用' }}</i>
              <i class="del" @click="remove(row)">删除</i>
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

  <!-- 新建账号 -->
  <div v-if="creating" class="modal-mask" @click.self="closeModal">
    <form class="modal-card" novalidate @submit.prevent="save">
      <button type="button" class="modal-close" aria-label="关闭" @click="closeModal"><Icon name="close" /></button>
      <h2>新建账号</h2>
      <p class="modal-sub">账号写入数据库（MySQL），创建后即可用于登录</p>

      <label class="field">
        <span class="f-label">登录账号（邮箱或 11 位手机号）</span>
        <div class="f-input">
          <Icon name="user" />
          <input v-model="form.account" placeholder="staff@shiguang.com / 13900000001">
        </div>
      </label>

      <label class="field">
        <span class="f-label">账号名称</span>
        <div class="f-input">
          <Icon name="star" />
          <input v-model="form.name" placeholder="如：客服小王">
        </div>
      </label>

      <div class="field-row">
        <label class="field half">
          <span class="f-label">初始密码（≥6 位）</span>
          <div class="f-input">
            <Icon name="lock" />
            <input v-model="form.password" type="password" placeholder="至少 6 位">
          </div>
        </label>
        <label class="field half">
          <span class="f-label">角色</span>
          <div class="f-input">
            <Icon name="users" />
            <select v-model="form.role" class="role-select">
              <option value="user">买家</option>
              <option value="admin">管理员</option>
              <option value="super_admin">超级管理员</option>
            </select>
          </div>
        </label>
      </div>

      <label class="field">
        <span class="f-label">手机号（选填）</span>
        <div class="f-input">
          <Icon name="ticket" />
          <input v-model="form.phone" maxlength="11" placeholder="13900000001">
        </div>
      </label>

      <p v-if="errMsg" class="modal-err">{{ errMsg }}</p>

      <button type="submit" class="btn-primary btn-lg" :disabled="saving">
        {{ saving ? '创建中…' : '创 建' }}
      </button>
    </form>
  </div>

  <!-- 修改角色 -->
  <div v-if="roleEditing" class="modal-mask" @click.self="roleEditing = false">
    <form class="modal-card" novalidate @submit.prevent="saveRole">
      <button type="button" class="modal-close" aria-label="关闭" @click="roleEditing = false">
        <Icon name="close" />
      </button>
      <h2>修改角色</h2>
      <p class="modal-sub">账号「{{ roleTarget?.account }}」当前角色：{{ roleText(roleTarget?.role) }}</p>

      <label class="field">
        <span class="f-label">新角色</span>
        <div class="f-input">
          <Icon name="users" />
          <select v-model="roleValue" class="role-select">
            <option value="user">买家</option>
            <option value="admin">管理员</option>
            <option value="super_admin">超级管理员</option>
          </select>
        </div>
      </label>

      <button type="submit" class="btn-primary btn-lg" :disabled="roleSaving">
        {{ roleSaving ? '保存中…' : '保 存' }}
      </button>
    </form>
  </div>

  <!-- 重置密码 -->
  <div v-if="pwdEditing" class="modal-mask" @click.self="pwdEditing = false">
    <form class="modal-card" novalidate @submit.prevent="savePwd">
      <button type="button" class="modal-close" aria-label="关闭" @click="pwdEditing = false">
        <Icon name="close" />
      </button>
      <h2>重置密码</h2>
      <p class="modal-sub">
        账号「{{ pwdTarget?.account }}」重置后需要重新登录，所有旧会话立即失效
      </p>

      <label class="field">
        <span class="f-label">新密码（≥6 位）</span>
        <div class="f-input">
          <Icon name="lock" />
          <input v-model="pwdValue" type="password" placeholder="至少 6 位">
        </div>
      </label>

      <p v-if="pwdError" class="modal-err">{{ pwdError }}</p>

      <button type="submit" class="btn-primary btn-lg" :disabled="pwdSaving">
        {{ pwdSaving ? '重置中…' : '重 置' }}
      </button>
    </form>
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
.self-tag {
  margin-left: 6px;
  font-size: 11px;
  font-weight: 500;
  color: var(--brand);
  background: var(--brand-soft);
  border-radius: 5px;
  padding: 1px 6px;
}
.field-row {
  display: flex;
  gap: 12px;
}
.field-row .half {
  flex: 1;
}
.role-select {
  border: none;
  outline: none;
  background: transparent;
  font-size: 14px;
  color: var(--ink);
  width: 100%;
}
</style>
