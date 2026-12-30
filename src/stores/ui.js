import { defineStore } from 'pinia'

/**
 * 全局轻提示 + 用户端登录弹窗的状态
 * 组件里不要自己 alert，统一走这里
 */
let toastId = 0

export const useUiStore = defineStore('ui', {
  state: () => ({
    toasts: [],
    loginModal: false,
    afterLogin: null // 登录成功后要执行的意图：'settle' | 'mine' | null
  }),

  actions: {
    toast(message, type = 'ok', duration = 2200) {
      const id = ++toastId
      this.toasts.push({ id, message, type })
      setTimeout(() => this.dismiss(id), duration)
    },

    dismiss(id) {
      this.toasts = this.toasts.filter((t) => t.id !== id)
    },

    openLogin(intent = null) {
      this.afterLogin = intent
      this.loginModal = true
    },

    closeLogin() {
      this.loginModal = false
    },

    consumeIntent() {
      const intent = this.afterLogin
      this.afterLogin = null
      return intent
    }
  }
})
