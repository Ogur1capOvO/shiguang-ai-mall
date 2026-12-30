<script setup>
/** 全局轻提示（由 stores/ui.js 驱动） */
import { useUiStore } from '@/stores/ui'
import Icon from './Icon.vue'

const ui = useUiStore()
</script>

<template>
  <div class="toast-wrap">
    <div v-for="t in ui.toasts" :key="t.id" class="toast" :class="t.type">
      <Icon :name="t.type === 'warn' ? 'setting' : 'check'" />
      {{ t.message }}
    </div>
  </div>
</template>
