<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { request } from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const days = ref('7')
const channel = ref('all')
const data = ref({ daily: [], recent: [] })
const busy = ref(false)
const error = ref('')
const report = ref([])
const active = ref('')
const channels = { all: '全部入口', buyer: '购物助手', admin: '运营助手', guide: '购物指南', stream: '指南 · 流式', evaluation: '回答评测' }
const versions = ['v1', 'v2']
const trials = ref([])
const running = ref(false)
const stop = ref(false)
const trialError = ref('')
const completed = computed(() => trials.value.filter(t => versions.every(v => t[v]?.score != null)))
const average = v => completed.value.length
  ? (completed.value.reduce((sum,t) => sum + t[v].score,0) / completed.value.length).toFixed(1) : '—'
const peakStep = steps => Math.max(1,...steps.map(s => s.ms))
const states = { ok: '完成', pending: '待审批', retry: '重试', error: '异常', miss: '未通过', unscored: '未评分' }
onBeforeUnmount(() => { stop.value = true })
async function compare() {
  const count = data.value.quality.count
  if (!window.confirm('将向配置的模型发送 ' + count * 2 + ' 次评测请求，可能产生费用。继续运行？')) return
  trials.value = []
  running.value = true
  stop.value = false
  trialError.value = ''
  try {
    for (let i = 0; i < count; i++) {
      for (const version of versions) {
        if (stop.value) return
        const row = await request('/admin/ai/quality', {
          token: auth.token, method: 'POST', query: { case: i, version }
        })
        if (!trials.value[i]) trials.value.push({ question: row.question })
        trials.value[i][version] = row
      }
    }
  } catch (e) { trialError.value = e.message }
  finally { running.value = false }
}
const statuses = { ok: '完成', cached: '缓存命中', generated: '已生成', extract: '原文摘录', partial: '步骤异常', invalid: '引用异常',
  no_match: '依据不足', fallback: '生成降级', error: '失败', cancelled: '已中断' }
const modes = { bm25: '关键词', hybrid: '混合检索', rerank: '混合重排' }
const sum = name => data.value.daily.reduce((n, d) => n + d[name], 0)
const pct = (a, b) => b ? (100 * a / b).toFixed(1) + '%' : '—'
const ms = (n, count = 1) => count && n != null ? Math.round(n / count) + ' ms' : '—'
const price = cost => cost == null ? '—' : '¥' + cost.toFixed(6)
const peak = computed(() => Math.max(1, ...data.value.daily.map(d => d.requests)))
const cards = computed(() => [
  ['问答请求', sum('requests'), '失败 ' + sum('errors') + ' · 中断 ' + sum('cancelled')],
  ['平均耗时', ms(sum('elapsed'), sum('requests')), '首段文字 ' + ms(sum('firstMs'),sum('previews'))],
  ['已上报 Token', sum('reported') ? (sum('input') + sum('output')).toLocaleString() : '—',
    '用量回传 ' + sum('reported') + ' / ' + sum('calls') + ' 次模型调用'],
  ['已计价费用估算', sum('priced') ? price(sum('cost')) : '—', '计价 ' + sum('priced') + ' 次请求'],
  ['工具成功率', pct(sum('tools') - sum('toolErrors'), sum('tools')), '共 ' + sum('tools') + ' 次 · 失败 ' + sum('toolErrors')],
  ['指南缓存命中率', pct(sum('cached'), sum('guideRequests')), '复用 ' + sum('cached') + ' 次 · 指南请求 ' + sum('guideRequests') + ' 次'],
  ['检索非空率', pct(sum('retrieved'), sum('searches')), '检索 ' + sum('searches') + ' 次 · 生成降级 ' + sum('fallbacks')],
  ['有帮助占比', pct(sum('positive'),sum('positive')+sum('negative')), '有帮助 ' + sum('positive') + ' · 没帮助 ' + sum('negative')]
])
const known = computed(() => report.value.filter(r => r.expected))
const unknown = computed(() => report.value.filter(r => !r.expected))
const evaluation = computed(() => {
  const k = known.value
  const u = unknown.value
  return [
    ['首位命中', pct(k.filter(r => r.rank === 1).length,k.length)],
    ['前三命中', pct(k.filter(r => r.rank).length,k.length)],
    ['MRR@3', (k.reduce((n,r) => n + (r.rank ? 1 / r.rank : 0),0) / k.length).toFixed(3)],
    ['正确拒检', pct(u.filter(r => !r.titles.length).length,u.length)]
  ]
})
async function load(test = false) {
  busy.value = true
  error.value = ''
  if (test) report.value = []
  try {
    if (test) {
      report.value = await request('/admin/ai/evaluate', { token: auth.token, method: 'POST' })
    } else {
      active.value = ''
      data.value = await request('/admin/ai/overview', {
        token: auth.token, query: { days: days.value, channel: channel.value }
      })
    }
  } catch (e) {
    error.value = e.message
    if (!test) data.value = { daily: [], recent: [] }
  } finally { busy.value = false }
}
onMounted(() => load())
</script>

<template>
  <fieldset class="monitor" :disabled="busy" :aria-busy="busy">
    <header>
      <select v-model="channel" aria-label="入口" @change="load()">
        <option v-for="(label,key) in channels" :key="key" :value="key">{{ label }}</option>
      </select>
      <select v-model="days" aria-label="时间范围" @change="load()">
        <option value="1">今天</option><option value="7">近 7 天</option><option value="30">近 30 天</option>
      </select>
      <button @click="load()">{{ busy ? '处理中…' : '刷新' }}</button>
      <small>Langfuse {{ data.langfuse ? '已配置' : '未启用' }}</small>
    </header>
    <p v-if="error" role="alert">{{ error }}</p>
    <section class="numbers">
      <div v-for="[label,value,hint] in cards" :key="label">
        {{ label }}<strong>{{ value }}</strong><small>{{ hint }}</small>
      </div>
    </section>
    <section>
      <h3>每日请求量</h3>
      <div v-if="data.daily.length" class="bars">
        <div v-for="d in data.daily" :key="d.day" :title="d.day + ' · ' + d.requests + ' 次'">
          {{ d.requests }}<i :style="{height: 76*d.requests/peak + 'px'}" />{{ d.day.slice(5) }}
        </div>
      </div>
      <p v-else>此范围暂无请求。使用购物助手或购物指南后刷新即可查看。</p>
      <small>只展示有请求的日期。费用仅统计已配置单价且用量完整的请求，未回传的 Token 不计入合计。</small>
    </section>
    <section>
      <header><h3>购物指南检索评测</h3><button class="primary" @click="load(true)">运行 12 题评测</button></header>
      <p>使用当前已发布的资料，含 8 道有答案题和 4 道预期无答案题。只评测召回，不调用生成模型，不受上方筛选影响。</p>
      <template v-if="report.length">
        <div class="scores"><b v-for="[label,v] in evaluation" :key="label">{{ label }}　{{ v }}</b></div>
        <details><summary>逐题结果</summary>
          <table><thead><tr><th>问题</th><th>预期文档 ID</th><th>召回结果</th><th>判定</th></tr></thead>
            <tbody><tr v-for="r in report" :key="r.question">
              <td>{{ r.question }}</td><td>{{ r.expected || '无答案' }}</td>
              <td>{{ modes[r.route] }} · {{ r.titles.join(' / ') || '未召回' }}</td>
              <td>{{ r.rank ? '第 ' + r.rank + ' 位' : r.expected ? '漏检' : r.titles.length ? '误召回' : '正确拒检' }}</td>
            </tr></tbody>
          </table>
        </details>
      </template>
    </section>
    <section v-if="data.quality">
      <header><h3>购物指南回答评测</h3>
        <button v-if="running" class="primary" :disabled="stop" @click="stop = true">{{ stop ? '等待当前请求结束' : '停止后续请求' }}</button>
        <button v-else class="primary" @click="compare">对比两个版本</button>
      </header>
      <p>当前使用 {{ data.quality.active }}。两版共用 {{ data.quality.count }} 道题和内置资料，分别检验引用、关键词与拒答。运行会调用模型。刷新页面后可在最近请求查看评分，回答正文仅在本页展示。</p>
      <p v-if="trialError" role="alert">{{ trialError }}</p>
      <div v-if="trials.length" class="scores" aria-live="polite">
        <span>可比题目 {{ completed.length }} / {{ data.quality.count }}</span>
        <b v-for="v in versions" :key="v">{{ v }} 均分　{{ average(v) }}</b>
      </div>
      <small>v1 直接依据资料回答，v2 增加条件核对和引用限制。每题通过得 100 分，未通过得 0 分。仅统计两版均有分数的题目。</small>
      <table v-if="trials.length" class="trials">
        <thead><tr><th>固定题目</th><th>v1 基线</th><th>v2 条件核对</th></tr></thead>
        <tbody><tr v-for="t in trials" :key="t.question">
          <td>{{ t.question }}</td>
          <td v-for="v in versions" :key="v">
            <template v-if="t[v]">
              <b :class="{warn:t[v].score === 0}">{{ t[v].score ?? '—' }} · {{ t[v].reason }}</b>
              <p v-if="t[v].answer">{{ t[v].answer }}</p>
              <small v-if="t[v].ids.length">引用 {{ t[v].ids.join(' / ') }}</small>
            </template>
            <span v-else>—</span>
          </td>
        </tr></tbody>
      </table>
    </section>
    <section>
      <h3>最近请求 · 最多 30 条</h3>
      <table v-if="data.recent.length">
        <thead><tr><th>时间</th><th>入口</th><th>状态</th><th>耗时</th><th>Token 入 / 出</th><th>估算费用</th><th>反馈</th><th></th></tr></thead>
        <tbody>
          <template v-for="r in data.recent" :key="r.id">
            <tr>
              <td>{{ r.time.slice(5,19).replace('T',' ') }}</td><td>{{ channels[r.channel] }}</td>
              <td :class="{ warn: ['partial','fallback','error','invalid'].includes(r.status) }">{{ r.channel === 'evaluation' && r.steps.length ? states[r.steps[0].status] : statuses[r.status] }}</td>
              <td>{{ ms(r.elapsed) }}</td><td>{{ r.reported ? r.input + ' / ' + r.output : '—' }}</td>
              <td>{{ price(r.cost) }}</td><td>{{ r.feedback ? r.feedback === 1 ? '有帮助' : '没帮助' : '—' }}</td>
              <td><button @click="active = active === r.id ? '' : r.id">{{ active === r.id ? '收起' : '详情' }}</button></td>
            </tr>
            <tr v-if="active === r.id"><td class="detail" colspan="8">
              <code>{{ r.id }}</code> · {{ r.calls ? r.model : '未调用模型' }} · 用量回传 {{ r.reported }}/{{ r.calls }}
              <p v-if="r.route">{{ modes[r.route] }} · 召回 {{ r.hits }} 个片段 · 首段文字 {{ ms(r.firstMs) }}</p>
              <div v-if="r.steps.length" class="trace">
                <small>执行顺序 · 条长表示相对耗时。专家汇总已包含缩进步骤，Token 按输入 / 输出展示。</small>
                <div v-for="(s,i) in r.steps" :key="i" :class="{child:s.nested, warn:['error','miss'].includes(s.status)}">
                  <span>{{ i+1 }}　{{ s.label }}</span>
                  <span class="rail"><i :style="{width:100*s.ms/peakStep(r.steps)+'%'}"></i></span>
                  <span>{{ ms(s.ms) }}</span>
                  <span>{{ s.reported ? s.input+' / '+s.output : '—' }}{{ s.reported && s.reported < s.calls ? '（部分）' : '' }}</span>
                  <span>{{ states[s.status] || s.status }}</span>
                </div>
              </div>
            </td></tr>
          </template>
        </tbody>
      </table>
      <p v-else>暂无调用记录</p>
    </section>
  </fieldset>
</template>

<style scoped>
.monitor { border: 0; min-width: 0; display: grid; gap: 16px; font-size: 14px; }
header, .scores { display: flex; align-items: center; gap: 12px; }
header small, .primary { margin-left: auto; }
button, select { border: 1px solid var(--line); padding: 8px 14px; border-radius: 8px; background: var(--card); }
button:hover { color: var(--brand-deep); }
button:disabled { opacity: .65; cursor: wait; }
.primary { background: var(--brand); color: white; }
.primary:hover { background: var(--brand-deep); color: white; }
section { padding: 20px; background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); overflow-x: auto; }
.numbers { display: grid; grid-template-columns: repeat(4,1fr); row-gap: 24px; }
.numbers div { padding: 0 14px; border-left: 2px solid var(--line); }
.numbers div:first-child { border-color: var(--brand); }
strong { display: block; font-size: 23px; margin: 6px 0; font-variant-numeric: tabular-nums; }
small, p { color: var(--mut); font-size: 13px; line-height: 1.6; }
p { margin-top: 8px; }
.bars { display: flex; margin: 12px 0; gap: 14px; align-items: end; overflow-x: auto; }
.bars div { min-width: 38px; flex: 1; text-align: center; font-size: 12px; color: var(--ink-2); }
.bars i { display: block; background: var(--brand); border-radius: 4px 4px 0 0; max-width: 42px; margin: 5px auto; min-height: 2px; }
.scores { gap: 24px; padding: 18px 0; flex-wrap: wrap; }
.trials { min-width: 620px; table-layout: fixed; }
.trials td { vertical-align: top; overflow-wrap: anywhere; }
.trials th:first-child { width: 24%; }
.trace { margin-top: 14px; min-width: 660px; font-variant-numeric: tabular-nums; }
.trace div { display: grid; grid-template-columns: minmax(235px, 2fr) 1fr 84px 116px 54px; align-items: center; text-align: right; gap: 12px; padding: 9px 0; border-bottom: 1px solid var(--line); }
.trace span:first-child { text-align: left; }
.trace .child { padding-left: 20px; font-size: 12px; color: var(--mut); }
.rail { background: var(--line); height: 6px; border-radius: 4px; }
.rail i { display: block; height: 100%; background: var(--brand); border-radius: inherit; }
.child .rail i { background: var(--mut); }
.warn .rail i { background: var(--red); }
@media (max-width: 760px) {
  header { flex-wrap: wrap; }
  .numbers { grid-template-columns: repeat(2, minmax(0,1fr)); }
  section { padding: 12px; }
}
summary { cursor: pointer; color: var(--brand-deep); }
table { width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13px; text-align: left; }
td,th { padding: 12px 8px; border-bottom: 1px solid var(--line); }
th, .detail { background: var(--bg); }
td button { border: none; padding: 0; color: var(--brand-deep); }
.warn, [role=alert] { color: var(--red); }
</style>
