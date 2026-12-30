<script setup>
/** 自绘复选框（设计稿的 .th-check / .ck 样式，支持按钮语义） */
const props = defineProps({
  modelValue: { type: Boolean, default: false },
  variant: { type: String, default: 'th-check' }, // th-check | ck
  disabled: { type: Boolean, default: false },
  label: { type: String, default: '' }
})
const emit = defineEmits(['update:modelValue'])

function toggle() {
  if (props.disabled) return
  emit('update:modelValue', !props.modelValue)
}
</script>

<template>
  <button
    type="button"
    class="dcheck"
    :class="{ disabled }"
    :aria-pressed="modelValue"
    :aria-label="label || '选择'"
    @click.stop="toggle"
  >
    <span :class="[variant, { on: modelValue }]" />
    <span v-if="label" class="dcheck-label">{{ label }}</span>
  </button>
</template>

<style scoped>
.dcheck {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 0;
  cursor: pointer;
  background: none;
  border: none;
}
.dcheck.disabled {
  cursor: not-allowed;
}
.dcheck-label {
  font-size: 13px;
  color: var(--ink-2);
}
</style>
