<script setup>
/**
 * 商品详情：图集 + 价格 + 规格选择（影响价格）+ 数量 + 加购/立即购买
 */
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ProductCard from '@/components/web/ProductCard.vue'
import Icon from '@/components/base/Icon.vue'
import DStepper from '@/components/base/DStepper.vue'
import { request } from '@/api/http'
import { getProduct } from '@/api/shopApi'
import { money, stockText } from '@/utils/format'
import { useCartStore } from '@/stores/cart'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const cart = useCartStore()
const ui = useUiStore()

const loading = ref(true)
const product = ref(null)
const recommend = ref([])
const visual = ref([])
const finding = ref(false)

async function similar() {
  const id = product.value.id
  finding.value = true
  try {
    const items = await request('/shop/vision/similar/' + id)
    if (product.value?.id !== id) return
    visual.value = items
    if (!items.length) ui.toast('暂无其他相似主图，试试下方推荐', 'warn')
  } catch (err) {
    ui.toast(err.message, 'warn')
  } finally {
    finding.value = false
  }
}
const imgIndex = ref(0)
const qty = ref(1)
const selected = ref({})
const favorite = ref(false)

/** 规格项取值列表（版本带加价） */
function valuesOf(spec) {
  return spec.values.map((v) => (typeof v === 'string' ? { label: v, delta: 0 } : { ...v }))
}

async function load(id) {
  loading.value = true
  try {
    const res = await getProduct(id)
    product.value = res.product
    recommend.value = res.recommend
    visual.value = []
    imgIndex.value = 0
    qty.value = 1
    favorite.value = false
    // 默认选中每个规格的第一项
    const init = {}
    res.product.specs.forEach((spec) => {
      init[spec.name] = valuesOf(spec)[0].label
    })
    selected.value = init
  } catch (e) {
    ui.toast(e?.message || '商品加载失败', 'warn')
    router.replace('/products')
  } finally {
    loading.value = false
  }
}

watch(() => route.params.id, (id) => id && load(id), { immediate: true })

/** 规格加价（当 SKU 未命中时的兜底） */
const specDelta = computed(() => {
  if (!product.value) return 0
  let delta = 0
  product.value.specs.forEach((spec) => {
    const hit = valuesOf(spec).find((v) => v.label === selected.value[spec.name])
    if (hit) delta += hit.delta
  })
  return delta
})

/** 当前选中的 SKU（后端 sp_sku：组合 → 独立价格/库存） */
const currentSku = computed(() => {
  if (!product.value?.skus?.length) return null
  return (
    product.value.skus.find((sku) => {
      const spec = sku.spec || {}
      const keys = Object.keys(spec)
      return keys.length > 0 && keys.every((k) => spec[k] === selected.value[k])
    }) || null
  )
})

const price = computed(() => {
  if (!product.value) return 0
  if (currentSku.value) return Number(currentSku.value.price)
  return Number(product.value.price) + specDelta.value
})

const specLabel = computed(() =>
  Object.entries(selected.value)
    .map(([k, v]) => `${k}：${v}`)
    .join(' / ')
)
/** 当前可用库存：优先取 SKU，退化为商品总库存 */
const currentStock = computed(() => {
  if (currentSku.value) return currentSku.value.stock
  return product.value?.stock ?? 0
})
/** 后台把商品下架后，用户端详情页要如实显示「已下架」，不可购买 */
const offShelf = computed(() => Boolean(product.value?.offShelf))
const soldOut = computed(() => (product.value ? currentStock.value <= 0 || product.value.offShelf : false))
const maxQty = computed(() => Math.max(1, Math.min(99, currentStock.value || 1)))

function pick(specName, label) {
  selected.value = { ...selected.value, [specName]: label }
}

async function addToCart(goCart = false) {
  if (!product.value) return
  if (soldOut.value) {
    ui.toast(offShelf.value ? '该商品已下架' : '该商品暂时缺货，换个规格试试', 'warn')
    return
  }
  try {
    await cart.add(
      { ...product.value, price: price.value },
      {
        spec: specLabel.value,
        specMap: { ...selected.value },
        skuId: currentSku.value?.id || null,
        qty: qty.value
      }
    )
  } catch (e) {
    ui.toast(e?.message || '加入购物车失败', 'warn')
    return
  }
  if (goCart) {
    router.push('/cart')
    return
  }
  ui.toast(`已加入购物车 · ${product.value.name}`)
}

function toggleFav() {
  favorite.value = !favorite.value
  ui.toast(favorite.value ? '已收藏，可在「我的收藏」查看' : '已取消收藏')
}
</script>

<template>
  <div v-if="loading" class="web-main">
    <div class="detail-main">
      <div class="sk" style="width: 520px; height: 520px" />
      <div style="flex: 1; display: flex; flex-direction: column; gap: 14px">
        <div class="sk" style="height: 76px" />
        <div class="sk sk-line" style="width: 60%" />
        <div class="sk sk-line" style="width: 80%" />
        <div class="sk" style="height: 120px" />
      </div>
    </div>
  </div>

  <template v-else-if="product">
    <div class="crumb">
      <span @click="router.push('/')">首页</span> /
      <router-link :to="{ path: '/products', query: { category: product.categoryName || undefined } }">
        {{ product.categoryName || '全部商品' }}
      </router-link> /
      <b>{{ product.name }}</b>
    </div>

    <main class="web-main detail-main">
      <!-- 图集 -->
      <div class="detail-gallery">
        <div class="dg-main">
          <img :src="product.images[imgIndex]" :alt="product.name">
        </div>
        <div class="dg-thumbs">
          <span
            v-for="(img, i) in product.images"
            :key="i"
            :class="{ on: imgIndex === i }"
            @click="imgIndex = i"
          >
            <img :src="img" :alt="`${product.name} 图 ${i + 1}`">
          </span>
        </div>
      </div>

      <!-- 信息区 -->
      <div class="detail-info">
        <div class="di-price">
          <b><i>¥</i>{{ price }}</b>
          <span v-if="product.marketPrice > price" class="d-old">{{ money(product.marketPrice) }}</span>
          <span class="d-tag">{{ specDelta > 0 ? '规格加价已计入' : '限时特惠' }}</span>
        </div>

        <h1>{{ product.name }}</h1>
        <p class="di-sub">{{ product.subtitle }}</p>

        <div class="di-promo">
          <span>券</span> 新人立减 ¥20 · 满 300 减 50 · 包邮
        </div>

        <div class="di-sell">
          <span>已售 <b>{{ product.sales.toLocaleString('zh-CN') }}</b></span>
          <span>好评率 <b>98%</b></span>
          <span>库存 <b>{{ stockText(currentStock) }}</b></span>
        </div>

        <div class="di-block">
          <div v-for="spec in product.specs" :key="spec.name" class="di-row">
            <span class="lbl">{{ spec.name }}</span>
            <div class="chips">
              <i
                v-for="v in valuesOf(spec)"
                :key="v.label"
                :class="{ on: selected[spec.name] === v.label, disabled: soldOut }"
                @click="!soldOut && pick(spec.name, v.label)"
              >
                {{ v.label }}<template v-if="v.delta > 0"> +¥{{ v.delta }}</template>
              </i>
            </div>
          </div>

          <div class="di-row">
            <span class="lbl">数量</span>
            <DStepper v-model="qty" :max="maxQty" />
          </div>
        </div>

        <div class="di-block ship">
          <div class="di-ship">
            <span class="lbl">配送</span>
            <div>
              <b>送至 陕西省西安市 雁塔区</b>
              <span class="sub">今天 18:00 前下单，预计明日送达 · 运费 ¥0</span>
            </div>
          </div>
          <div class="di-ship">
            <span class="lbl">服务</span>
            <div><b>{{ product.services.join(' · ') }}</b></div>
          </div>
        </div>

        <div class="di-btns">
          <button class="add-cart" :disabled="soldOut" @click="addToCart(false)">
            {{ offShelf ? '商品已下架' : soldOut ? '暂时缺货' : '加入购物车' }}
          </button>
          <button class="buy-now" :disabled="soldOut" @click="addToCart(true)">
            {{ offShelf ? '商品已下架' : soldOut ? '到货提醒' : '立即购买' }}
          </button>
        </div>

        <button class="di-fav" :class="{ on: favorite }" @click="toggleFav">
          <Icon name="heart" />{{ favorite ? '已收藏' : '收藏' }}
        </button>
      </div>
    </main>

    <!-- 猜你喜欢 -->
    <div class="web-main rec-block">
      <div class="p-sec-head">
        <h3>{{ visual.length ? '主图相似的商品' : '猜你喜欢' }}</h3>
        <button class="btn-ghost" :disabled="finding" @click="visual.length ? visual = [] : similar()">
          {{ finding ? '比对图片中…' : visual.length ? '返回推荐' : '看相似主图' }}
        </button>
      </div>
      <div class="grid web-grid">
        <ProductCard v-for="p in (visual.length ? visual : recommend)" :key="p.id" :product="p" :show-sales="false" />
      </div>
    </div>
  </template>
</template>

<style scoped>
.dg-thumbs span {
  cursor: pointer;
}
.chips i {
  user-select: none;
}
.add-cart:disabled,
.buy-now:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  box-shadow: none;
}
</style>
