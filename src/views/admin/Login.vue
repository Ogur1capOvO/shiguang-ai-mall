<script setup>
/**
 * 后台 · 管理员登录
 * 设计稿：右侧登录卡 + 左侧品牌区（含两块经营数据浮层）
 * 相对设计稿的改动：输入框可编辑、密码可切换明文、校验、loading、错误提示、记住登录态
 */
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import { useAuthStore } from '@/stores/auth'
import { getLoginSummary } from '@/api/dashboardApi'
import { money } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const form = reactive({
  account: '',
  password: '',
  remember: true
})

const showPwd = ref(false)
const loading = ref(false)
const errMsg = ref('')
const summary = ref({ todayAmount: '', orderRate: '' })


onMounted(async () => {
  const res = await getLoginSummary()
  summary.value = {
    todayAmount: money(res.todayAmount),
    orderRate: `${res.orderRate}%`
  }
})

function validate() {
  const account = form.account.trim()
  if (!account) return '请输入管理账号'
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(account)) return '账号格式不正确，请输入邮箱'
  if (!form.password) return '请输入密码'
  if (form.password.length < 6) return '密码至少 6 位'
  return ''
}

async function submit() {
  if (loading.value) return
  errMsg.value = validate()
  if (errMsg.value) return

  loading.value = true
  try {
    await auth.login({
      account: form.account.trim(),
      password: form.password,
      remember: form.remember
    })
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/admin/dashboard'
    router.replace(redirect)
  } catch (e) {
    errMsg.value = e?.message || '登录失败，请稍后再试'
  } finally {
    loading.value = false
  }
}


function onForgot() {
  errMsg.value = ''
  alert('演示环境：请联系平台运维开通或重置管理员权限。')
}
</script>

<template>
  <div class="scr-admin login">
    <!-- 左：品牌区 -->
    <div class="login-left">
      <div class="brand-mark"><span class="dot" /></div>
      <h1 class="brand-name">拾光市集</h1>
      <p class="brand-tag">SHIGUANG MARKET · 运营管理中心</p>

      <div class="login-hero">
        <div class="hero-orbit" />
        <div class="hero-chip chip-1">
          今日销售额 <b>{{ summary.todayAmount || '—' }}</b>
        </div>
        <div class="hero-chip chip-2">
          订单处理 <b>{{ summary.orderRate || '—' }}</b>
        </div>
      </div>

      <p class="login-quote">让每一次开箱，都值得期待。</p>
    </div>

    <!-- 右：登录卡 -->
    <div class="login-right">
      <form class="login-card" novalidate @submit.prevent="submit">
        <div class="lc-head">
          <h2>管理员登录</h2>
          <p>欢迎回来，请输入您的管理账号</p>
        </div>

        <label class="field">
          <span class="f-label">账号</span>
          <div class="f-input" :class="{ err: errMsg && !form.account.trim() }">
            <Icon name="user" />
            <input
              v-model="form.account"
              type="text"
              inputmode="email"
              autocomplete="username"
              placeholder="请输入邮箱账号"
              @input="errMsg = ''"
            >
          </div>
        </label>

        <label class="field">
          <span class="f-label">密码</span>
          <div class="f-input" :class="{ err: errMsg && !!form.account.trim() }">
            <Icon name="lock" />
            <input
              v-model="form.password"
              :type="showPwd ? 'text' : 'password'"
              autocomplete="current-password"
              placeholder="请输入登录密码"
              @input="errMsg = ''"
            >
            <button
              type="button"
              class="eye"
              :title="showPwd ? '隐藏密码' : '显示密码'"
              @click="showPwd = !showPwd"
            >
              <Icon :name="showPwd ? 'eye-off' : 'eye'" />
            </button>
          </div>
        </label>

        <p v-if="errMsg" class="login-err">{{ errMsg }}</p>

        <div class="lc-row">
          <button type="button" class="check" @click="form.remember = !form.remember">
            <span class="ck" :class="{ on: form.remember }" />记住登录状态
          </button>
          <button type="button" class="forgot" @click="onForgot">忘记密码？</button>
        </div>

        <button type="submit" class="btn-primary btn-lg" :disabled="loading">
          {{ loading ? '登录中…' : '登 录' }}
        </button>

        <div class="lc-hint">
          账号由平台运维统一开通 · 连续登录失败会被临时锁定<br>
          如遇账号异常请联系平台运维
        </div>

        <!-- 两端切换入口：后台登录 ⇄ 商城 -->
        <div class="switch-end">
          <router-link to="/">← 前往商城首页</router-link>
          <span class="dot-sep">·</span>
          <router-link to="/login">买家登录</router-link>
        </div>
      </form>
    </div>
  </div>
</template>

<style scoped>
/* ---- 让设计稿里的静态输入框变成可交互表单 ---- */
.f-input {
  transition: border-color 0.15s, background 0.15s;
}
.f-input:focus-within {
  border-color: var(--brand);
  background: #fff;
}
.f-input.err {
  border-color: var(--red);
  background: #fffafa;
}
.f-input input {
  color: var(--ink);
}
.f-input input::placeholder {
  color: #b9b5ad;
}

.eye {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  padding: 0;
  color: var(--mut);
  border-radius: 5px;
}
.eye svg {
  width: 16px;
  height: 16px;
}
.eye:hover {
  color: var(--brand);
  background: var(--brand-soft);
}

.login-err {
  margin: -6px 0 14px;
  font-size: 12px;
  color: var(--red);
  background: var(--red-bg);
  border-radius: 8px;
  padding: 8px 12px;
}

.check {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--ink-2);
  cursor: pointer;
  padding: 0;
}

.forgot {
  font-size: 13px;
  color: var(--brand);
  cursor: pointer;
  padding: 0;
}
.forgot:hover {
  text-decoration: underline;
}

.lc-hint b {
  color: var(--ink-2);
  font-weight: 600;
}
.fill-btn {
  margin-left: 6px;
  font-size: 12px;
  color: var(--brand);
  padding: 0;
}
.fill-btn:hover {
  text-decoration: underline;
}

/* 两端切换入口 */
.switch-end {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--line);
  font-size: 12px;
}
.switch-end a {
  color: var(--mut);
}
.switch-end a:hover {
  color: var(--brand);
}
.dot-sep {
  color: #D5D1C9;
}
</style>
