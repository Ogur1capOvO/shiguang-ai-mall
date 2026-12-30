<script setup>
/**
 * 用户端「外观设置」入口：顶栏按钮 + 下拉面板
 * - 主题：跟随系统 / 浅色 / 深色 / 护眼
 * - 字号：标准 / 大号（只放大内容区文字，不影响图片与导航布局）
 * 设置由 appearance store 持久化到 localStorage，仅作用于用户端
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'
import Icon from '@/components/base/Icon.vue'
import { useAppearanceStore } from '@/stores/appearance'

const appearance = useAppearanceStore()
const rootRef = ref(null)
const open = ref(false)

const modeOptions = [
  { value: 'auto', label: '跟随系统', desc: '随系统深浅色' },
  { value: 'light', label: '浅色', desc: '默认明亮界面' },
  { value: 'dark', label: '深色', desc: '夜间低亮度' },
  { value: 'eye', label: '护眼', desc: '暖米色低蓝光' }
]

const fontOptions = [
  { value: 'normal', label: '标准', desc: '默认字号', cls: '' },
  { value: 'large', label: '大号', desc: '正文价格放大', cls: 'lg' }
]

function toggle() {
  open.value = !open.value
}

function onDocPointerDown(event) {
  if (!open.value) return
  if (rootRef.value?.contains(event.target)) return
  open.value = false
}

function onKeydown(event) {
  if (event.key === 'Escape') open.value = false
}

onMounted(() => {
  document.addEventListener('pointerdown', onDocPointerDown)
  document.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocPointerDown)
  document.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div ref="rootRef" class="web-appearance">
    <button
      class="wa-trigger"
      :class="{ on: open }"
      type="button"
      title="外观设置"
      aria-haspopup="dialog"
      :aria-expanded="open"
      @click="toggle"
    >
      <Icon name="gear" />
      <span class="wa-trigger-text">外观</span>
    </button>

    <transition name="wa-pop">
      <div v-if="open" class="wa-panel" role="dialog" aria-label="外观设置">
        <header class="wa-head">
          <b>外观设置</b>
          <span>仅作用于当前浏览器的用户端</span>
        </header>

        <section class="wa-sec">
          <h4>背景主题</h4>
          <div class="wa-modes" role="radiogroup" aria-label="背景主题">
            <button
              v-for="item in modeOptions"
              :key="item.value"
              type="button"
              class="wa-mode"
              :class="{ on: appearance.mode === item.value }"
              role="radio"
              :aria-checked="appearance.mode === item.value"
              @click="appearance.setMode(item.value)"
            >
              <span class="wa-swatch" :class="item.value" />
              <b>{{ item.label }}</b>
              <em>{{ item.desc }}</em>
            </button>
          </div>
        </section>

        <section class="wa-sec">
          <h4>文字大小</h4>
          <div class="wa-fonts" role="radiogroup" aria-label="文字大小">
            <button
              v-for="item in fontOptions"
              :key="item.value"
              type="button"
              class="wa-font"
              :class="{ on: appearance.font === item.value }"
              role="radio"
              :aria-checked="appearance.font === item.value"
              @click="appearance.setFont(item.value)"
            >
              <b :class="item.cls">{{ item.label }}</b>
              <em>{{ item.desc }}</em>
            </button>
          </div>
        </section>

        <p class="wa-tip">需要整页放大时，也可以使用浏览器缩放（Ctrl + 加号）。</p>
      </div>
    </transition>
  </div>
</template>

<style scoped>
.web-appearance {
  position: relative;
  display: flex;
  align-items: center;
}
.wa-trigger {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 12px;
  border-radius: 20px;
  border: 1px solid var(--line);
  background: transparent;
  color: var(--ink-2);
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;
  transition: color 0.15s, border-color 0.15s, background 0.15s;
}
.wa-trigger svg {
  width: 16px;
  height: 16px;
}
.wa-trigger:hover,
.wa-trigger.on {
  color: var(--brand);
  border-color: var(--brand);
  background: var(--brand-soft);
}
.wa-trigger:focus-visible {
  outline: 2px solid var(--brand);
  outline-offset: 2px;
}

.wa-panel {
  position: absolute;
  right: 0;
  top: calc(100% + 12px);
  width: 328px;
  padding: 16px 16px 12px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--card);
  box-shadow: 0 16px 40px rgba(35, 35, 35, 0.16);
  color: var(--ink);
  z-index: 90;
  text-align: left;
}
.wa-head {
  display: flex;
  flex-direction: column;
  gap: 3px;
  margin-bottom: 14px;
}
.wa-head b {
  font-size: 15px;
  font-weight: 700;
}
.wa-head span {
  font-size: 12px;
  color: var(--mut);
}

.wa-sec + .wa-sec {
  margin-top: 14px;
}
.wa-sec h4 {
  font-size: 12px;
  font-weight: 600;
  color: var(--mut);
  margin-bottom: 8px;
}

.wa-modes {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
}
.wa-mode {
  display: grid;
  grid-template-columns: 26px 1fr;
  grid-template-rows: auto auto;
  gap: 2px 9px;
  align-items: center;
  padding: 9px 10px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.wa-mode:hover {
  border-color: var(--brand);
}
.wa-mode.on {
  border-color: var(--brand);
  background: var(--brand-soft);
}
.wa-mode:focus-visible {
  outline: 2px solid var(--brand);
  outline-offset: 1px;
}
.wa-swatch {
  grid-row: span 2;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  border: 1px solid var(--line);
}
.wa-swatch.auto {
  background: linear-gradient(135deg, #ffffff 0 50%, #23272b 50% 100%);
}
.wa-swatch.light {
  background: #faf7f2;
}
.wa-swatch.dark {
  background: #1e2329;
}
.wa-swatch.eye {
  background: #f2eadb;
}
.wa-mode b {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}
.wa-mode em {
  font-size: 11px;
  color: var(--mut);
}

.wa-fonts {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
}
.wa-font {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 10px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: transparent;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.wa-font:hover {
  border-color: var(--brand);
}
.wa-font.on {
  border-color: var(--brand);
  background: var(--brand-soft);
}
.wa-font:focus-visible {
  outline: 2px solid var(--brand);
  outline-offset: 1px;
}
.wa-font b {
  font-size: 14px;
  color: var(--ink);
}
.wa-font b.lg {
  font-size: 18px;
}
.wa-font em {
  font-size: 11px;
  color: var(--mut);
}

.wa-tip {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
  font-size: 11px;
  line-height: 1.6;
  color: var(--mut);
}

.wa-pop-enter-active,
.wa-pop-leave-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}
.wa-pop-enter-from,
.wa-pop-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}
</style>
