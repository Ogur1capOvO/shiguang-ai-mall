import { defineStore } from 'pinia'

/**
 * 用户端外观设置（字号 + 主题）
 * - mode：auto 跟随系统 / light 浅色 / dark 深色 / eye 护眼
 * - font：normal 标准 / large 大号（只放大内容区文字）
 * 全部写入 localStorage，仅作用于用户端（管理端不受影响）
 */
const MODE_KEY = 'sg_appearance_mode'
const FONT_KEY = 'sg_appearance_font'
const MODES = ['auto', 'light', 'dark', 'eye']
const FONTS = ['normal', 'large']

/** 读取本地缓存，非法值回落到默认 */
function readStorage(key, allowed, fallback) {
  try {
    const value = localStorage.getItem(key)
    return allowed.includes(value) ? value : fallback
  } catch {
    return fallback
  }
}

function writeStorage(key, value) {
  try {
    localStorage.setItem(key, value)
  } catch {
    // 隐私模式下写入失败可忽略，不影响本次会话
  }
}

let mediaQuery = null
let mediaHandler = null

export const useAppearanceStore = defineStore('appearance', {
  state: () => ({
    mode: readStorage(MODE_KEY, MODES, 'auto'),
    font: readStorage(FONT_KEY, FONTS, 'normal'),
    systemDark: false
  }),

  getters: {
    /** 实际生效的主题：auto 时跟随系统深浅色 */
    resolvedMode: (state) => {
      if (state.mode === 'auto') return state.systemDark ? 'dark' : 'light'
      return state.mode
    }
  },

  actions: {
    /** 监听系统深浅色变化，重复调用无副作用 */
    init() {
      if (mediaQuery) return
      mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
      this.systemDark = mediaQuery.matches
      mediaHandler = (event) => {
        this.systemDark = event.matches
      }
      mediaQuery.addEventListener('change', mediaHandler)
    },

    dispose() {
      if (!mediaQuery) return
      mediaQuery.removeEventListener('change', mediaHandler)
      mediaQuery = null
      mediaHandler = null
    },

    setMode(mode) {
      if (!MODES.includes(mode)) return
      this.mode = mode
      writeStorage(MODE_KEY, mode)
    },

    setFont(font) {
      if (!FONTS.includes(font)) return
      this.font = font
      writeStorage(FONT_KEY, font)
    }
  }
})
