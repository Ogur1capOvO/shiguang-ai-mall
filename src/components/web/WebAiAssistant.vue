<script setup>
/**
 * 买家端 AI 助手入口：可拖动的悬浮球 + 只读聊天面板
 *  - 拖动气泡或面板标题栏可移动位置，位置持久化并限制在视口内
 *  - 关闭面板仅收起，保留悬浮球
 *  - 未登录时复用现有登录弹窗
 */
import { nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import AiChatPanel from '@/components/ai/AiChatPanel.vue'
import Icon from '@/components/base/Icon.vue'
import { useUiStore } from '@/stores/ui'
import { useWebAuthStore } from '@/stores/webAuth'

const STORAGE_KEY = 'sg_web_ai_pos'
const EDGE = 8

const ui = useUiStore()
const webAuth = useWebAuthStore()
const route = useRoute()
const open = ref(false)
const rootRef = ref(null)
const dragging = ref(false)
const pos = reactive({ right: 28, bottom: 30 })
let dragState = null
let moved = false
let suppressClick = false

onMounted(() => {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null')
    if (saved && Number.isFinite(saved.right) && Number.isFinite(saved.bottom)) {
      pos.right = saved.right
      pos.bottom = saved.bottom
    }
  } catch {
    // 本地缓存损坏时忽略，使用默认位置
  }
  clampToViewport()
  window.addEventListener('resize', clampToViewport)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', clampToViewport)
  stopDrag()
})

function toggle() {
  if (suppressClick) return
  if (!webAuth.isLogged) {
    ui.openLogin(route.fullPath)
    return
  }
  open.value = !open.value
  if (open.value) nextTick(clampToViewport)
}

function clampToViewport() {
  const rect = rootRef.value?.getBoundingClientRect()
  const width = rect?.width || (open.value ? 360 : 140)
  const height = rect?.height || (open.value ? 540 : 52)
  const maxRight = Math.max(EDGE, window.innerWidth - width - EDGE)
  const maxBottom = Math.max(EDGE, window.innerHeight - height - EDGE)
  pos.right = Math.min(Math.max(EDGE, pos.right), maxRight)
  pos.bottom = Math.min(Math.max(EDGE, pos.bottom), maxBottom)
}

function startDrag(event, prevent = false) {
  if (event.button !== undefined && event.button !== 0) return
  const rect = rootRef.value?.getBoundingClientRect()
  if (!rect) return
  if (prevent) event.preventDefault()
  dragState = {
    x: event.clientX,
    y: event.clientY,
    right: pos.right,
    bottom: pos.bottom,
    width: rect.width,
    height: rect.height
  }
  moved = false
  dragging.value = true
  window.addEventListener('pointermove', onDragMove)
  window.addEventListener('pointerup', stopDrag)
  window.addEventListener('pointercancel', stopDrag)
}

function onDragMove(event) {
  if (!dragState) return
  const dx = event.clientX - dragState.x
  const dy = event.clientY - dragState.y
  if (Math.abs(dx) > 4 || Math.abs(dy) > 4) moved = true
  const maxRight = Math.max(EDGE, window.innerWidth - dragState.width - EDGE)
  const maxBottom = Math.max(EDGE, window.innerHeight - dragState.height - EDGE)
  pos.right = Math.min(Math.max(EDGE, dragState.right - dx), maxRight)
  pos.bottom = Math.min(Math.max(EDGE, dragState.bottom - dy), maxBottom)
}

function stopDrag() {
  window.removeEventListener('pointermove', onDragMove)
  window.removeEventListener('pointerup', stopDrag)
  window.removeEventListener('pointercancel', stopDrag)
  dragState = null
  if (!dragging.value) return
  dragging.value = false
  if (!moved) return
  // 拖动结束时抑制紧随其后的 click，避免误开/误关面板
  suppressClick = true
  setTimeout(() => {
    suppressClick = false
  }, 260)
  try {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ right: Math.round(pos.right), bottom: Math.round(pos.bottom) })
    )
  } catch {
    // 隐私模式下写入失败可忽略，不影响拖动
  }
}

/** 面板区域只允许从标题栏拖动，按钮与输入区保持原有点击行为 */
function onRootPointerDown(event) {
  const target = event.target
  if (!(target instanceof Element)) return
  if (target.closest('button')) return
  if (!target.closest('.ai-head')) return
  startDrag(event, true)
}
</script>

<template>
  <div
    ref="rootRef"
    class="web-ai"
    :class="{ dragging }"
    :style="{ right: `${pos.right}px`, bottom: `${pos.bottom}px` }"
    @pointerdown="onRootPointerDown"
  >
    <transition name="ai-pop">
      <div v-if="open && webAuth.isLogged" class="web-ai-panel">
        <AiChatPanel :key="webAuth.token" mode="buyer" closable @close="open = false" />
      </div>
    </transition>

    <button
      class="web-ai-fab"
      :class="{ active: open }"
      :title="open ? '收起助手' : 'AI 购物助手（可拖动）'"
      @pointerdown="startDrag($event)"
      @click="toggle"
    >
      <Icon :name="open ? 'close' : 'headset'" />
      <span v-if="!open" class="web-ai-label">AI 助手</span>
    </button>
  </div>
</template>

<style scoped>
.web-ai {
  position: fixed;
  z-index: 60;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 12px;
}
.web-ai.dragging {
  user-select: none;
  cursor: grabbing;
}
.web-ai :deep(.ai-head) {
  cursor: grab;
  touch-action: none;
}
.web-ai.dragging :deep(.ai-head) {
  cursor: grabbing;
}
.web-ai-panel {
  width: 360px;
  height: 540px;
  max-height: calc(100vh - 140px);
}
.web-ai-fab {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 52px;
  padding: 0 20px;
  border-radius: 999px;
  background: var(--brand);
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  box-shadow: 0 10px 24px rgba(255, 90, 45, 0.32);
  transition: transform 0.16s ease, background 0.16s ease;
  touch-action: none;
  cursor: grab;
}
.web-ai-fab:hover {
  background: var(--brand-deep);
  transform: translateY(-2px);
}
.web-ai-fab.active {
  width: 52px;
  padding: 0;
  justify-content: center;
}
.web-ai-fab svg {
  width: 20px;
  height: 20px;
}
.web-ai-label {
  white-space: nowrap;
}

.ai-pop-enter-active,
.ai-pop-leave-active {
  transition: opacity 0.18s ease, transform 0.18s ease;
}
.ai-pop-enter-from,
.ai-pop-leave-to {
  opacity: 0;
  transform: translateY(10px);
}
@media (prefers-reduced-motion: reduce) {
  .ai-pop-enter-active, .ai-pop-leave-active, .web-ai-fab { transition: none; }
}
</style>
