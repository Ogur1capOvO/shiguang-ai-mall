import { defineStore } from 'pinia'
import { adminLogin } from '@/api/authApi'

const TOKEN_KEY = 'sg_admin_token'
const USER_KEY = 'sg_admin_user'

/** 记住登录态 → localStorage；否则 → sessionStorage（关闭标签页即失效） */
function pickStorage(remember) {
  return remember ? localStorage : sessionStorage
}

function readToken() {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY) || ''
}

function readUser() {
  const raw = localStorage.getItem(USER_KEY) || sessionStorage.getItem(USER_KEY)
  try {
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

/**
 * 后台登录态
 * 真正的账号校验在服务端（server/routes/auth.js），这里只负责存取票据与用户信息
 */
export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: readToken(),
    user: readUser()
  }),

  getters: {
    isLogged: (state) => Boolean(state.token),
    displayName: (state) => state.user?.name || '管理员',
    /** 可进入后台的角色：超级管理员与普通管理员 */
    isAdmin: (state) => ['admin', 'super_admin'].includes(state.user?.role),
    /** 账号管理 / 审计日志等超管专属能力 */
    isSuperAdmin: (state) => state.user?.role === 'super_admin'
  },

  actions: {
    /** @param {{ account:string, password:string, remember?:boolean }} payload */
    async login({ account, password, remember = true }) {
      const res = await adminLogin({ account, password })
      const store = pickStorage(remember)
      store.setItem(TOKEN_KEY, res.token)
      store.setItem(USER_KEY, JSON.stringify(res.user))
      // 清掉另一种存储，避免两处 token 打架
      const other = remember ? sessionStorage : localStorage
      other.removeItem(TOKEN_KEY)
      other.removeItem(USER_KEY)

      this.token = res.token
      this.user = res.user
      return res
    },

    logout() {
      ;[localStorage, sessionStorage].forEach((store) => {
        store.removeItem(TOKEN_KEY)
        store.removeItem(USER_KEY)
      })
      this.token = ''
      this.user = null
    }
  }
})
