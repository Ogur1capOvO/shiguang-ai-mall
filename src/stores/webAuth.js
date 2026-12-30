import { defineStore } from 'pinia'
import { register as registerApi, userLogin } from '@/api/authApi'

const TOKEN_KEY = 'sg_web_token'
const USER_KEY = 'sg_web_user'

function readUser() {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

/**
 * 用户端（买家）登录态
 * 与后台登录完全独立：不同的 token key，服务端按 role 校验
 */
export const useWebAuthStore = defineStore('webAuth', {
  state: () => ({
    token: localStorage.getItem(TOKEN_KEY) || '',
    user: readUser()
  }),

  getters: {
    isLogged: (state) => Boolean(state.token),
    displayName: (state) => state.user?.name || '访客'
  },

  actions: {
    persist(res) {
      localStorage.setItem(TOKEN_KEY, res.token)
      localStorage.setItem(USER_KEY, JSON.stringify(res.user))
      this.token = res.token
      this.user = res.user
    },

    /** 买家登录 */
    async login({ account, password }) {
      const res = await userLogin({ account, password })
      this.persist(res)
      return res
    },

    /** 买家注册（新建账号），成功后直接为登录态 */
    async register({ account, password, name }) {
      const res = await registerApi({ account, password, name })
      this.persist(res)
      return res
    },

    logout() {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      this.token = ''
      this.user = null
    }
  }
})
