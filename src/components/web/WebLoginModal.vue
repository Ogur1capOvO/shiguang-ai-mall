<script setup>
/**
 * 用户端登录弹窗（真实后端）
 * - 支持「登录」和「注册」两种模式：注册即新建买家账号，成功后直接登录态
 * - 顶栏「登录」「去结算」、访问 /mine、/login 都会打开它
 */
import { reactive, ref } from 'vue'
import Icon from '@/components/base/Icon.vue'
import { useUiStore } from '@/stores/ui'
import { useWebAuthStore } from '@/stores/webAuth'
import { useCartStore } from '@/stores/cart'
import { useRouter } from 'vue-router'

const ui = useUiStore()
const webAuth = useWebAuthStore()
const cart = useCartStore()
const router = useRouter()

const mode = ref('login') // login | register
const loading = ref(false)
const errMsg = ref('')

const form = reactive({
  account: '',
  password: '',
  name: ''
})

function close() {
  if (loading.value) return
  ui.closeLogin()
  errMsg.value = ''
}

function switchMode(next) {
  if (loading.value || mode.value === next) return
  mode.value = next
  errMsg.value = ''
  form.account = ''
  form.password = ''
  form.name = ''
}

async function submit() {
  if (loading.value) return
  errMsg.value = ''

  // 前端先做一遍轻校验，文案与后端保持一致
  if (!form.account.trim()) return (errMsg.value = mode.value === 'login' ? '请输入手机号' : '请输入邮箱或 11 位手机号')
  const acc = form.account.trim()
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(acc) && !/^1\d{10}$/.test(acc)) {
    return (errMsg.value = '请输入正确的手机号或邮箱')
  }
  if (form.password.length < 6) return (errMsg.value = '密码至少 6 位')
  if (mode.value === 'register' && !form.name.trim()) return (errMsg.value = '请填写昵称')

  loading.value = true
  try {
    if (mode.value === 'login') {
      await webAuth.login({ account: form.account.trim(), password: form.password })
    } else {
      await webAuth.register({
        account: form.account.trim(),
        password: form.password,
        name: form.name.trim()
      })
    }

    // 登录/注册后把游客购物车合并到账号
    await cart.mergeGuestCart()

    ui.closeLogin()
    ui.toast(mode.value === 'login' ? `欢迎回来，${webAuth.displayName}` : `账号已创建，欢迎你 ${webAuth.displayName}`)

    const intent = ui.consumeIntent()
    if (intent === 'settle') ui.toast('已在结算页为你锁定当前价格（演示）', 'warn')
    if (intent === 'mine') router.push('/mine')
    // 需要登录的页面被拦截时，登录后回到原来的地址（如 /orders、/orders/xxx）
    else if (typeof intent === 'string' && intent.startsWith('/')) router.push(intent)
  } catch (e) {
    errMsg.value = e?.message || '操作失败，请重试'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="modal-mask" @click.self="close">
    <form class="modal-card" novalidate @submit.prevent="submit">
      <button type="button" class="modal-close" aria-label="关闭" @click="close">
        <Icon name="close" />
      </button>

      <div class="mode-tabs">
        <button type="button" :class="{ on: mode === 'login' }" @click="switchMode('login')">登录</button>
        <button type="button" :class="{ on: mode === 'register' }" @click="switchMode('register')">注册</button>
      </div>

      <h2>{{ mode === 'login' ? '登录拾光市集' : '注册买家账号' }}</h2>
      <p class="modal-sub">
        {{ mode === 'login' ? '登录后可同步购物车、查看订单与优惠券' : '账号将写入服务端数据库，注册后自动登录' }}
      </p>

      <label class="field">
        <span class="f-label">{{ mode === 'login' ? '手机号 / 邮箱' : '邮箱或 11 位手机号' }}</span>
        <div class="f-input">
          <Icon name="user" />
          <input
            v-model="form.account"
            :inputmode="mode === 'login' ? 'numeric' : 'text'"
            placeholder="手机号或邮箱"
            @input="errMsg = ''"
          >
        </div>
      </label>

      <label v-if="mode === 'register'" class="field">
        <span class="f-label">昵称</span>
        <div class="f-input">
          <Icon name="star" />
          <input v-model="form.name" placeholder="如：林小满" @input="errMsg = ''">
        </div>
      </label>

      <label class="field">
        <span class="f-label">密码</span>
        <div class="f-input">
          <Icon name="lock" />
          <input
            v-model="form.password"
            type="password"
            placeholder="至少 6 位"
            @input="errMsg = ''"
          >
        </div>
      </label>

      <p v-if="errMsg" class="modal-err">{{ errMsg }}</p>

      <button type="submit" class="btn-primary btn-lg" :disabled="loading">
        {{ loading ? (mode === 'login' ? '登录中…' : '注册中…') : mode === 'login' ? '登 录' : '注册并登录' }}
      </button>

      <p class="modal-hint">
        还没有账号？点上方「注册」即可创建买家账号<br>
        管理员请从页脚「商家登录」进入后台
      </p>
    </form>
  </div>
</template>

<style scoped>
.mode-tabs {
  display: flex;
  gap: 4px;
  background: #f5f3ee;
  border-radius: 10px;
  padding: 4px;
  margin-bottom: 18px;
}
.mode-tabs button {
  flex: 1;
  padding: 8px 0;
  border-radius: 8px;
  font-size: 13px;
  color: var(--mut);
  background: none;
  border: none;
}
.mode-tabs button.on {
  background: #fff;
  color: var(--brand);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
}
</style>
