<script setup>
/** 数量步进器（详情页大号 / 购物车 mini） */
const props = defineProps({
  modelValue: { type: Number, default: 1 },
  min: { type: Number, default: 1 },
  max: { type: Number, default: 99 },
  mini: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false }
})
const emit = defineEmits(['update:modelValue', 'change'])

function setQty(next) {
  if (props.disabled) return
  const value = Math.max(props.min, Math.min(props.max, next))
  if (value === props.modelValue) return
  emit('update:modelValue', value)
  emit('change', value)
}
</script>

<template>
  <div class="stepper" :class="{ mini, disabled }">
    <button type="button" :disabled="disabled || modelValue <= min" aria-label="减少" @click="setQty(modelValue - 1)">−</button>
    <b>{{ modelValue }}</b>
    <button type="button" :disabled="disabled || modelValue >= max" aria-label="增加" @click="setQty(modelValue + 1)">＋</button>
  </div>
</template>

<style scoped>
/* 设计稿里按钮是 <i>，这里换成语义化的 <button>，尺寸照抄 */
.stepper button {
  width: 38px;
  height: 38px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  line-height: 1;
  color: var(--ink-2);
  background: #fbf9f6;
  border: none;
  cursor: pointer;
}
.stepper button:hover:not(:disabled) {
  color: var(--brand);
}
.stepper button:disabled {
  cursor: not-allowed;
  opacity: 0.35;
}
.stepper b {
  width: 44px;
  text-align: center;
  font-size: 14px;
}
.stepper.mini button {
  width: 30px;
  height: 30px;
  font-size: 15px;
}
.stepper.mini b {
  width: 34px;
}
</style>
