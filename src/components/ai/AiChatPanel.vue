<script setup>
/**
 * 通用 AI 聊天面板
 *  - buyer：只读问答，工具由后端绑定买家身份
 *  - admin：定位 + 写操作草案，草案卡片支持确认/取消
 */
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import BuyerMemory from './BuyerMemory.vue'
import { request } from '@/api/http'
import Icon from '@/components/base/Icon.vue'
import { adminChat, buyerChat, confirmAiAction } from '@/api/aiApi'
import { streamGuide } from '@/api/guideStream'
import { useAuthStore } from '@/stores/auth'
import { useWebAuthStore } from '@/stores/webAuth'

const props = defineProps({
  mode: { type: String, default: 'buyer' }, // buyer | admin
  suggestions: { type: Array, default: () => [] },
  closable: { type: Boolean, default: false }
})
defineEmits(['close'])

const auth = useAuthStore()
const webAuth = useWebAuthStore()
const isAdmin = computed(() => props.mode === 'admin')
const token = computed(() => (isAdmin.value ? auth.token : webAuth.token))
const guide = ref(false)
const title = computed(() => (isAdmin.value ? '运营 AI 助手' : '拾光购物助手'))
const subtitle = computed(() =>
  isAdmin.value ? '定位订单 / 商品，写操作需人工确认' : guide.value ? '查阅操作说明与规则原文' : temporary.value ? '单次提问，不保存、不读取偏好' : '自动保存对话 · 历史中可删除'
)
const placeholder = computed(() =>
  isAdmin.value ? '例如：查一下待发货订单 / 低库存商品' : guide.value ? '例如：发货后还能取消订单吗？' : '例如：500 元以内的耳机'
)
const tips = computed(() =>
  isAdmin.value
    ? ['查询待发货订单', '低库存商品有哪些', '手机号 13800004210 的会员信息']
    : ['我的待付款订单', '500 元以内的耳机', '推荐一款降噪耳机']
)
const showSuggestions = computed(() => guide.value
  ? ['待发货可以取消吗？', '优惠券怎么选？', '如何再买一次？']
  : props.suggestions.length ? props.suggestions : tips.value)

const stepStatus = { ok: '完成', error: '失败', retry: '重试', pending: '已提交' }
const TOOL_LABELS = {
  ship_order: '发货',
  cancel_order: '取消订单',
  update_product_status: '上下架',
  update_stock: '改库存'
}
const STATUS_TEXT = {
  pending: '待确认',
  confirmed: '已执行',
  cancelled: '已取消',
  failed: '执行失败',
  expired: '已过期',
  handled: '已处理'
}

const chatMessages = ref([
  {
    role: 'assistant',
    text: isAdmin.value
      ? '你好，我可以帮你定位订单、商品与会员。涉及发货、取消、上下架、改库存时，我会先生成草案，确认后才会执行。'
      : '你好，我是拾光购物助手，可以帮你找商品、查自己的订单。下单、改地址等操作需要你在页面完成。',
    actions: []
  }
])
const memoryView = ref('')
const current = ref(null)
const temporary = ref(false)
const welcome = chatMessages.value[0]

function openChat(row = null, privateMode = false) {
  current.value = row ? { conversationId: row.id, version: row.version } : null
  temporary.value = privateMode
  chatMessages.value = row ? row.turns.flatMap(turn => [
    { role: 'user', text: turn.question },
    { role: 'assistant', text: turn.answer, steps: turn.steps }
  ]) : [welcome]
  input.value = ''
  memoryView.value = ''
  scrollToBottom()
}

function onDeleted(id) {
  if (current.value?.conversationId === id) openChat()
}

const guideMessages = ref([{
  role: 'assistant',
  text: '可以问我结算、用券和订单操作。每次请完整描述问题，我会附上相关指南原文。'
}])
const messages = computed(() => guide.value ? guideMessages.value : chatMessages.value)
function switchMode(value) {
  if (loading.value || guide.value === value) return
  memoryView.value = ''
  input.value = ''
  guide.value = value
  scrollToBottom()
}
const input = ref('')
const loading = ref(false)
const listRef = ref(null)

function scrollToBottom() {
  nextTick(() => {
    const el = listRef.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

function onEnter(event) {
  if (event.shiftKey || event.isComposing) return
  event.preventDefault()
  send()
}

const progress = ref('')
const routes = { bm25: '关键词检索', hybrid: '混合检索', rerank: '混合检索 · 已重排' }
let controller
function stopGuide() {
  controller?.abort()
}
onBeforeUnmount(stopGuide)

async function askGuide(content) {
  controller = new AbortController()
  progress.value = '正在连接购物指南…'
  return streamGuide(token.value, content, controller.signal, (event, text) => {
    progress.value = event === 'preview' ? '生成中 · 引用待核对\n' + text : text
    scrollToBottom()
  })
}

async function send(text) {
  const content = String(text ?? input.value).trim()
  if (!content || loading.value) return
  messages.value.push({ role: 'user', text: content, actions: [] })
  input.value = ''
  loading.value = true
  scrollToBottom()
  try {
    const data = isAdmin.value
      ? await adminChat(token.value, content)
      : guide.value ? await askGuide(content) : await buyerChat(token.value, content, {
        saveHistory: !temporary.value,
        ...current.value
      })
    if (data?.conversationId) {
      current.value = { conversationId: data.conversationId, version: data.version }
    }
    messages.value.push({
      role: 'assistant',
      steps: data?.steps,
      runId: data?.runId,
      mode: data?.mode,
      retrieval: data?.retrieval,
      sources: data?.sources,
      text: data?.answer || '（没有返回内容）',
      actions: (data?.actions || []).map((item) => ({
        ...item,
        status: 'pending',
        busy: false,
        error: ''
      }))
    })
  } catch (err) {
    messages.value.push({
      role: 'assistant',
      text: err?.name === 'AbortError' ? '已停止生成' : err?.message || '请求失败，请稍后重试',
      error: true,
      actions: []
    })
  } finally {
    controller = null
    progress.value = ''
    loading.value = false
    scrollToBottom()
  }
}

async function rate(msg, score) {
  if (msg.saving) return
  msg.saving = true
  msg.ratingError = ''
  try {
    const result = await request('/app/ai/feedback/' + msg.runId, {
      method: 'PUT', token: token.value, body: { score: score === msg.rating ? 0 : score }
    })
    msg.rating = result.score
  } catch (err) {
    msg.ratingError = err.message || '反馈未保存'
  } finally {
    msg.saving = false
  }
}

async function handleConfirm(action, approve) {
  if (action.busy || action.status !== 'pending') return
  action.busy = true
  action.error = ''
  try {
    const data = await confirmAiAction(token.value, action.token, approve)
    action.status = data?.status || (approve ? 'confirmed' : 'cancelled')
  } catch (err) {
    if (err?.status === 409) action.status = 'handled'
    else if (err?.status === 410) action.status = 'expired'
    action.error = err?.message || '操作失败，请稍后重试'
  } finally {
    action.busy = false
  }
}

function formatTime(value) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return String(value)
  const pad = (num) => String(num).padStart(2, '0')
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}
</script>

<template>
  <div class="ai-panel">
    <header class="ai-head">
      <div class="ai-head-main">
        <span class="ai-dot"><Icon name="headset" /></span>
        <div class="ai-head-text">
          <b>{{ title }}</b>
          <em>{{ subtitle }}</em>
        </div>
      </div>
      <button v-if="closable" class="ai-close" title="收起" @click="$emit('close')">
        <Icon name="close" />
      </button>
    </header>

    <div v-if="!isAdmin" class="ai-modes">
      <button :aria-pressed="!guide" :disabled="loading" @click="switchMode(false)">购物助手</button>
      <button :aria-pressed="guide" :disabled="loading" @click="switchMode(true)">购物指南</button>
    </div>

    <BuyerMemory v-if="memoryView" :view="memoryView" :current="current?.conversationId"
      @open="openChat" @deleted="onDeleted" @close="memoryView = ''" />
    <template v-else>
      <div v-if="!isAdmin && !guide" class="chat-tools">
        <button :disabled="loading" @click="openChat()">＋ 新对话</button>
        <button :disabled="loading" @click="memoryView = 'history'">历史</button>
        <button :disabled="loading" @click="memoryView = 'preferences'">偏好</button>
        <button :disabled="loading" :aria-pressed="temporary" @click="openChat(null, !temporary)">
          {{ temporary ? '临时提问中' : '临时提问' }}
        </button>
      </div>
      <div ref="listRef" class="ai-body">
        <div v-for="(msg, index) in messages" :key="index" class="ai-msg" :class="msg.role">
          <div class="ai-bubble" :class="{ error: msg.error }">{{ msg.text }}</div>

          <details v-if="msg.steps?.length" class="workflow">
            <summary>执行记录 · {{ msg.steps.length }} 步</summary>
            <ol>
              <li v-for="(step, i) in msg.steps" :key="i" :class="step.status">
                <span>{{ step.label }}</span>
                <small>{{ stepStatus[step.status] }} · {{ step.ms }} ms</small>
              </li>
            </ol>
          </details>
          <small v-if="msg.retrieval">{{ routes[msg.retrieval] }}</small>
          <div v-if="msg.sources?.length" class="guide-sources">
            <b>{{ msg.mode === 'generated' ? 'AI 回答依据' : '指南原文' }} · {{ msg.sources.length }} 条</b>
            <details v-for="doc in msg.sources" :key="doc.id" :open="msg.mode === 'extract'">
              <summary>{{ doc.title }}</summary>
              <p>{{ doc.text }}</p>
              <RouterLink v-if="doc.path" :to="doc.path" @click="$emit('close')">
                {{ doc.path === '/cart' ? '查看购物车' : '查看我的订单' }} →
              </RouterLink>
            </details>
          </div>

          <div v-if="!isAdmin && msg.runId" class="rating">
            <button v-for="score in [1,-1]" :key="score" :disabled="msg.saving"
              :aria-pressed="msg.rating === score" @click="rate(msg,score)">
              {{ score === 1 ? '有帮助' : '没帮助' }}
            </button>
            <span role="status">{{ msg.ratingError || (msg.rating ? '已反馈' : '') }}</span>
          </div>
          <div v-if="msg.actions && msg.actions.length" class="ai-actions">
            <div
              v-for="action in msg.actions"
              :key="action.token"
              class="ai-action"
              :class="action.status"
            >
              <div class="ai-action-top">
                <span class="ai-action-tag">{{ TOOL_LABELS[action.tool] || action.tool }}</span>
                <span class="ai-action-status">{{ STATUS_TEXT[action.status] || action.status }}</span>
              </div>
              <p class="ai-action-summary">{{ action.summary }}</p>
              <p class="ai-action-note">有效期至 {{ formatTime(action.expiresAt) }} · 需人工确认</p>
              <p v-if="action.error" class="ai-action-error">{{ action.error }}</p>
              <div v-if="action.status === 'pending'" class="ai-action-btns">
                <button class="ai-btn primary" :disabled="action.busy" @click="handleConfirm(action, true)">
                  确认执行
                </button>
                <button class="ai-btn" :disabled="action.busy" @click="handleConfirm(action, false)">
                  取消
                </button>
              </div>
            </div>
          </div>
        </div>

        <div v-if="loading" class="ai-msg assistant">
          <div v-if="progress" class="ai-bubble">{{ progress }}</div>
          <div v-else class="ai-bubble typing"><span /><span /><span /></div>
        </div>
      </div>

      <div
        v-if="!messages.some((item) => item.role === 'user') && showSuggestions.length"
        class="ai-suggests"
      >
        <button v-for="item in showSuggestions" :key="item" @click="send(item)">{{ item }}</button>
      </div>

      <footer class="ai-input">
        <textarea
          v-model="input"
          maxlength="500"
          rows="1"
          :placeholder="placeholder"
          :disabled="loading"
          @keydown.enter="onEnter"
        />
        <button v-if="loading && guide" class="ai-btn send" @click="stopGuide">停止</button>
        <button v-else class="ai-btn primary send" :disabled="loading || !input.trim()" @click="send()">
          发送
        </button>
      </footer>
    </template>
  </div>
</template>

<style scoped>
.rating { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--mut); }
.rating button { border: 1px solid var(--line); border-radius: 14px; padding: 4px 10px; }
.rating button[aria-pressed=true] { background: var(--brand-soft); color: var(--brand-deep); }

.workflow { font-size: 12px; color: #665f58; line-height: 1.6; }
.workflow summary { cursor: pointer; width: fit-content; }
.workflow ol { list-style: none; padding: 2px 0 0 6px; margin: 0; }
.workflow li { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; padding: 4px 0 4px 12px; border-left: 1px solid var(--line); }
.workflow li::before { content: ''; background: #428268; width: 7px; height: 7px; border-radius: 50%; margin-left: -16px; flex-shrink: 0; }
.workflow li.error::before { background: #bc413b; }
.workflow li.pending::before, .workflow li.retry::before { background: #b67729; }
.workflow li span { flex: 1; }
.workflow small { white-space: nowrap; font-size: 11px; }

.chat-tools { display: flex; justify-content: space-between; margin: 0 16px 9px; }
.chat-tools button { font-size: 12px; padding: 4px; color: #625d56; }
.chat-tools button:hover, .chat-tools button[aria-pressed="true"] { color: var(--brand); }

.ai-modes {
  display: flex;
  gap: 4px;
  padding: 4px;
  margin: 10px 16px;
  border-radius: 10px;
  background: #f6f3ee;
}
.ai-modes button {
  flex: 1;
  padding: 7px;
  border-radius: 7px;
  color: #635e59;
  font-size: 13px;
}
.ai-modes button[aria-pressed="true"] {
  background: white;
  color: var(--brand);
  box-shadow: 0 1px 4px #30261912;
  font-weight: 600;
}
.guide-sources {
  border-left: 2px solid var(--brand);
  padding-left: 10px;
  line-height: 1.65;
  font-size: 13px;
}
.guide-sources b { font-size: 12px; color: #73685e; }
.guide-sources summary { cursor: pointer; margin: 4px 0; }
.guide-sources a { color: var(--brand); }

.ai-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  overflow: hidden;
}

.ai-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  background: linear-gradient(135deg, #fff, #fff7f3);
  border-bottom: 1px solid var(--line);
}
.ai-head-main {
  display: flex;
  align-items: center;
  gap: 10px;
}
.ai-dot {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--brand);
  color: #fff;
}
.ai-dot svg {
  width: 18px;
  height: 18px;
}
.ai-head-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.ai-head-text b {
  font-size: 14px;
}
.ai-head-text em {
  font-size: 12px;
  color: var(--mut);
}
.ai-close {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  color: var(--mut);
}
.ai-close:hover {
  background: #f2efe9;
  color: var(--ink);
}
.ai-close svg {
  width: 15px;
  height: 15px;
}

.ai-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: #fcfaf7;
}
.ai-msg {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-width: 92%;
}
.ai-msg.user {
  align-self: flex-end;
  align-items: flex-end;
}
.ai-bubble {
  padding: 10px 13px;
  border-radius: 12px;
  background: #fff;
  border: 1px solid var(--line);
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}
.ai-msg.user .ai-bubble {
  background: var(--brand);
  border-color: var(--brand);
  color: #fff;
}
.ai-bubble.error {
  background: var(--red-bg);
  border-color: #f3cdc9;
  color: var(--red);
}
.ai-bubble.typing {
  display: inline-flex;
  gap: 4px;
  padding: 14px 16px;
}
.ai-bubble.typing span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #c9c4bb;
  animation: ai-blink 1.2s infinite ease-in-out;
}
.ai-bubble.typing span:nth-child(2) {
  animation-delay: 0.15s;
}
.ai-bubble.typing span:nth-child(3) {
  animation-delay: 0.3s;
}
@keyframes ai-blink {
  0%,
  60%,
  100% {
    opacity: 0.3;
  }
  30% {
    opacity: 1;
  }
}

.ai-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}
.ai-action {
  padding: 12px;
  border: 1px solid var(--line);
  border-left: 3px solid var(--brand);
  border-radius: 10px;
  background: #fff;
}
.ai-action.confirmed {
  border-left-color: var(--green);
  background: var(--green-bg);
}
.ai-action.cancelled,
.ai-action.expired,
.ai-action.handled {
  border-left-color: #c9c4bb;
  background: #f7f5f1;
}
.ai-action.failed {
  border-left-color: var(--red);
  background: var(--red-bg);
}
.ai-action-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}
.ai-action-tag {
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 12px;
  font-weight: 600;
}
.ai-action-status {
  font-size: 12px;
  color: var(--mut);
}
.ai-action-summary {
  font-size: 13px;
  line-height: 1.6;
}
.ai-action-note {
  margin-top: 4px;
  font-size: 12px;
  color: var(--mut);
}
.ai-action-error {
  margin-top: 6px;
  font-size: 12px;
  color: var(--red);
}
.ai-action-btns {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}

.ai-suggests {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 0 16px 12px;
  background: #fcfaf7;
}
.ai-suggests button {
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: #fff;
  font-size: 12px;
  color: var(--ink-2);
}
.ai-suggests button:hover {
  border-color: var(--brand);
  color: var(--brand);
}

.ai-input {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  padding: 12px 14px;
  border-top: 1px solid var(--line);
  background: #fff;
}
.ai-input textarea {
  flex: 1;
  min-height: 38px;
  max-height: 96px;
  padding: 9px 11px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #faf8f4;
  font-size: 13px;
  line-height: 1.5;
  resize: none;
}
.ai-input textarea:focus {
  border-color: var(--brand);
  background: #fff;
}
.ai-btn {
  padding: 8px 14px;
  border-radius: 9px;
  border: 1px solid var(--line);
  background: #fff;
  font-size: 13px;
  color: var(--ink-2);
}
.ai-btn:hover:not(:disabled) {
  border-color: var(--brand);
  color: var(--brand);
}
.ai-btn.primary {
  background: var(--brand);
  border-color: var(--brand);
  color: #fff;
  font-weight: 600;
}
.ai-btn.primary:hover:not(:disabled) {
  background: var(--brand-deep);
  color: #fff;
}
.ai-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.ai-btn.send {
  flex-shrink: 0;
  height: 38px;
}
</style>
