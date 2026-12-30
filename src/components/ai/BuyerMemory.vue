<script setup>
import { onMounted, ref } from 'vue'
import { request } from '@/api/http'
import { useWebAuthStore } from '@/stores/webAuth'

const props = defineProps({ view: String, current: String })
const emit = defineEmits(['open', 'deleted', 'close'])
const auth = useWebAuthStore()
const keyword = ref('')
const page = ref(1)
const rows = ref([])
const more = ref(false)
const preference = ref('')
const busy = ref(false)
const error = ref('')
const base = '/app/ai/'
const api = (path, options = {}) => request(base + path, { token: auth.token, ...options })

async function run(fn) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await fn()
  } catch (err) {
    error.value = err.message || '操作失败，请重试'
  } finally {
    busy.value = false
  }
}

async function list(number = 1) {
  const data = await api('conversations', { query: { keyword: keyword.value, page: number } })
  rows.value = data.items
  page.value = number
  more.value = data.hasMore
}

async function remove(id) {
  if (!window.confirm('永久删除这段对话？购物偏好会保留。')) return
  await api('conversations/' + id, { method: 'DELETE' })
  emit('deleted', id)
  await list(rows.value.length === 1 ? Math.max(1, page.value - 1) : page.value)
}

async function save(content) {
  await api('preference', { method: 'PUT', body: { content } })
  emit('close')
}

onMounted(() => run(async () => {
  if (props.view === 'history') await list()
  else preference.value = (await api('preference')).content
}))
</script>

<template>
  <section class="memory">
    <header>
      <strong>{{ view === 'history' ? '历史会话' : '购物偏好' }}</strong>
      <button :disabled="busy" @click="emit('close')">返回对话</button>
    </header>
    <p v-if="error" role="alert">{{ error }}</p>
    <fieldset :disabled="busy">
      <template v-if="view === 'history'">
        <form @submit.prevent="run(() => list())">
          <input v-model="keyword" type="search" maxlength="80" placeholder="搜索问题或回答" />
          <button>搜索</button>
        </form>
        <p v-if="!busy && !rows.length && !error">没有找到会话</p>
        <div v-for="item in rows" :key="item.id" class="row">
          <button class="entry" @click="run(async () => emit('open', await api('conversations/' + item.id)))">
            <strong>{{ item.id === current ? '当前 · ' : '' }}{{ item.title }}</strong>
            <small>{{ item.updatedAt.slice(0, 16).replace('T', ' ') }} · {{ item.version }} 轮</small>
          </button>
          <button @click="run(() => remove(item.id))">删除</button>
        </div>
        <footer>
          <button v-if="page > 1" @click="run(() => list(page - 1))">上一页</button>
          <button v-if="more" @click="run(() => list(page + 1))">下一页</button>
        </footer>
      </template>
      <template v-else>
        <p>保存后，购物助手会在每次普通对话中把这些偏好提供给模型。临时提问不会使用偏好。请勿填写个人敏感信息。</p>
        <textarea v-model="preference" rows="4" maxlength="240" placeholder="例如，耳机预算 300 元，偏好轻便款" />
        <footer>
          <button @click="run(() => save(''))">清空偏好</button>
          <button class="save" @click="run(() => save(preference))">保存偏好</button>
        </footer>
      </template>
    </fieldset>
  </section>
</template>

<style scoped>
.memory { flex: 1; min-height: 0; overflow: auto; padding: 14px 16px; font-size: 13px; }
header, form, .row, footer { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
header { margin-bottom: 12px; font-size: 15px; }
fieldset { border: none; min-width: 0; margin: 0; padding: 0; }
input, textarea { min-width: 0; width: 100%; border: 1px solid var(--line); border-radius: 8px; padding: 9px; font: inherit; }
textarea { resize: none; }
button { color: var(--brand); flex-shrink: 0; font-size: 13px; padding: 6px 0; }
.row { padding: 6px 0; border-bottom: 1px solid var(--line); }
.entry { flex: 1; min-width: 0; text-align: left; color: inherit; }
.entry strong { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
small { display: block; margin-top: 5px; color: #756e69; }
footer { margin-top: 10px; }
.save { background: var(--brand); color: white; border-radius: 8px; padding: 8px 12px; }
p { margin: 10px 0; line-height: 1.65; }
[role=alert] { color: #a23228; }
</style>
