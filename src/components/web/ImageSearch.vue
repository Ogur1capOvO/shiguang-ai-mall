<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import ProductCard from './ProductCard.vue'

const modal = ref(null)
const picker = ref(null)
const preview = ref('')
const result = ref(null)
const error = ref('')
const busy = ref(false)
const route = useRoute()
let controller

function clear() {
  controller?.abort()
  controller = null
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = ''
  busy.value = false
  result.value = null
  error.value = ''
}

watch(() => route.fullPath, () => modal.value?.close())
onBeforeUnmount(clear)

async function search(file) {
  if (!file) return
  clear()
  picker.value.value = ''
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5242880) {
    error.value = '请使用 5 MB 以内的 JPG、PNG 或 WebP 图片'
    return
  }
  preview.value = URL.createObjectURL(file)
  busy.value = true
  const body = new FormData()
  body.append('file', file)
  const current = new AbortController()
  controller = current
  try {
    const res = await fetch('/api/shop/vision/search', { method: 'POST', body, signal: current.signal })
    const payload = await res.json().catch(() => null)
    if (controller !== current) return
    if (!res.ok || payload?.code !== 0) {
      error.value = payload?.message || '暂时无法搜索，请稍后再试'
      return
    }
    result.value = payload.data
  } catch {
    if (controller === current) error.value = '无法连接图片搜索服务，请稍后重试'
  } finally {
    if (controller === current) busy.value = false
  }
}
</script>

<template>
  <button class="camera" type="button" title="以图搜商品" aria-label="以图搜商品" @click="modal.showModal()">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
      <path d="M3 7h4l2-3h6l2 3h4v13H3Z" /><circle cx="12" cy="13" r="4" />
    </svg>
  </button>
  <Teleport to="body">
    <dialog ref="modal" aria-labelledby="visual-title" @close="clear" @paste="search($event.clipboardData.files[0])">
      <header>
        <h2 id="visual-title">以图搜商品</h2>
        <button class="close" aria-label="关闭" @click="modal.close()">×</button>
      </header>
      <div class="dropzone" @dragover.prevent @drop.prevent="search($event.dataTransfer.files[0])">
        <img v-if="preview" :src="preview" alt="搜索图片预览">
        <div>
          <strong>{{ preview ? '换张图片试试' : '拖入商品图片，或直接粘贴' }}</strong>
          <p>JPG、PNG、WebP · 最大 5 MB · 本地模型分析，不保存查询图片</p>
        </div>
        <input ref="picker" hidden type="file" accept="image/jpeg,image/png,image/webp" @change="search($event.target.files[0])">
        <button class="choose" @click="picker.click()">选择图片</button>
      </div>
      <p v-if="busy" role="status">正在比对在售商品主图…</p>
      <p v-if="error" role="alert">{{ error }}</p>
      <template v-if="result">
        <h3>相似商品 · {{ result.items.length }} 件 <small v-if="result.label">图片可能是{{ result.label }}</small></h3>
        <p v-if="!result.items.length">没有找到足够相似的商品，试试主体更清晰的图片。</p>
        <div v-else class="matches">
          <ProductCard v-for="item in result.items" :key="item.id" :product="item" @click="modal.close()" />
        </div>
      </template>
    </dialog>
  </Teleport>
</template>

<style scoped>
.camera { display: grid; color: var(--ink-2); place-items: center; }
.camera svg { fill: none; width: 19px; height: 19px; }
.camera:hover { color: var(--brand); }
dialog { margin: auto; width: min(940px,92vw); max-height: 85vh; border: none; border-radius: 18px; color: var(--ink); padding: 26px; box-shadow: var(--shadow); }
dialog::backdrop { background: rgb(25 23 20 / 46%); }
header, .dropzone { display: flex; gap: 18px; align-items: center; justify-content: space-between; }
h2 { font-size: 22px; }
.close { font-size: 26px; line-height: 1; padding: 5px; }
.dropzone { margin-top: 20px; border: 1px dashed #c9beb1; border-radius: var(--radius); background: var(--bg); padding: 22px; }
.dropzone div { flex: 1; }
img { width: 96px; height: 96px; border-radius: 12px; object-fit: contain; }
p,small { color: var(--mut); font-size: 13px; margin-top: 12px; font-weight: 400; }
.choose { background: var(--brand); padding: 10px 18px; border-radius: 10px; color: white; }
h3 { margin: 22px 0 14px; font-size: 17px; }
small { margin-left: 12px; }
.matches { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 16px; }
[role=alert] { color: var(--red); }
</style>
