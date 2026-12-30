<script setup>
/**
 * 折线图（纯手写 SVG，零图表库）
 * 设计稿里的曲线是写死的 path，这里改成用 14 天数据算出来的 path
 * 支持：销售额 / 订单量 两种口径、悬停显示某一天的数值
 */
import { computed, ref } from 'vue'

const props = defineProps({
  data: { type: Array, default: () => [] }, // [{ date, amount, orders }]
  mode: { type: String, default: 'amount' } // amount | orders
})

const W = 560
const H = 180
const TOP = 6
const BOTTOM = 174

const hoverIndex = ref(-1)
const svgRef = ref(null)

const values = computed(() => props.data.map((d) => (props.mode === 'amount' ? d.amount : d.orders)))

/** 取"好看"的刻度步长：1 / 2 / 2.5 / 5 / 10 × 10^n */
function niceStep(raw) {
  if (raw <= 0) return 1
  const pow = Math.pow(10, Math.floor(Math.log10(raw)))
  const base = raw / pow
  const mult = base <= 1 ? 1 : base <= 2 ? 2 : base <= 2.5 ? 2.5 : base <= 5 ? 5 : 10
  return mult * pow
}

const step = computed(() => niceStep(Math.max(1, ...values.value) / 3))
const maxValue = computed(() => step.value * 3)

/** 4 条横向网格线 + 刻度（从上到下） */
const ticks = computed(() =>
  [3, 2, 1, 0].map((k) => {
    const value = step.value * k
    return { value, y: BOTTOM - (value / maxValue.value) * (BOTTOM - TOP), label: formatAxis(value) }
  })
)

function formatAxis(v) {
  if (props.mode === 'orders') return String(Math.round(v))
  if (v >= 1000) return `¥${Number((v / 1000).toFixed(v % 1000 === 0 ? 0 : 1))}k`
  return `¥${Math.round(v)}`
}

const points = computed(() =>
  values.value.map((v, i) => ({
    x: values.value.length > 1 ? (i / (values.value.length - 1)) * W : W / 2,
    y: BOTTOM - (v / maxValue.value) * (BOTTOM - TOP),
    value: v,
    date: props.data[i]?.date || ''
  }))
)

/** 平滑曲线：相邻点之间用两次中点控制，视觉上和设计稿一致 */
const linePath = computed(() => {
  const ps = points.value
  if (!ps.length) return ''
  return ps.reduce((d, p, i) => {
    if (i === 0) return `M${p.x},${p.y}`
    const prev = ps[i - 1]
    const mid = (prev.x + p.x) / 2
    return `${d} C${mid},${prev.y} ${mid},${p.y} ${p.x},${p.y}`
  }, '')
})

const areaPath = computed(() => {
  const ps = points.value
  if (!ps.length) return ''
  return `${linePath.value} L${ps[ps.length - 1].x},${BOTTOM} L${ps[0].x},${BOTTOM} Z`
})

/** 底部只标 5 个日期 */
const xTicks = computed(() => {
  const ps = points.value
  if (!ps.length) return []
  const picks = [0, 1, 2, 3, 4].map((k) => Math.round((k * (ps.length - 1)) / 4))
  return [...new Set(picks)].map((i) => ({ date: ps[i].date, x: ps[i].x }))
})

function onMove(evt) {
  const svg = svgRef.value
  if (!svg || !points.value.length) return
  const rect = svg.getBoundingClientRect()
  const ratio = Math.min(1, Math.max(0, (evt.clientX - rect.left) / rect.width))
  hoverIndex.value = Math.round(ratio * (points.value.length - 1))
}

const hovered = computed(() => (hoverIndex.value >= 0 ? points.value[hoverIndex.value] : null))
const tooltipLeft = computed(() => (hovered.value ? (hovered.value.x / W) * 100 : 0))
const tooltipValue = computed(() => {
  if (!hovered.value) return ''
  return props.mode === 'amount' ? `¥${hovered.value.value.toLocaleString('zh-CN')}` : `${hovered.value.value} 单`
})
</script>

<template>
  <div class="chart-area">
    <div class="y-labels">
      <i v-for="t in ticks" :key="t.value">{{ t.label }}</i>
    </div>

    <div class="chart-canvas">
      <svg
        ref="svgRef"
        class="line-chart"
        viewBox="0 0 560 180"
        preserveAspectRatio="none"
        @mousemove="onMove"
        @mouseleave="hoverIndex = -1"
      >
        <line
          v-for="t in ticks"
          :key="`g-${t.value}`"
          x1="0"
          :y1="t.y"
          x2="560"
          :y2="t.y"
          class="grid"
        />
        <path :d="areaPath" class="area" />
        <path :d="linePath" class="line" />

        <g v-if="hovered">
          <line :x1="hovered.x" :y1="TOP" :x2="hovered.x" :y2="BOTTOM" class="guide" />
          <circle :cx="hovered.x" :cy="hovered.y" r="5" class="pt hover" />
        </g>
        <circle
          v-else-if="points.length"
          :cx="points[points.length - 1].x"
          :cy="points[points.length - 1].y"
          r="4"
          class="pt"
        />
      </svg>

      <div v-if="hovered" class="chart-tip" :style="{ left: `${tooltipLeft}%` }">
        <b>{{ tooltipValue }}</b>
        <span>{{ hovered.date }}</span>
      </div>
    </div>

    <div class="x-labels">
      <i v-for="t in xTicks" :key="t.date" :style="{ position: 'relative' }">{{ t.date }}</i>
    </div>
  </div>
</template>

<style scoped>
.chart-canvas {
  position: relative;
  flex: 1;
  min-height: 0;
}
.line-chart {
  width: 100%;
  height: 160px;
  display: block;
}
.line-chart .grid {
  stroke: #efede7;
  stroke-width: 1;
}
.line-chart .area {
  fill: rgba(255, 90, 45, 0.08);
  stroke: none;
}
.line-chart .line {
  fill: none;
  stroke: var(--brand);
  stroke-width: 2.5;
  stroke-linecap: round;
  vector-effect: non-scaling-stroke;
}
.line-chart .pt {
  fill: #fff;
  stroke: var(--brand);
  stroke-width: 2.5;
  vector-effect: non-scaling-stroke;
}
.line-chart .guide {
  stroke: #d5d1c9;
  stroke-width: 1;
  stroke-dasharray: 4 4;
  vector-effect: non-scaling-stroke;
}
.chart-tip {
  position: absolute;
  top: 0;
  transform: translateX(-50%);
  background: #23272b;
  color: #fff;
  border-radius: 8px;
  padding: 7px 11px;
  font-size: 12px;
  line-height: 1.5;
  white-space: nowrap;
  pointer-events: none;
  box-shadow: 0 8px 20px rgba(35, 35, 39, 0.2);
}
.chart-tip b {
  display: block;
  font-size: 13px;
}
.chart-tip span {
  opacity: 0.75;
  font-size: 11px;
}
.x-labels {
  display: flex;
  justify-content: space-between;
  font-size: 10px;
  color: #b9b5ad;
  padding-top: 4px;
}
</style>
