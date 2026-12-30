<script setup>
/**
 * 用户端布局：顶部导航 + 促销条 + 内容 + 页脚
 * 设计稿里这段顶栏/页脚在 5 个页面各复制了一遍，这里收成一个布局
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ImageSearch from '@/components/web/ImageSearch.vue'
import Icon from '@/components/base/Icon.vue'
import Toast from '@/components/base/Toast.vue'
import WebAiAssistant from '@/components/web/WebAiAssistant.vue'
import WebAppearance from '@/components/web/WebAppearance.vue'
import WebLoginModal from '@/components/web/WebLoginModal.vue'
import { useAppearanceStore } from '@/stores/appearance'
import { useCartStore } from '@/stores/cart'
import { useUiStore } from '@/stores/ui'
import { useWebAuthStore } from '@/stores/webAuth'

const route = useRoute()
const router = useRouter()
const cart = useCartStore()
const ui = useUiStore()
const webAuth = useWebAuthStore()
const appearance = useAppearanceStore()

// 外观设置：读取本地缓存并监听系统深浅色（仅在用户端生效）
appearance.init()
watch(
  () => appearance.resolvedMode,
  (mode) => {
    // 让浏览器原生滚动条与表单控件跟随主题
    document.documentElement.style.colorScheme = mode === 'dark' ? 'dark' : 'light'
  },
  { immediate: true }
)
onBeforeUnmount(() => {
  appearance.dispose()
  document.documentElement.style.colorScheme = ''
})

/** 菜单项：前两项是路由维度，其余是分类维度 */
const menus = [
  { key: 'home', label: '首页', to: { path: '/' } },
  { key: 'new', label: '新品', to: { path: '/products', query: { sort: 'new' } } },
  { key: '数码电子', label: '数码', to: { path: '/products', query: { category: '数码电子' } } },
  { key: '潮流服饰', label: '服饰', to: { path: '/products', query: { category: '潮流服饰' } } },
  { key: '品质家居', label: '家居', to: { path: '/products', query: { category: '品质家居' } } },
  { key: '美食生鲜', label: '食品', to: { path: '/products', query: { category: '美食生鲜' } } }
]

const activeMenu = computed(() => {
  if (route.path === '/') return 'home'
  if (route.path.startsWith('/products') || route.path.startsWith('/product/')) {
    if (route.query.sort === 'new') return 'new'
    return route.query.category || ''
  }
  return ''
})

const keyword = ref(String(route.query.keyword || ''))
watch(
  () => route.query.keyword,
  (v) => {
    keyword.value = String(v || '')
  }
)

function search() {
  const kw = keyword.value.trim()
  router.push({ path: '/products', query: kw ? { keyword: kw } : {} })
}

const showPromo = computed(() => route.meta?.promo === true)
const showFooter = computed(() => route.meta?.footer === true)
</script>

<template>
  <div class="scr-web" :data-theme="appearance.resolvedMode" :data-font="appearance.font">
    <!-- 顶部导航 -->
    <header class="web-top">
      <router-link class="web-logo" to="/">拾光市集</router-link>

      <nav class="web-menu">
        <router-link
          v-for="m in menus"
          :key="m.key"
          :to="m.to"
          :class="{ active: activeMenu === m.key }"
        >
          {{ m.label }}
        </router-link>
      </nav>

      <div class="web-search">
        <Icon name="search" />
        <input
          v-model="keyword"
          placeholder="搜索心仪好物"
          aria-label="搜索商品"
          @keyup.enter="search"
        >
        <ImageSearch />
      </div>

      <div class="web-actions">
        <WebAppearance />

        <router-link class="cart" to="/cart">
          <Icon name="cart" />
          购物车
          <em v-if="cart.count">{{ cart.count }}</em>
        </router-link>

        <button v-if="!webAuth.isLogged" class="login" @click="ui.openLogin()">登录</button>
        <router-link v-else class="user-name" to="/mine">
          <span class="u-avatar">{{ webAuth.user?.avatar || '林' }}</span>
          {{ webAuth.displayName }}
        </router-link>
      </div>
    </header>

    <!-- 促销条（首页） -->
    <div v-if="showPromo" class="web-promo">
      <b>秋季焕新</b> · 全场满 300 减 50，下单再享 7 天无理由退货
    </div>

    <!-- 内容 -->
    <router-view />

    <!-- 页脚 -->
    <footer v-if="showFooter" class="web-foot">
      <div class="wf-brand">
        <b>拾光市集</b>
        <span>让每一次开箱，都值得期待</span>
      </div>
      <div class="wf-col">
        <h4>购物指南</h4>
        <a>购物流程</a><a>会员介绍</a><a>常见问题</a>
      </div>
      <div class="wf-col">
        <h4>配送方式</h4>
        <a>上门自提</a><a>快递配送</a><a>配送范围</a>
      </div>
      <div class="wf-col">
        <h4>支付方式</h4>
        <a>在线支付</a><a>货到付款</a><a>分期付款</a>
      </div>
      <div class="wf-col">
        <h4>售后服务</h4>
        <a>售后政策</a><a>价格保护</a><a>退款说明</a>
      </div>
      <div class="wf-qr">
        <div class="qr" />
        <span>下载客户端</span>
      </div>
      <!-- 两端切换入口：商城 → 商家后台 -->
      <div class="wf-admin">
        <router-link to="/admin/login">商家登录 →</router-link>
        <router-link to="/login" v-if="!webAuth.isLogged">买家登录</router-link>
      </div>
    </footer>

    <Toast />
    <WebAiAssistant />
    <WebLoginModal v-if="ui.loginModal" />
  </div>
</template>

<style scoped>
.web-logo {
  text-decoration: none;
}
.web-menu a {
  text-decoration: none;
}
.web-actions .cart {
  text-decoration: none;
}
.user-name {
  text-decoration: none;
}
.wf-col a {
  cursor: pointer;
}
.wf-admin {
  display: flex;
  flex-direction: column;
  gap: 8px;
  justify-content: center;
  padding-left: 12px;
  border-left: 1px solid rgba(255, 255, 255, 0.1);
}
.wf-admin a {
  font-size: 12px;
  color: #9aa0a8;
  white-space: nowrap;
}
.wf-admin a:hover {
  color: var(--brand);
}
</style>
