<script setup>
/**
 * 后台 · 设置
 * 设计稿没有这一页，按后台既有视觉（form-card + switch-row）补一个可保存的配置页
 */
import { onMounted, reactive, ref } from 'vue'
import { getDemoStatus, getSettings, resetDemo, saveSettings } from '@/api/settingsApi'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const auth = useAuthStore()

const loading = ref(true)
const saving = ref(false)
const dirty = ref(false)
const demoStatus = ref({ accounts: 0, members: 0, categories: 0, products: 0, orders: 0, coupons: 0, datasource: 'MySQL' })
const resetting = ref(false)

const form = reactive({
  name: '',
  slogan: '',
  servicePhone: '',
  workTime: '',
  freeShipThreshold: 0,
  shippingFee: 0,
  noReasonDays: 7,
  autoConfirmDays: 10,
  stockWarn: 100,
  allowGuestCart: true,
  invoice: true,
  remark: ''
})

function assign(data) {
  Object.keys(form).forEach((k) => {
    if (data[k] !== undefined) form[k] = data[k]
  })
}

onMounted(async () => {
  try {
    assign(await getSettings(auth.token))
    demoStatus.value = await getDemoStatus(auth.token)
  } catch (e) {
    ui.toast(e?.message || '设置加载失败', 'warn')
  } finally {
    loading.value = false
  }
})

function touch() {
  dirty.value = true
}

/** 重置演示数据：重新种入订单 / 购物车 / 优惠券后刷新页面 */
async function resetDemoData() {
  if (resetting.value) return
  if (!window.confirm('确定重置演示数据吗？订单、购物车、优惠券会恢复成种子状态（商品与账号保留）。')) return
  resetting.value = true
  try {
    await resetDemo(auth.token)
    window.location.reload()
  } catch (e) {
    ui.toast(e?.message || '重置失败', 'warn')
    resetting.value = false
  }
}

async function save() {
  if (saving.value) return
  if (!form.name.trim()) {
    ui.toast('店铺名称不能为空', 'warn')
    return
  }
  saving.value = true
  try {
    const data = await saveSettings(auth.token, {
      ...form,
      freeShipThreshold: Number(form.freeShipThreshold) || 0,
      shippingFee: Number(form.shippingFee) || 0,
      noReasonDays: Number(form.noReasonDays) || 0,
      autoConfirmDays: Number(form.autoConfirmDays) || 0,
      stockWarn: Number(form.stockWarn) || 0
    })
    assign(data)
    demoStatus.value = await getDemoStatus(auth.token)
    dirty.value = false
    ui.toast('设置已保存')
  } catch (e) {
    ui.toast(e?.message || '保存失败', 'warn')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Teleport defer to="#tb-actions-extra">
    <span v-if="dirty" class="dirty-tip">有未保存的修改</span>
    <button class="btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存设置' }}</button>
  </Teleport>

  <div v-if="loading" class="settings-col">
    <div v-for="i in 3" :key="i" class="form-card sk" style="height: 150px" />
  </div>

  <div v-else class="settings-col">
    <div class="form-card">
      <div class="fc-head">
        <span>店铺信息</span>
        <em>展示在用户端首页与页脚</em>
      </div>
      <div class="form-row">
        <label><b>*</b> 店铺名称</label>
        <input v-model="form.name" class="inp" @input="touch">
      </div>
      <div class="form-row">
        <label>店铺标语</label>
        <input v-model="form.slogan" class="inp" @input="touch">
      </div>
      <div class="form-row two">
        <div class="f-cell">
          <label>客服电话</label>
          <input v-model="form.servicePhone" class="inp" @input="touch">
        </div>
        <div class="f-cell">
          <label>服务时间</label>
          <input v-model="form.workTime" class="inp" @input="touch">
        </div>
      </div>
      <div class="form-row">
        <label>公告</label>
        <textarea v-model="form.remark" class="inp textarea" rows="3" @input="touch" />
      </div>
    </div>

    <div class="form-card">
      <div class="fc-head">
        <span>交易设置</span>
        <em>影响下单与结算</em>
      </div>
      <div class="form-row two">
        <div class="f-cell">
          <label>包邮门槛（元）</label>
          <input v-model="form.freeShipThreshold" class="inp" inputmode="numeric" @input="touch">
        </div>
        <div class="f-cell">
          <label>默认运费（元）</label>
          <input v-model="form.shippingFee" class="inp" inputmode="numeric" @input="touch">
        </div>
      </div>
      <div class="switch-row">
        <span>未登录也可加入购物车</span>
        <button type="button" class="switch" :class="{ on: form.allowGuestCart }" @click="form.allowGuestCart = !form.allowGuestCart; touch()"><i /></button>
      </div>
      <div class="switch-row">
        <span>支持开具发票</span>
        <button type="button" class="switch" :class="{ on: form.invoice }" @click="form.invoice = !form.invoice; touch()"><i /></button>
      </div>
    </div>

    <div class="form-card">
      <div class="fc-head">
        <span>售后与库存</span>
        <em>库存阈值会同步到商品管理的状态标签</em>
      </div>
      <div class="form-row three">
        <div class="f-cell">
          <label>无理由退货（天）</label>
          <input v-model="form.noReasonDays" class="inp" inputmode="numeric" @input="touch">
        </div>
        <div class="f-cell">
          <label>自动确认收货（天）</label>
          <input v-model="form.autoConfirmDays" class="inp" inputmode="numeric" @input="touch">
        </div>
        <div class="f-cell">
          <label>低库存预警（件）</label>
          <input v-model="form.stockWarn" class="inp" inputmode="numeric" @input="touch">
        </div>
      </div>
      <p class="form-tip">当前配置：满 {{ form.freeShipThreshold }} 元包邮，否则收 {{ form.shippingFee }} 元运费；库存低于 {{ form.stockWarn }} 件会提示「低库存」。</p>
    </div>

    <!-- 演示数据 -->
    <div class="form-card">
      <div class="fc-head">
        <span>演示数据</span>
        <em>数据源：{{ demoStatus.datasource }}</em>
      </div>
      <div class="demo-status">
        <p>
          后台的所有改动（账号、分类、商品、订单、优惠券、本页设置）都会写进
          <code>MySQL</code>，<b>刷新页面或重启服务都不会丢</b>。
        </p>
        <p class="demo-meta">
          账号 {{ demoStatus.accounts }} · 会员 {{ demoStatus.members }} · 分类 {{ demoStatus.categories }} ·
          商品 {{ demoStatus.products }} · 订单 {{ demoStatus.orders }} · 优惠券 {{ demoStatus.coupons }}
        </p>
        <p class="demo-meta">购物车行 {{ demoStatus.cartItems }} 条（按账号隔离）</p>
      </div>
      <div class="form-actions" style="justify-content: flex-start; margin-top: 14px">
        <button class="btn-ghost" :disabled="resetting" @click="resetDemoData">
          {{ resetting ? '重置中…' : '重置演示数据' }}
        </button>
        <span class="form-tip">只重置订单 / 购物车 / 优惠券，商品与账号保留</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.settings-col {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-width: 860px;
}
.dirty-tip {
  font-size: 12px;
  color: var(--amber);
  background: var(--amber-bg);
  padding: 4px 10px;
  border-radius: 7px;
}
.textarea {
  resize: vertical;
  min-height: 74px;
  line-height: 1.7;
  font-family: inherit;
}
.switch {
  border: none;
  padding: 0;
}
.demo-status {
  font-size: 13px;
  line-height: 1.9;
  color: var(--ink-2);
}
.demo-status code {
  background: #f5f3ee;
  border-radius: 4px;
  padding: 1px 5px;
  font-size: 12px;
}
.demo-meta {
  font-size: 12px;
  color: var(--mut);
  margin-top: 4px;
}
</style>
