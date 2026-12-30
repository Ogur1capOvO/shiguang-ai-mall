<script setup>
/**
 * 后台主框架：左侧导航（218px）+ 顶部栏 + 内容区
 * 设计稿里这段侧栏/topbar 在 4 个页面各复制了一遍，这里收成一个布局
 */
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/base/Icon.vue'
import Toast from '@/components/base/Toast.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const navs = [
  { nav: 'dashboard', path: '/admin/dashboard', label: '数据概览', icon: 'dashboard' },
  { nav: 'products', path: '/admin/products', label: '商品管理', icon: 'product' },
  { nav: 'orders', path: '/admin/orders', label: '订单管理', icon: 'order' },
  { nav: 'users', path: '/admin/users', label: '用户管理', icon: 'users' },
  {
    nav: 'accounts',
    path: '/admin/accounts',
    label: '账号管理',
    icon: 'lock',
    roles: ['super_admin']
  },
  {
    nav: 'audit',
    path: '/admin/audit-logs',
    label: '审计日志',
    icon: 'clock',
    roles: ['super_admin']
  },
  { nav: 'categories', path: '/admin/categories', label: '分类管理', icon: 'category' },
  { nav: 'marketing', path: '/admin/marketing', label: '营销中心', icon: 'marketing' },
  { nav: 'knowledge', path: '/admin/knowledge', label: '知识库', icon: 'knowledge' },
  { nav: 'ai-monitor', path: '/admin/ai-monitor', label: 'AI 监控', icon: 'monitor' },
  { nav: 'ai', path: '/admin/ai', label: 'AI 助手', icon: 'headset' },
  { nav: 'settings', path: '/admin/settings', label: '设置', icon: 'setting' }
]

/** 按当前登录角色过滤导航：超管专属入口对普通管理员隐藏 */
const visibleNavs = computed(() =>
  navs.filter((item) => !item.roles || item.roles.includes(auth.user?.role))
)

const activeNav = computed(() => route.meta?.nav || '')
const title = computed(() => route.meta?.title || '')
const today = ref(new Date())

// 只在仪表盘安排刷新，切换页面或卸载布局时清除定时器。
watch(activeNav, (nav, _, onCleanup) => {
  if (nav !== 'dashboard') return
  let timer
  function refreshDate() {
    const now = new Date()
    today.value = now
    const midnight = new Date(now)
    midnight.setHours(24, 0, 0, 0)
    timer = setTimeout(refreshDate, midnight - now)
  }
  refreshDate()
  onCleanup(() => clearTimeout(timer))
}, { immediate: true })

const subtitle = computed(() => {
  if (activeNav.value !== 'dashboard') return route.meta?.subtitle || ''
  const date = today.value.toLocaleDateString('zh-CN', { dateStyle: 'long' })
  const weekday = today.value.toLocaleDateString('zh-CN', { weekday: 'long' })
  return `今天是 ${date} · ${weekday}`
})
const adminName = computed(() => auth.user?.name || '管理员')
const adminRole = computed(() => {
  if (auth.user?.role === 'super_admin') return '超级管理员'
  if (auth.user?.role === 'admin') return '管理员'
  return auth.user?.role || '运营'
})
const avatarChar = computed(() => auth.user?.avatar || auth.user?.name?.slice(0, 1) || adminName.value.slice(0, 1))

/** 顶栏搜索按当前页语义走：商品页搜商品、订单页搜订单、账号页搜账号 */
const keyword = ref(String(route.query.keyword || ''))
const searchable = computed(() =>
  ['products', 'orders', 'users', 'accounts', 'audit'].includes(route.meta?.nav || '')
)
const searchPlaceholder = computed(() => {
  const nav = route.meta?.nav
  if (nav === 'orders') return '搜索订单号、买家手机…'
  if (nav === 'users') return '搜索昵称、手机号…'
  if (nav === 'accounts') return '搜索账号、名称、手机号…'
  if (nav === 'audit') return '搜索接口路径、操作人…'
  return '搜索商品名称、SKU…'
})

watch(
  () => route.query.keyword,
  (v) => {
    keyword.value = String(v || '')
  }
)

function submitSearch() {
  if (!searchable.value) return
  const query = { ...route.query }
  if (keyword.value.trim()) query.keyword = keyword.value.trim()
  else delete query.keyword
  delete query.page
  router.push({ path: route.path, query })
}

function logout() {
  if (!window.confirm('确定要退出登录吗？')) return
  auth.logout()
  router.replace({ name: 'admin-login' })
}
</script>

<template>
  <div class="scr-admin">
    <!-- 侧栏 -->
    <aside class="sidebar">
      <div class="sb-brand">
        <span class="sb-logo">拾</span>
        <div>
          <b>拾光市集</b>
          <em>运营后台</em>
        </div>
      </div>

      <nav class="sb-nav">
        <router-link
          v-for="item in visibleNavs"
          :key="item.nav"
          :to="item.path"
          :class="{ active: activeNav === item.nav }"
        >
          <Icon :name="item.icon" />
          {{ item.label }}
        </router-link>
      </nav>

      <div class="sb-admin">
        <div class="sb-avatar">{{ avatarChar }}</div>
        <div>
          <b>{{ adminName }}</b>
          <em>{{ adminRole }}</em>
        </div>
        <button class="sb-gear" title="退出登录" @click="logout">
          <Icon name="gear" />
        </button>
      </div>
    </aside>

    <!-- 主区 -->
    <div class="main">
      <header class="topbar">
        <div class="tb-title">
          <h1>{{ title }}</h1>
          <span>{{ subtitle }}</span>
        </div>
        <div class="tb-actions">
          <div class="search">
            <Icon name="search" />
            <input
              v-model="keyword"
              :placeholder="searchPlaceholder"
              aria-label="搜索"
              @keyup.enter="submitSearch"
            >
          </div>
          <!-- 页面级按钮（新增商品 / 导出订单 / 保存…）由各页 Teleport 进来 -->
          <span id="tb-actions-extra" class="tb-extra" />
          <button class="icon-btn" title="通知">
            <Icon name="bell" />
            <span class="badge">5</span>
          </button>
          <div class="tb-user">
            <div class="tb-avatar">{{ avatarChar }}</div>
            {{ adminName }}
          </div>
        </div>
      </header>

      <main class="content">
        <router-view />
      </main>
    </div>

    <Toast />
  </div>
</template>

<style scoped>
/* 路由高亮：router-link 自带 .router-link-active，这里只靠 meta.nav 判断，避免父子路径误亮 */
.sb-nav a {
  text-decoration: none;
}
.sb-gear {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  padding: 0;
  border-radius: 6px;
  color: #8a919a;
}
.sb-gear svg {
  width: 17px;
  height: 17px;
}
.sb-gear:hover {
  color: #fff;
  background: rgba(255, 255, 255, 0.08);
}
.search input {
  width: 100%;
}
</style>
