<script setup>
/**
 * 后台 · 新增 / 编辑商品（对接商品管理 API）
 *
 * 数据模型是规范化的：规格属性（sp_product_spec）+ SKU 组合（sp_sku）+ 图集（sp_product_image）
 * 交互：填规格 → 自动生成 SKU 矩阵 → 逐行改价格/库存 → 保存
 */
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { request } from '@/api/http'
import Icon from '@/components/base/Icon.vue'
import {
  createAdminProduct,
  getAllCategories,
  getAdminProduct,
  updateAdminProduct,
  uploadImage
} from '@/api/adminCatalogApi'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const auth = useAuthStore()

const isEdit = computed(() => Boolean(route.params.id))
const loading = ref(false)
const saving = ref(false)
const categories = ref([])

const form = reactive({
  name: '',
  subtitle: '',
  categoryId: '',
  brand: '拾光',
  price: '',
  marketPrice: '',
  stock: '',
  sku: '',
  description: '',
  images: ['', '', '', ''],
  onSale: true,
  limited: false,
  presale: false,
  scheduleAt: '',
  specs: [
    { name: '颜色', values: '雾黑,象牙白,珊瑚橙' },
    { name: '版本', values: '标准版,降噪 Pro+100' }
  ],
  noReason: true,
  freeShip: true
})

/** SKU 矩阵：[{ spec: {颜色:'雾黑',版本:'标准版'}, price, stock }] */
const skuRows = ref([])
/** 用户是否手动改过 SKU 行（没改过就跟着售价/库存自动刷新） */
const skuDirty = ref(false)
const errors = reactive({})
const edRef = ref(null)
const suggestion = ref(null)
const analyzing = ref(false)
watch(() => form.images[0], () => { suggestion.value = null })

async function suggestCopy(rewrite = false) {
  const cover = form.images[0]
  analyzing.value = true
  try {
    const data = await request('/admin/vision/suggest', {
      token: auth.token, method: 'POST', body: { cover, rewrite }
    })
    if (cover === form.images[0]) suggestion.value = data
  } catch (err) {
    ui.toast(err.message, 'warn')
  } finally {
    analyzing.value = false
  }
}

function applyCopy() {
  if ((form.name || form.subtitle || edRef.value?.textContent.trim()) &&
    !window.confirm('替换现有商品名称、副标题和详情描述？其他字段会保留。')) return
  const data = suggestion.value
  form.name = data.name
  form.subtitle = data.subtitle
  edRef.value.textContent = data.description
  syncDescription()
  suggestion.value = null
  ui.toast('已填入表单，请核对后手动保存')
}
const fileRefs = ref([])
const uploading = ref(-1)

/* ---------------- 初始化 ---------------- */
onMounted(async () => {
  categories.value = await getAllCategories(auth.token)
  if (!isEdit.value) {
    buildSkuRows(false)
    return
  }
  loading.value = true
  try {
    const p = await getAdminProduct(auth.token, route.params.id)
    Object.assign(form, {
      name: p.name,
      subtitle: p.subtitle || '',
      categoryId: String(p.categoryId),
      brand: p.brand || '',
      price: p.price == null ? '' : String(Number(p.price)),
      marketPrice: p.marketPrice == null ? '' : String(Number(p.marketPrice)),
      stock: String(p.stock ?? ''),
      sku: p.sku || '',
      description: p.description || '',
      images: [p.images?.[0] || '', p.images?.[1] || '', p.images?.[2] || '', p.images?.[3] || ''],
      onSale: !p.offShelf,
      specs: (p.specs || []).map((s) => ({
        name: s.name,
        values: (s.values || [])
          .map((v) => (typeof v === 'string' ? v : `${v.label}${v.delta > 0 ? `+${v.delta}` : ''}`))
          .join(',')
      })),
      noReason: (p.services || []).some((s) => s.includes('无理由')),
      freeShip: (p.services || []).some((s) => s.includes('包邮'))
    })
    skuRows.value = (p.skus || []).map((sku) => ({
      spec: { ...(sku.spec || {}) },
      price: Number(sku.price),
      stock: Number(sku.stock)
    }))
    if (!skuRows.value.length) buildSkuRows(false)
    skuDirty.value = true
    if (edRef.value) edRef.value.innerHTML = form.description || ''
  } catch (e) {
    ui.toast(e?.message || '商品加载失败', 'warn')
    router.replace('/admin/products')
  } finally {
    loading.value = false
  }
})

/* ---------------- 规格 → SKU 矩阵 ---------------- */
/** "雾黑,象牙白" / "标准版,降噪 Pro+100" → [{label, delta}] */
function parseValues(csv) {
  return String(csv || '')
    .split(',')
    .map((raw) => raw.trim())
    .filter(Boolean)
    .map((raw) => {
      const match = raw.match(/^(.*?)\+(\d+(?:\.\d+)?)$/)
      return match ? { label: match[1].trim(), delta: Number(match[2]) } : { label: raw, delta: 0 }
    })
}

const activeSpecs = computed(() =>
  form.specs
    .map((s) => ({ name: s.name.trim(), values: parseValues(s.values) }))
    .filter((s) => s.name && s.values.length)
)

/** 笛卡尔积：规格组合决定 SKU 行数 */
function buildSkuRows(keepExisting = true) {
  const specs = activeSpecs.value
  const basePrice = Number(form.price) || 0
  const baseStock = Number(form.stock) || 0
  if (!specs.length) {
    skuRows.value = []
    return
  }

  let combos = [{}]
  for (const spec of specs) {
    const next = []
    for (const partial of combos) {
      for (const value of spec.values) {
        next.push({ ...partial, [spec.name]: value.label, __delta: (partial.__delta || 0) + value.delta })
      }
    }
    combos = next
  }

  const previous = new Map()
  if (keepExisting) {
    skuRows.value.forEach((row) => previous.set(specKeyOf(row.spec), row))
  }

  skuRows.value = combos.map((combo) => {
    const { __delta, ...spec } = combo
    const key = specKeyOf(spec)
    const old = previous.get(key)
    return {
      spec,
      price: old ? old.price : basePrice + __delta,
      stock: old ? old.stock : specs.length === 1 ? baseStock : Math.floor(baseStock / combos.length)
    }
  })
}

function specKeyOf(spec) {
  return Object.keys(spec)
    .sort()
    .map((k) => `${k}=${spec[k]}`)
    .join(';')
}

watch(
  [
    () => form.specs.map((s) => `${s.name}|${s.values}`).join('~'),
    () => form.price,
    () => form.stock
  ],
  () => buildSkuRows(skuDirty.value)
)

const totalSkuStock = computed(() => skuRows.value.reduce((sum, row) => sum + (Number(row.stock) || 0), 0))

/* ---------------- 图片上传 ---------------- */
function pickImage(index) {
  fileRefs.value[index]?.click()
}

async function onFile(index, event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  if (!/^image\//.test(file.type)) {
    ui.toast('请选择图片文件', 'warn')
    return
  }
  uploading.value = index
  try {
    const res = await uploadImage(auth.token, file)
    form.images[index] = res.url
    ui.toast('图片已上传')
  } catch (e) {
    ui.toast(e?.message || '上传失败', 'warn')
  } finally {
    uploading.value = -1
  }
}

function clearImage(index) {
  form.images[index] = ''
}

/* ---------------- 描述工具条 ---------------- */
function exec(command) {
  document.execCommand(command)
  edRef.value?.focus()
}

function syncDescription() {
  form.description = edRef.value?.innerHTML || ''
}

/* ---------------- 校验与提交 ---------------- */
function validate() {
  Object.keys(errors).forEach((k) => delete errors[k])
  if (!form.name.trim()) errors.name = '请填写商品名称'
  if (!form.categoryId) errors.categoryId = '请选择商品分类'
  if (!String(form.price).trim()) errors.price = '请填写售价'
  else if (!(Number(form.price) > 0)) errors.price = '售价必须大于 0'
  if (!String(form.stock).trim()) errors.stock = '请填写库存数量'
  else if (Number(form.stock) < 0 || Number.isNaN(Number(form.stock))) errors.stock = '库存必须是非负数字'
  return Object.keys(errors).length === 0
}

async function save() {
  if (saving.value) return
  if (!validate()) {
    ui.toast('还有必填项没填好', 'warn')
    return
  }
  saving.value = true
  try {
    const specs = activeSpecs.value.map((s) => ({ name: s.name, values: s.values }))
    const skus = skuRows.value.map((row) => ({
      spec: row.spec,
      price: Number(row.price) || Number(form.price),
      stock: Number(row.stock) || 0
    }))

    const payload = {
      sku: form.sku.trim() || null,
      name: form.name.trim(),
      subtitle: form.subtitle.trim(),
      brand: form.brand.trim() || '拾光',
      categoryId: Number(form.categoryId),
      price: Number(form.price),
      marketPrice: Math.max(Number(form.marketPrice) || 0, Number(form.price)),
      // 有 SKU 时库存以后端汇总为准，这里只是兜底
      stock: Number(form.stock) || 0,
      offShelf: !form.onSale,
      tags: [],
      services: [form.noReason ? '7 天无理由退货' : '', form.freeShip ? '包邮' : ''].filter(Boolean),
      description: form.description,
      images: form.images.filter(Boolean),
      specs,
      skus
    }

    if (isEdit.value) {
      await updateAdminProduct(auth.token, route.params.id, payload)
      ui.toast('商品已保存')
    } else {
      await createAdminProduct(auth.token, payload)
      ui.toast('新增商品成功')
    }
    router.push('/admin/products')
  } catch (e) {
    ui.toast(e?.message || '保存失败', 'warn')
  } finally {
    saving.value = false
  }
}

function cancel() {
  router.push('/admin/products')
}

function toggle(key) {
  form[key] = !form[key]
}

function addSpec() {
  if (form.specs.length >= 6) {
    ui.toast('最多添加 6 个销售规格', 'warn')
    return
  }
  form.specs.push({ name: '', values: '' })
}

function removeSpec(index) {
  form.specs.splice(index, 1)
}

/** 把当前「售价」按规格加价重新铺到所有 SKU 行上 */
function resetSkuPrices() {
  const specs = activeSpecs.value
  const basePrice = Number(form.price) || 0
  const deltaOf = (spec, label) => {
    const hit = spec.values.find((v) => v.label === label)
    return hit ? hit.delta : 0
  }
  skuRows.value = skuRows.value.map((row) => {
    let delta = 0
    for (const spec of specs) {
      const label = row.spec[spec.name]
      if (label) delta += deltaOf(spec, label)
    }
    return { ...row, price: basePrice + delta }
  })
  ui.toast('SKU 价格已按售价刷新')
}
</script>

<template>
  <Teleport defer to="#tb-actions-extra">
    <button class="btn-ghost" @click="cancel">取消</button>
    <button class="btn-primary" :disabled="saving" @click="save">
      {{ saving ? '保存中…' : form.onSale ? '保存并上架' : '保存' }}
    </button>
  </Teleport>

  <div v-if="loading" class="form-grid">
    <div class="form-main"><div class="form-card sk" style="height: 320px" /></div>
    <aside class="form-side"><div class="form-card sk" style="height: 180px" /></aside>
  </div>

  <div v-else class="form-grid">
    <!-- 左：主体信息 -->
    <div class="form-main">
      <div class="form-card">
        <div class="fc-head">
          <span>基本信息</span>
          <em>必填项标注 *</em>
        </div>

        <div class="form-row">
          <label><b>*</b> 商品名称</label>
          <input v-model="form.name" class="inp" :class="{ err: errors.name }" placeholder="请输入商品名称，如：无线蓝牙耳机 · 雾黑">
          <p v-if="errors.name" class="f-err">{{ errors.name }}</p>
        </div>

        <div class="form-row">
          <label>商品副标题</label>
          <input v-model="form.subtitle" class="inp" placeholder="一句话卖点，将展示在商品卡下方">
        </div>

        <div class="form-row two">
          <div class="f-cell">
            <label><b>*</b> 商品分类</label>
            <select v-model="form.categoryId" class="inp" :class="{ err: errors.categoryId }">
              <option value="">请选择分类</option>
              <option v-for="c in categories" :key="c.id" :value="String(c.id)">{{ c.name }}</option>
            </select>
            <p v-if="errors.categoryId" class="f-err">{{ errors.categoryId }}</p>
          </div>
          <div class="f-cell">
            <label>品牌</label>
            <input v-model="form.brand" class="inp" placeholder="如：拾光">
          </div>
        </div>

        <div class="form-row three">
          <div class="f-cell">
            <label><b>*</b> 售价（元）</label>
            <input v-model="form.price" class="inp" :class="{ err: errors.price }" inputmode="decimal" placeholder="0.00">
            <p v-if="errors.price" class="f-err">{{ errors.price }}</p>
          </div>
          <div class="f-cell">
            <label>市场价（元）</label>
            <input v-model="form.marketPrice" class="inp" inputmode="decimal" placeholder="0.00">
          </div>
          <div class="f-cell">
            <label><b>*</b> 库存数量</label>
            <input v-model="form.stock" class="inp" :class="{ err: errors.stock }" inputmode="numeric" placeholder="0">
            <p v-if="errors.stock" class="f-err">{{ errors.stock }}</p>
          </div>
        </div>

        <div class="form-row">
          <label>SKU 编码</label>
          <input v-model="form.sku" class="inp" placeholder="留空将由系统自动生成">
        </div>
      </div>

      <!-- 图片 -->
      <div class="form-card">
        <div class="fc-head">
          <span>商品图片</span>
          <em>支持 JPG / PNG / WEBP，单张不超过 5MB；第 1 张为主图</em>
        </div>
        <div class="vision-copy">
          <button type="button" class="btn-ghost" :disabled="analyzing || !form.images[0] || uploading === 0" @click="suggestCopy()">
            {{ analyzing ? '分析主图中…' : '从主图起草文案' }}
          </button>
          <small>{{ suggestion?.generated ? 'AI 改写结果，请核对后使用' : '识别品类并匹配文案模板，应用前请核对' }}</small>
          <template v-if="suggestion">
            <p><b>{{ suggestion.name }}</b> · {{ suggestion.subtitle }}</p>
            <p>{{ suggestion.description }}</p>
            <button type="button" class="btn-ghost" :disabled="analyzing" @click="suggestCopy(true)">AI 改写（仅发送品类名）</button>
            <button type="button" class="btn-primary" :disabled="analyzing" @click="applyCopy">应用到表单</button>
            <button type="button" class="btn-ghost" :disabled="analyzing" @click="suggestion = null">放弃</button>
          </template>
        </div>
        <div class="upload-grid">
          <div
            v-for="(img, i) in form.images"
            :key="i"
            class="upload-main"
            :class="{ 'has-img': img, sub: i > 0 }"
            @click="pickImage(i)"
          >
            <template v-if="img">
              <span class="up-img" :style="{ backgroundImage: `url(${img})` }" />
              <button type="button" class="up-del" title="移除" @click.stop="clearImage(i)">
                <Icon name="close" />
              </button>
            </template>
            <template v-else>
              <div class="up-plus">{{ uploading === i ? '…' : '＋' }}</div>
              <span>{{ uploading === i ? '上传中' : i === 0 ? '上传主图' : `副图 ${i + 1}` }}</span>
            </template>
            <input
              :ref="(el) => (fileRefs[i] = el)"
              type="file"
              accept="image/*"
              hidden
              @change="onFile(i, $event)"
            >
          </div>
        </div>
      </div>

      <!-- 描述 -->
      <div class="form-card">
        <div class="fc-head">
          <span>商品描述</span>
          <em>支持图文混排（演示：加粗 / 斜体 / 下划线）</em>
        </div>
        <div class="editor">
          <div class="ed-toolbar">
            <button type="button" @click="exec('bold')"><b>B</b></button>
            <button type="button" @click="exec('italic')"><em>I</em></button>
            <button type="button" @click="exec('underline')"><u>U</u></button>
            <button type="button" @click="exec('insertUnorderedList')">▪</button>
          </div>
          <div
            ref="edRef"
            class="ed-body ed-input"
            contenteditable="true"
            data-placeholder="在此输入商品的详细描述、卖点与参数说明…"
            @input="syncDescription"
            @blur="syncDescription"
          />
        </div>
      </div>
    </div>

    <!-- 右：发布设置 / 属性 / 售后 -->
    <aside class="form-side">
      <div class="form-card side">
        <div class="fc-head"><span>发布设置</span></div>
        <div class="switch-row">
          <span>上架状态</span>
          <button type="button" class="switch" :class="{ on: form.onSale }" @click="toggle('onSale')"><i /></button>
        </div>
        <div class="switch-row">
          <span>限时特惠</span>
          <button type="button" class="switch" :class="{ on: form.limited }" @click="toggle('limited')"><i /></button>
        </div>
        <div class="switch-row">
          <span>开启预售</span>
          <button type="button" class="switch" :class="{ on: form.presale }" @click="toggle('presale')"><i /></button>
        </div>
        <div class="form-row">
          <label>定时上架</label>
          <input v-model="form.scheduleAt" class="inp" placeholder="立即上架 / 选择时间">
        </div>
      </div>

      <div class="form-card side">
        <div class="fc-head"><span>商品属性</span></div>
        <div class="attr">
          <div class="attr-head">
            <span>销售规格</span>
            <button type="button" class="attr-add" @click="addSpec">＋ 添加规格</button>
          </div>
          <div v-for="(spec, i) in form.specs" :key="i" class="attr-row">
            <span class="ck on" />
            <div class="attr-fields">
              <input v-model="spec.name" class="inp" placeholder="规格名，如：颜色">
              <input v-model="spec.values" class="inp" placeholder="可选值，逗号分隔；加价写 +50">
            </div>
            <button type="button" class="attr-del" @click="removeSpec(i)">删除</button>
          </div>
          <p v-if="!form.specs.length" class="form-tip">还没有规格，保存时会生成一条「默认」SKU</p>
        </div>
      </div>

      <div class="form-card side">
        <div class="fc-head"><span>售后与物流</span></div>
        <div class="switch-row">
          <span>支持 7 天无理由</span>
          <button type="button" class="switch" :class="{ on: form.noReason }" @click="toggle('noReason')"><i /></button>
        </div>
        <div class="switch-row">
          <span>包邮</span>
          <button type="button" class="switch" :class="{ on: form.freeShip }" @click="toggle('freeShip')"><i /></button>
        </div>
      </div>
    </aside>
  </div>

  <!-- SKU 矩阵 -->
  <div v-if="!loading && skuRows.length" class="form-card sku-card">
    <div class="fc-head">
      <span>SKU 与库存（{{ skuRows.length }} 个组合）</span>
      <div class="sku-head-actions">
        <em>售价/库存按组合单独设置；商品售价取最低 SKU 价，库存汇总 {{ totalSkuStock }}</em>
        <button type="button" class="sku-sync" @click="resetSkuPrices">按售价刷新</button>
      </div>
    </div>
    <table class="sku-table">
      <thead>
        <tr>
          <th>规格组合</th>
          <th style="width: 140px">售价（元）</th>
          <th style="width: 140px">库存</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, i) in skuRows" :key="i">
          <td>{{ Object.values(row.spec).join(' / ') }}</td>
          <td><input v-model.number="row.price" class="inp" inputmode="decimal" @input="skuDirty = true"></td>
          <td><input v-model.number="row.stock" class="inp" inputmode="numeric" @input="skuDirty = true"></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.vision-copy { background: var(--bg); padding: 12px 16px; margin-bottom: 14px; border-radius: 10px; line-height: 1.7; }
.vision-copy p { margin: 8px 0; }
.vision-copy button { margin-right: 12px; }
.vision-copy small { color: var(--mut); }
.vision-copy button:disabled { opacity: .5; cursor: not-allowed; }

.switch {
  border: none;
  padding: 0;
}
.ed-toolbar button {
  width: 30px;
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  font-size: 14px;
  color: var(--ink-2);
  background: none;
  border: none;
}
.ed-toolbar button:hover {
  background: #efece6;
}
.ed-input {
  min-height: 120px;
  outline: none;
  color: var(--ink);
}
.ed-input:empty::before {
  content: attr(data-placeholder);
  color: #b9b5ad;
}
.form-card .inp.err {
  border-color: var(--red);
  background: #fffafa;
}
.attr-fields {
  display: flex;
  gap: 6px;
  flex: 1;
  min-width: 0;
}
.attr-fields .inp {
  background: #fff;
}
.sku-card {
  margin-top: 16px;
}
.sku-head-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}
.sku-sync {
  font-size: 12px;
  color: var(--brand);
  background: var(--brand-soft);
  border: none;
  border-radius: 7px;
  padding: 5px 10px;
}
.sku-sync:hover {
  background: #ffe4d9;
}
.sku-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.sku-table th {
  text-align: left;
  font-weight: 500;
  color: var(--mut);
  font-size: 12px;
  padding: 8px 10px;
  border-bottom: 1px solid var(--line);
}
.sku-table td {
  padding: 8px 10px;
  border-bottom: 1px solid #f5f3ee;
  color: var(--ink-2);
}
.sku-table .inp {
  background: #fff;
}
</style>
