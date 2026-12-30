import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useWebAuthStore } from '@/stores/webAuth'
import { useUiStore } from '@/stores/ui'

/** 让 /login 也有个独立 URL：落到用户端首页并自动弹出登录框 */
const LoginBridge = { render: () => null }

const routes = [
  /* ==================== 用户端登录入口（/login） ==================== */
  {
    path: '/login',
    name: 'web-login',
    component: LoginBridge,
    beforeEnter: () => {
      const webAuth = useWebAuthStore()
      if (webAuth.isLogged) return { path: '/mine' }
      useUiStore().openLogin()
      return { path: '/' }
    },
    meta: { title: '登录' }
  },

  /* ==================== 用户端（PC 商城） ==================== */
  {
    path: '/',
    component: () => import('@/layouts/WebLayout.vue'),
    children: [
      {
        path: '',
        name: 'web-home',
        component: () => import('@/views/web/Home.vue'),
        meta: { title: '首页', promo: true, footer: true }
      },
      {
        path: 'products',
        name: 'web-products',
        component: () => import('@/views/web/ProductList.vue'),
        meta: { title: '商品列表', footer: true }
      },
      {
        path: 'product/:id',
        name: 'web-product',
        component: () => import('@/views/web/ProductDetail.vue'),
        meta: { title: '商品详情' }
      },
      {
        path: 'cart',
        name: 'web-cart',
        component: () => import('@/views/web/Cart.vue'),
        meta: { title: '购物车' }
      },
      {
        path: 'orders',
        name: 'web-orders',
        component: () => import('@/views/web/Orders.vue'),
        meta: { title: '我的订单', requiresWebAuth: true }
      },
      {
        path: 'orders/:orderNo',
        name: 'web-order-detail',
        component: () => import('@/views/web/OrderDetail.vue'),
        meta: { title: '订单详情', requiresWebAuth: true }
      },
      {
        path: 'mine',
        name: 'web-mine',
        component: () => import('@/views/web/Mine.vue'),
        meta: { title: '个人中心', requiresWebAuth: true }
      }
    ]
  },

  /* ==================== 后台：登录（独立全屏布局） ==================== */
  {
    path: '/admin/login',
    name: 'admin-login',
    component: () => import('@/views/admin/Login.vue'),
    meta: { title: '管理员登录' }
  },

  /* ==================== 后台：主框架布局 ==================== */
  {
    path: '/admin',
    component: () => import('@/layouts/AdminLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      {
        path: '',
        redirect: '/admin/dashboard'
      },
      {
        path: 'dashboard',
        name: 'admin-dashboard',
        component: () => import('@/views/admin/Dashboard.vue'),
        meta: { title: '数据概览', nav: 'dashboard' }
      },
      {
        path: 'products',
        name: 'admin-products',
        component: () => import('@/views/admin/ProductList.vue'),
        meta: { title: '商品管理', subtitle: '支持搜索、筛选、批量上下架', nav: 'products' }
      },
      {
        path: 'products/new',
        name: 'admin-product-new',
        component: () => import('@/views/admin/ProductForm.vue'),
        meta: { title: '新增商品', subtitle: '填写商品信息，保存后即可上架销售', nav: 'products' }
      },
      {
        path: 'products/:id/edit',
        name: 'admin-product-edit',
        component: () => import('@/views/admin/ProductForm.vue'),
        meta: { title: '编辑商品', subtitle: '修改后保存即刻生效', nav: 'products' }
      },
      {
        path: 'orders',
        name: 'admin-orders',
        component: () => import('@/views/admin/OrderList.vue'),
        meta: { title: '订单管理', subtitle: '按状态处理订单 · 支持发货与催付', nav: 'orders' }
      },
      {
        path: 'users',
        name: 'admin-users',
        component: () => import('@/views/admin/Users.vue'),
        meta: { title: '用户管理', subtitle: '会员列表 · 支持搜索、等级筛选与启停用', nav: 'users' }
      },
      {
        path: 'accounts',
        name: 'admin-accounts',
        component: () => import('@/views/admin/Accounts.vue'),
        meta: {
          title: '账号管理',
          subtitle: '仅超级管理员可见 · 可新建账号、改角色、重置密码',
          nav: 'accounts',
          roles: ['super_admin']
        }
      },
      {
        path: 'audit-logs',
        name: 'admin-audit-logs',
        component: () => import('@/views/admin/AuditLogs.vue'),
        meta: {
          title: '审计日志',
          subtitle: '后台写操作留痕 · 仅超级管理员可见',
          nav: 'audit',
          roles: ['super_admin']
        }
      },
      {
        path: 'categories',
        name: 'admin-categories',
        component: () => import('@/views/admin/Categories.vue'),
        meta: { title: '分类管理', subtitle: '分类的增删改与排序会同步到用户端', nav: 'categories' }
      },
      {
        path: 'marketing',
        name: 'admin-marketing',
        component: () => import('@/views/admin/Marketing.vue'),
        meta: { title: '营销中心', subtitle: '优惠券配置 · 购物车按门槛自动匹配', nav: 'marketing' }
      },
      {
        path: 'ai-monitor',
        name: 'admin-ai-monitor',
        component: () => import('@/views/admin/AiMonitor.vue'),
        meta: { title: 'AI 监控', subtitle: '跟踪助手运行情况与检索质量', nav: 'ai-monitor' }
      },
      {
        path: 'knowledge',
        name: 'admin-knowledge',
        component: () => import('@/views/admin/Knowledge.vue'),
        meta: { title: '知识库', subtitle: '维护购物指南，验证买家能查到的内容', nav: 'knowledge' }
      },
      {
        path: 'ai',
        name: 'admin-ai',
        component: () => import('@/views/admin/AiAssistant.vue'),
        meta: { title: 'AI 助手', subtitle: '自然语言定位 · 写操作人工确认', nav: 'ai' }
      },
      {
        path: 'settings',
        name: 'admin-settings',
        component: () => import('@/views/admin/Settings.vue'),
        meta: { title: '设置', subtitle: '店铺、交易与售后配置', nav: 'settings' }
      }
    ]
  },

  /* ==================== 404 ==================== */
  {
    path: '/:pathMatch(.*)*',
    redirect: '/'
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 })
})

router.beforeEach((to) => {
  const auth = useAuthStore()

  // 后台：已登录再访问登录页 → 直接进后台
  if (to.name === 'admin-login' && auth.isLogged) {
    return { path: '/admin/dashboard' }
  }

  // 后台：需要登录
  if (to.meta.requiresAuth && !auth.isLogged) {
    return { name: 'admin-login', query: { redirect: to.fullPath } }
  }

  // 后台：超管专属页面（账号管理 / 审计日志）
  const allowedRoles = to.meta.roles
  if (allowedRoles && !allowedRoles.includes(auth.user?.role)) {
    useUiStore().toast('该页面仅超级管理员可访问', 'warn')
    return { path: '/admin/dashboard' }
  }

  // 用户端：需要登录（弹登录框，登录后回到目标页）
  if (to.meta.requiresWebAuth) {
    const webAuth = useWebAuthStore()
    if (!webAuth.isLogged) {
      useUiStore().openLogin(to.fullPath)
      return { path: '/' }
    }
  }

  return true
})

router.afterEach((to) => {
  const base = '拾光市集'
  document.title = to.meta?.title ? `${to.meta.title} · ${base}` : base
})

export default router
