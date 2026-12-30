<script setup>
/**
 * 环形占比图
 * 设计稿是写死的 conic-gradient，这里按占比数据拼出来
 */
import { computed } from 'vue'

const props = defineProps({
  items: { type: Array, default: () => [] }, // [{ name, percent, color }]
  centerValue: { type: String, default: '' },
  centerLabel: { type: String, default: '' }
})

/** 拼 conic-gradient：每段的比例 = 累计百分比 */
const gradient = computed(() => {
  let acc = 0
  const stops = props.items.map((item) => {
    const from = acc
    acc += Number(item.percent) || 0
    return `${item.color} ${from}% ${acc}%`
  })
  if (acc < 100) stops.push(`#F0EFEC ${acc}% 100%`)
  return `conic-gradient(${stops.join(', ')})`
})
</script>

<template>
  <div class="donut-wrap">
    <div class="donut" :style="{ background: gradient }">
      <div class="donut-center">
        <b>{{ centerValue }}</b>
        <span>{{ centerLabel }}</span>
      </div>
    </div>
    <ul class="legend">
      <li v-for="item in items" :key="item.name">
        <span class="lg" :style="{ background: item.color }" />{{ item.name }} {{ item.percent }}%
      </li>
    </ul>
  </div>
</template>
