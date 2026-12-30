<script setup>
import { computed, onMounted, ref } from 'vue'
import { request, uploadFile } from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import Icon from '@/components/base/Icon.vue'

const auth = useAuthStore()
const ui = useUiStore()
const root = '/admin/knowledge'
const api = (path = '', method = 'GET', body) =>
  request(root + path, { token: auth.token, method, body })
const items = ref([])
const selected = ref(null)
const tab = ref('docs')
const busy = ref(false)
const keyword = ref('')
const filter = ref('')
const question = ref('')
const results = ref(null)
const includeDraft = ref(false)
const draft = ref({})
const categories = computed(() => [...new Set(items.value.map(d => d.category))])
const visible = computed(() => items.value.filter(d =>
  (!filter.value || d.category === filter.value) && d.title.toLowerCase().includes(keyword.value.toLowerCase().trim())))
const published = computed(() => items.value.filter(d => d.published))
const total = computed(() => published.value.reduce((n, d) => n + d.count, 0))
const labels = { bm25: '关键词回退', hybrid: '混合检索', rerank: '混合检索 + 重排' }

async function run(fn) {
  if (busy.value) return
  busy.value = true
  try { await fn() }
  catch (e) { ui.toast(e.message || '操作失败，请重试', 'warn') }
  finally { busy.value = false }
}

async function select(doc) {
  selected.value = doc && !doc.builtin ? await api('/' + doc.id) : doc
  results.value = null
  includeDraft.value = false
}

async function refresh(id) {
  items.value = await api()
  if (!categories.value.includes(filter.value)) filter.value = ''
  await select(items.value.find(d => d.id === id) || items.value[0])
}
onMounted(() => run(() => refresh()))

function start() {
  draft.value = { category: '商城服务', title: '', content: '' }
  tab.value = 'new'
}

function edit(doc) {
  draft.value = { id: doc.id, version: doc.version, title: doc.title, category: doc.category, content: doc.content }
  tab.value = 'new'
}

function upload(event) {
  const file = event.target.files[0]
  if (!file) return
  event.target.value = ''
  if (file.size > 5 * 1024 * 1024) return ui.toast('请上传 5 MB 以内的文件', 'warn')
  if (draft.value.content && !window.confirm('使用文件内容替换当前标题和正文？')) return
  return run(async () => {
    Object.assign(draft.value, await uploadFile(root + '/parse', auth.token, file))
  })
}

async function save() {
  const { id, version, ...body } = draft.value
  const doc = id ? await api('/' + id + '?version=' + version, 'PUT', body) : await api('', 'POST', body)
  keyword.value = filter.value = ''
  tab.value = 'docs'
  await refresh(doc.id)
  ui.toast('草稿已分块，审核后即可发布')
}

async function publish(doc) {
  if (!doc.published && !window.confirm('发布后，买家可检索原文，相关片段可能发送给模型。确认不含内部或个人信息？')) return
  await api('/' + doc.id + '/publication', 'PUT', { published: !doc.published, version: doc.version })
  await refresh(doc.id)
  ui.toast(doc.published ? '已从购物指南下线' : '已发布到购物指南')
}

async function remove(doc) {
  if (!window.confirm('永久删除这份草稿及其分块？')) return
  await api('/' + doc.id + '?version=' + doc.version, 'DELETE')
  await refresh()
}

async function rebuild() {
  const data = await api('/reindex', 'POST')
  ui.toast('已重建 ' + data.count + ' 个片段的' + (data.dense ? '混合索引' : '关键词索引'))
}

async function compare() {
  results.value = await api('/compare', 'POST', {
    question: question.value.trim(),
    draft: includeDraft.value && !selected.value?.published ? selected.value.id : null
  })
}

function switchTab(next) {
  if (tab.value === 'new' && draft.value.content && !window.confirm('离开后将放弃未保存的正文，继续吗？')) return
  tab.value = next
  results.value = null
}
</script>

<template>
  <fieldset class="kb" :disabled="busy" :aria-busy="busy">
    <header>
      <button v-for="(name, key) in {docs:'文档库', test:'检索对比'}" :key="key"
        :class="{ active: tab === key }" @click="switchTab(key)">{{ name }}</button>
      <span class="spacer">{{ busy ? '处理中…' : published.length + ' 份已发布 · ' + total + ' 个片段' }}</span>
      <button class="plain" @click="run(rebuild)">重建索引</button>
      <button v-if="tab !== 'new'" class="primary" @click="start">＋ 导入文档</button>
    </header>
    <div v-if="tab === 'docs'" class="library">
      <aside>
        <div class="filters">
          <input v-model="keyword" type="search" placeholder="搜索标题" aria-label="搜索标题" />
          <select v-model="filter" aria-label="按分类筛选">
            <option value="">全部分类</option>
            <option v-for="cat in categories" :key="cat">{{ cat }}</option>
          </select>
        </div>
        <button v-for="d in visible" :key="d.id" class="entry" :aria-pressed="selected?.id === d.id" @click="run(() => select(d))">
          <Icon name="knowledge" :size="19" />
          <span><b>{{ d.title }}</b><small>{{ d.category }} · {{ d.count }} 个片段</small></span>
          <em :class="{ live: d.published }">{{ d.builtin ? '内置' : d.published ? '已发布' : '草稿' }}</em>
        </button>
        <p v-if="!visible.length && !busy">没有匹配的文档</p>
      </aside>
      <article v-if="selected && visible.some(d => d.id === selected.id)">
        <div class="row">
          <div class="title"><small>{{ selected.category }} · {{ selected.builtin ? '内置只读' : selected.updatedAt.slice(0,16).replace('T',' ') }}</small>
            <h2>{{ selected.title }}</h2></div>
          <button class="plain" @click="includeDraft = !selected.published; switchTab('test')">检索测试</button>
          <template v-if="!selected.builtin">
            <button v-if="!selected.published" class="plain" @click="edit(selected)">编辑</button>
            <button v-if="!selected.published" class="danger" @click="run(() => remove(selected))">删除</button>
            <button class="primary" @click="run(() => publish(selected))">{{ selected.published ? '下线' : '发布' }}</button>
          </template>
        </div>
        <p v-if="!selected.published">仅管理员可见。发布前请逐段检查内容和分块边界。</p>
        <section v-for="(chunk, i) in selected.chunks" :key="i">
          <small>片段 {{ String(i+1).padStart(2,'0') }} · {{ chunk.length }} 字</small>
          <p>{{ chunk }}</p>
        </section>
      </article>
      <article v-else><p>选择左侧文档查看分块。</p></article>
    </div>
    <form v-else-if="tab === 'new'" class="editor-box" @submit.prevent="run(save)">
      <h2>{{ draft.id ? '编辑草稿' : '导入购物指南' }}</h2>
      <label class="upload">选择文件或将文件拖入此处
        <small>PDF、DOCX、Markdown、TXT · 最大 5 MB · 扫描件请先识别文字</small>
        <input type="file" accept=".pdf,.docx,.md,.markdown,.txt" @change="upload" />
      </label>
      <div class="row">
        <label class="title">文档标题<input v-model.trim="draft.title" maxlength="80" required /></label>
        <label>分类<input v-model.trim="draft.category" list="categories" maxlength="32" required /></label>
        <datalist id="categories"><option v-for="cat in categories" :key="cat">{{ cat }}</option></datalist>
      </div>
      <label>正文<textarea v-model="draft.content" rows="9" maxlength="15000" required placeholder="也可以直接粘贴文字。保存后按段落和句子自动分块。" /></label>
      <div class="row"><small class="title">{{ draft.content.length }} / 15000 字 · 只保存文本，不保留原文件</small>
        <button type="button" @click="switchTab('docs')">取消</button><button class="primary">保存草稿并分块</button></div>
    </form>
    <article v-else class="test">
      <h2>用同一个问题对比召回结果</h2>
      <p>只检索文档，不调用生成模型。左侧为关键词结果，右侧为购物指南实际使用的检索结果。</p>
      <form class="row" @submit.prevent="run(compare)">
        <input v-model="question" maxlength="200" class="title" placeholder="例如，付款超时后订单会怎样？" @input="results = null" />
        <button class="primary" :disabled="!question.trim()">运行对比</button>
      </form>
      <label v-if="selected && !selected.published"><input v-model="includeDraft" type="checkbox" @change="results = null" /> 同时测试草稿《{{ selected.title }}》</label>
      <template v-if="results">
        <p>检索范围共 {{ results.count }} 个片段</p>
        <div class="compare">
          <div v-for="(name, key) in {bm25:'BM25 关键词检索', matches:labels[results.mode]}" :key="key">
            <h3>{{ name }}</h3>
            <section v-for="(d,i) in results[key]" :key="d.id"><b>{{ i+1 }} · {{ d.title }}</b><p>{{ d.text }}</p></section>
            <p v-if="!results[key].length">没有达到匹配阈值的片段</p>
          </div>
        </div>
      </template>
    </article>
  </fieldset>
</template>

<style scoped>
.kb { border: 0; min-width: 0; font-size: 14px; display: grid; gap: 16px; }
.kb header, .row, .entry, .filters { display: flex; align-items: center; gap: 12px; }
.kb header { border-bottom: 1px solid var(--line); gap: 18px; padding-bottom: 10px; }
header .active { font-weight: 700; color: var(--brand-deep); position: relative; }
header .active::after { content: ''; position: absolute; bottom: -19px; left: 0; width: 100%; height: 3px; background: var(--brand); }
.spacer { flex: 1; text-align: right; color: var(--mut); font-size: 13px; }
button:hover { color: var(--brand-deep); }
button:disabled { cursor: wait; opacity: .6; }
.plain, .primary { padding: 9px 14px; border-radius: 9px; font-weight: 600; }
.plain { background: var(--card); border: 1px solid var(--line); }
.primary { background: var(--brand); color: white; }
.primary:hover { background: var(--brand-deep); color: white; }
.danger { color: var(--red); }
.library, .editor-box, .test { border: 1px solid var(--line); border-radius: var(--radius); background: var(--card); }
.library { display: grid; grid-template-columns: minmax(310px, 31%) 1fr; height: max(470px, calc(100vh - 199px)); overflow: hidden; }
aside, article { overflow: auto; min-width: 0; }
aside { border-right: 1px solid var(--line); }
.filters { position: sticky; top: 0; background: var(--card); padding: 16px; gap: 8px; }
.filters select { width: 43%; }
.entry { width: 100%; text-align: left; padding: 15px 18px; border-left: 3px solid transparent; }
.entry span, .title { flex: 1; min-width: 0; }
.entry b { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.entry[aria-pressed=true] { background: var(--brand-soft); border-color: var(--brand); }
.entry svg { color: var(--mut); }
.entry[aria-pressed=true] svg { color: var(--brand); }
small { display: block; color: var(--mut); font-size: 12px; margin-top: 5px; font-weight: 400; }
em { color: var(--amber); font-size: 12px; }
.live { color: var(--green); }
article, .editor-box { padding: 26px; }
h2 { font-size: 21px; margin: 6px 0; overflow-wrap: anywhere; }
h3 { font-size: 15px; }
section { border-top: 1px solid var(--line); margin-top: 20px; padding-top: 16px; }
p { color: var(--ink-2); white-space: pre-wrap; line-height: 1.85; margin: 8px 0 15px; overflow-wrap: anywhere; }
aside p { padding: 18px; }
input:not([type=checkbox]), select, textarea { border: 1px solid var(--line); border-radius: 8px; padding: 10px; min-width: 0; width: 100%; background: var(--card); }
.kb :focus-visible, .upload:focus-within { outline: 2px solid var(--brand); outline-offset: 2px; }
.editor-box { display: grid; gap: 18px; }
.editor-box label { display: grid; gap: 8px; }
textarea { resize: vertical; line-height: 1.6; }
.upload { position: relative; padding: 24px; background: var(--bg); border: 1px dashed var(--mut); border-radius: 10px; text-align: center; }
.upload input { position: absolute; inset: 0; height: 100%; opacity: 0; cursor: pointer; }
.test form { margin: 16px 0; }
.compare { display: grid; grid-template-columns: 1fr 1fr; gap: 30px; margin-top: 24px; }
.compare > div { min-width: 0; overflow-wrap: anywhere; }
</style>
