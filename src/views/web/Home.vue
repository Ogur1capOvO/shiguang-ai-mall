<script setup>
/**
 * 用户端首页
 *  轮播 Banner（自动播放 / 箭头 / 圆点 / 悬停暂停）
 *  分类入口 → 限时特惠（倒计时）→ 新品首发 → 优惠券 → 热门推荐 → 为你推荐（换一批）
 *  每个区块独立骨架屏；整页加载失败可重试
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import ProductCard from '@/components/web/ProductCard.vue'
import { getHomeData, getRandomProducts } from '@/api/shopApi'

const router = useRouter()

const loading = ref(true)
const error = ref('')
const data = ref({ categories: [], hot: [], deals: [], fresh: [], coupons: [] })

const categories = computed(() => data.value.categories)
const hot = computed(() => data.value.hot)
const deals = computed(() => data.value.deals)
const fresh = computed(() => data.value.fresh)
const coupons = computed(() => data.value.coupons)

/* ---------------- 轮播 ---------------- */
const slides = [
  {
    tag: '限时特惠 · 今日 24:00 结束',
    title: '暖意好物',
    pre: '全场满',
    a: '300',
    mid: '减',
    b: '50',
    sub: '精选好物 · 官方正品 · 闪电发货',
    action: '立即抢购',
    link: { path: '/products', query: { tag: '特价' } },
    price: '¥300',
    priceNote: '起'
  },
  {
    tag: '新品首发 · 本周上新',
    title: '新品尝鲜',
    pre: '数码新品满',
    a: '500',
    mid: '减',
    b: '100',
    sub: '耳机 · 手表 · 音箱 全线到货',
    action: '逛新品',
    link: { path: '/products', query: { sort: 'new' } },
    price: '¥199',
    priceNote: '起'
  },
  {
    tag: '会员专享 · 大额满减',
    title: '囤货正当时',
    pre: '满',
    a: '1000',
    mid: '减',
    b: '250',
    sub: '数码 / 家居 / 美食 全场通用',
    action: '去逛逛',
    link: { path: '/products', query: { price: '1000-' } },
    price: '¥129',
    priceNote: '起'
  }
]
const activeSlide = ref(0)
let slideTimer = null

function startAutoPlay() {
  stopAutoPlay()
  slideTimer = setInterval(() => {
    activeSlide.value = (activeSlide.value + 1) % slides.length
  }, 5000)
}

function stopAutoPlay() {
  if (slideTimer) {
    clearInterval(slideTimer)
    slideTimer = null
  }
}

function goSlide(index) {
  activeSlide.value = index
  startAutoPlay()
}

function prevSlide() {
  activeSlide.value = (activeSlide.value - 1 + slides.length) % slides.length
  startAutoPlay()
}

function nextSlide() {
  activeSlide.value = (activeSlide.value + 1) % slides.length
  startAutoPlay()
}

/* ---------------- 限时特惠倒计时 ---------------- */
const countdown = ref('00:00:00')
let countTimer = null

function tickCountdown() {
  const now = new Date()
  const end = new Date(now)
  end.setHours(23, 59, 59, 999)
  const diff = Math.max(0, end.getTime() - now.getTime())
  const pad = (n) => String(n).padStart(2, '0')
  countdown.value = `${pad(Math.floor(diff / 3600000))}:${pad(Math.floor((diff % 3600000) / 60000))}:${pad(Math.floor((diff % 60000) / 1000))}`
}

/* ---------------- 数据加载 ---------------- */
async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await getHomeData()
    recommend.value = data.value.hot.slice(0, 8)
  } catch (e) {
    error.value = e?.message || '首页加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

/* ---------------- 为你推荐：换一批 ---------------- */
const recommend = ref([])
const recommendLoading = ref(false)

async function shuffleRecommend() {
  if (recommendLoading.value) return
  recommendLoading.value = true
  try {
    recommend.value = await getRandomProducts(8)
  } catch {
    /* 换一批失败就保留当前列表 */
  } finally {
    recommendLoading.value = false
  }
}

onMounted(() => {
  load()
  startAutoPlay()
  tickCountdown()
  countTimer = setInterval(tickCountdown, 1000)
})

onUnmounted(() => {
  stopAutoPlay()
  if (countTimer) {
    clearInterval(countTimer)
    countTimer = null
  }
})

/* ---------------- 跳转 ---------------- */
function goCategory(cat) {
  if (cat.name === '新品首发') {
    router.push({ path: '/products', query: { sort: 'new' } })
    return
  }
  router.push({ path: '/products', query: { category: cat.name } })
}

const couponHint = computed(() => (data.value.coupons.length ? '' : '暂无可用优惠券'))
</script>

<template>
  <main class="web-main">
    <!-- 加载失败 -->
    <div v-if="error" class="home-error">
      <p>{{ error }}</p>
      <button class="btn-primary" @click="load">重新加载</button>
    </div>

    <!-- 轮播 Banner -->
    <section
      v-else
      class="hero-carousel"
      @mouseenter="stopAutoPlay"
      @mouseleave="startAutoPlay"
    >
      <div
        v-for="(slide, i) in slides"
        :key="i"
        class="hero-banner web-hero hero-slide"
        :class="{ active: activeSlide === i }"
      >
        <div class="hb-tag">{{ slide.tag }}</div>
        <h2>
          {{ slide.title }}<br>
          {{ slide.pre }} <i>{{ slide.a }}</i> {{ slide.mid }} <i>{{ slide.b }}</i>
        </h2>
        <p>{{ slide.sub }}</p>
        <button class="hb-btn" @click="router.push(slide.link)">{{ slide.action }}</button>
        <div class="hb-deco hd1" />
        <div class="hb-deco hd2" />
        <div class="hb-price">{{ slide.price }}<br><small>{{ slide.priceNote }}</small></div>
      </div>

      <button class="hero-arrow prev" aria-label="上一张" @click="prevSlide">‹</button>
      <button class="hero-arrow next" aria-label="下一张" @click="nextSlide">›</button>
      <div class="hero-dots">
        <i
          v-for="(slide, i) in slides"
          :key="`dot-${i}`"
          :class="{ on: activeSlide === i }"
          @click="goSlide(i)"
        />
      </div>
    </section>

    <!-- 分类入口 -->
    <div class="cat-row">
      <button v-for="c in categories" :key="c.key" class="cat" @click="goCategory(c)">
        <span class="cat-ico" :class="c.color">{{ c.short }}</span>
        <span>{{ c.name }}</span>
      </button>
      <template v-if="loading">
        <div v-for="i in 6" :key="`cat-sk-${i}`" class="cat">
          <div class="sk sk-ico" />
          <div class="sk sk-line" style="width: 52px" />
        </div>
      </template>
    </div>

    <!-- 限时特惠 -->
    <section class="home-sec sec-deals">
      <div class="p-sec-head">
        <h3>限时特惠</h3>
        <span class="deal-clock">距结束 <b>{{ countdown }}</b></span>
        <router-link :to="{ path: '/products', query: { tag: '特价' } }">查看全部 ›</router-link>
      </div>
      <div v-if="loading" class="grid web-grid">
        <div v-for="i in 4" :key="`deal-sk-${i}`" class="sk-card">
          <div class="sk sk-img" />
          <div class="sk-body"><div class="sk sk-line" /><div class="sk sk-line short" /></div>
        </div>
      </div>
      <div v-else class="grid web-grid">
        <ProductCard v-for="p in deals" :key="`deal-${p.id}`" :product="p" />
      </div>
    </section>

    <!-- 新品首发 -->
    <section class="home-sec sec-fresh">
      <div class="p-sec-head">
        <h3>新品首发</h3>
        <span>本周上新，先到先得</span>
        <router-link :to="{ path: '/products', query: { sort: 'new' } }">逛新品 ›</router-link>
      </div>
      <div v-if="loading" class="grid web-grid">
        <div v-for="i in 4" :key="`fresh-sk-${i}`" class="sk-card">
          <div class="sk sk-img" />
          <div class="sk-body"><div class="sk sk-line" /><div class="sk sk-line short" /></div>
        </div>
      </div>
      <div v-else class="grid web-grid">
        <ProductCard v-for="p in fresh" :key="`fresh-${p.id}`" :product="p" />
      </div>
    </section>

    <!-- 优惠券 -->
    <section class="home-sec sec-coupons">
      <div class="p-sec-head">
        <h3>领取优惠券</h3>
        <span>下单时自动匹配最优券，无需手动选择</span>
        <router-link to="/cart">去购物车 ›</router-link>
      </div>
      <div class="coupon-row">
        <template v-if="loading">
          <div v-for="i in 3" :key="`cp-sk-${i}`" class="coupon-card sk" style="height: 84px" />
        </template>
        <template v-else>
          <div v-for="c in coupons" :key="c.id" class="coupon-card" @click="router.push('/products')">
            <div class="cp-amt">¥<b>{{ Number(c.minus) }}</b></div>
            <div class="cp-info">
              <b>{{ Number(c.threshold) > 0 ? `满 ${Number(c.threshold)} 元可用` : '无门槛' }}</b>
              <span>{{ c.endAt ? `${c.endAt} 前有效` : '长期有效' }}</span>
            </div>
            <span class="cp-btn">去使用</span>
          </div>
          <p v-if="couponHint" class="form-tip">{{ couponHint }}</p>
        </template>
      </div>
    </section>

    <!-- 热门推荐 -->
    <section class="home-sec sec-hot">
      <div class="p-sec-head">
        <h3>热门推荐</h3>
        <span>为你甄选当下最受欢迎的好物</span>
        <router-link to="/products">查看更多 ›</router-link>
      </div>
      <div v-if="loading" class="grid web-grid">
        <div v-for="i in 8" :key="`hot-sk-${i}`" class="sk-card">
          <div class="sk sk-img" />
          <div class="sk-body"><div class="sk sk-line" /><div class="sk sk-line short" /></div>
        </div>
      </div>
      <div v-else class="grid web-grid">
        <ProductCard v-for="p in hot" :key="`hot-${p.id}`" :product="p" />
      </div>
    </section>

    <!-- 为你推荐 -->
    <section class="home-sec sec-recommend">
      <div class="p-sec-head">
        <h3>为你推荐</h3>
        <span>按热度随机挑选，换一批看看</span>
        <button class="shuffle-btn" :disabled="recommendLoading" @click="shuffleRecommend">
          {{ recommendLoading ? '换一批中…' : '换一批 ↻' }}
        </button>
      </div>
      <div v-if="recommendLoading" class="grid web-grid">
        <div v-for="i in 8" :key="`rec-sk-${i}`" class="sk-card">
          <div class="sk sk-img" />
          <div class="sk-body"><div class="sk sk-line" /><div class="sk sk-line short" /></div>
        </div>
      </div>
      <div v-else class="grid web-grid">
        <ProductCard v-for="p in recommend" :key="`rec-${p.id}`" :product="p" :show-sales="false" />
      </div>
    </section>
  </main>
</template>

<style scoped>
.cat {
  background: none;
  border: none;
  padding: 0;
}
.hb-btn {
  border: none;
}
.p-sec-head a {
  text-decoration: none;
}
.shuffle-btn {
  margin-left: auto;
  font-size: 13px;
  color: var(--brand);
  background: var(--brand-soft);
  border: none;
  border-radius: 16px;
  padding: 6px 14px;
}
.shuffle-btn:disabled {
  opacity: 0.6;
}
</style>
