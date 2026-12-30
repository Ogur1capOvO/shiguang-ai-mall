<script setup>
/** 分页：共 N 条 · 第 x/y 页 + 页码按钮（超过 5 页折叠为 …） */
import { computed } from 'vue'

const props = defineProps({
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  size: { type: Number, default: 8 }
})
const emit = defineEmits(['update:page'])

const pages = computed(() => Math.max(1, Math.ceil(props.total / props.size)))

/** 页码序列：1 2 3 … last */
const items = computed(() => {
  const last = pages.value
  if (last <= 5) return Array.from({ length: last }, (_, i) => i + 1)
  const current = props.page
  const set = new Set([1, last, current, current - 1, current + 1])
  const list = [...set].filter((n) => n >= 1 && n <= last).sort((a, b) => a - b)
  const out = []
  list.forEach((n, i) => {
    if (i > 0 && n - list[i - 1] > 1) out.push('…')
    out.push(n)
  })
  return out
})

function go(p) {
  if (p === '…' || p === props.page || p < 1 || p > pages.value) return
  emit('update:page', p)
}
</script>

<template>
  <div class="pagination">
    <span>共 {{ total.toLocaleString('zh-CN') }} 条 · 第 {{ page }}/{{ pages }} 页</span>
    <div class="pg-btns">
      <button :disabled="page <= 1" @click="go(page - 1)">‹</button>
      <button
        v-for="(p, i) in items"
        :key="`${p}-${i}`"
        :class="{ on: p === page }"
        :disabled="p === '…'"
        @click="go(p)"
      >
        {{ p }}
      </button>
      <button :disabled="page >= pages" @click="go(page + 1)">›</button>
    </div>
  </div>
</template>

<style scoped>
.pg-btns button:disabled {
  cursor: default;
  opacity: 0.6;
}
.pg-btns button:disabled:hover {
  border-color: var(--line);
  color: var(--ink-2);
}
</style>
