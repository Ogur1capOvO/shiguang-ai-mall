<script setup>
/**
 * 后台 · 营销中心
 * 优惠券列表 + 新建弹窗 + 启停；用户端购物车会自动按门槛匹配「进行中」的券
 */
import { onMounted, reactive, ref } from 'vue'
import Icon from '@/components/base/Icon.vue'
import { createCoupon, getAdminCoupons, toggleCoupon } from '@/api/couponApi'
import { money } from '@/utils/format'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const auth = useAuthStore()

const loading = ref(true)
const data = ref({ list: [], summary: {} })
const creating = ref(false)
const saving = ref(false)
const errMsg = ref('')

const form = reactive({ threshold: '', minus: '', startAt: '2026-10-15', endAt: '2026-11-15' })

onMounted(load)

async function load() {
  loading.value = true
  data.value = await getAdminCoupons(auth.token)
  loading.value = false
}

function openCreate() {
  creating.value = true
  form.threshold = ''
  form.minus = ''
  form.startAt = '2026-10-15'
  form.endAt = '2026-11-15'
  errMsg.value = ''
}

function closeModal() {
  if (saving.value) return
  creating.value = false
  errMsg.value = ''
}

async function save() {
  if (saving.value) return
  if (!Number(form.minus)) {
    errMsg.value = '请填写优惠金额'
    return
  }
  saving.value = true
  errMsg.value = ''
  try {
    const coupon = await createCoupon(auth.token, {
      threshold: Number(form.threshold) || 0,
      minus: Number(form.minus),
      startAt: form.startAt,
      endAt: form.endAt
    })
    ui.toast(`优惠券「${coupon.label}」已创建`)
    creating.value = false
    load()
  } catch (e) {
    errMsg.value = e?.message || '创建失败'
  } finally {
    saving.value = false
  }
}

async function toggle(coupon) {
  const res = await toggleCoupon(auth.token, coupon.id)
  ui.toast(`「${coupon.label}」已${res.status === '进行中' ? '启用' : '停用'}`)
  load()
}

/** 核销率 = 已用 / 已领 */
function useRate(coupon) {
  if (!coupon.claimed) return 0
  return Math.round((coupon.used / coupon.claimed) * 100)
}
</script>

<template>
  <Teleport defer to="#tb-actions-extra">
    <button class="btn-primary" @click="openCreate">＋ 新建优惠券</button>
  </Teleport>

  <div class="filter-bar">
    <span class="f-note">
      共 <b>{{ data.summary.total }}</b> 张券 · 进行中 {{ data.summary.active }} 张 ·
      累计领取 {{ (data.summary.claimed || 0).toLocaleString('zh-CN') }} 次 ·
      已核销 {{ (data.summary.used || 0).toLocaleString('zh-CN') }} 次
    </span>
    <div class="f-spacer" />
    <span class="f-note">购物车会按门槛自动匹配进行中的券</span>
  </div>

  <table class="data-table">
    <thead>
      <tr>
        <th>优惠券</th>
        <th>使用门槛</th>
        <th>优惠金额</th>
        <th>有效期</th>
        <th>已领 / 已用</th>
        <th>核销率</th>
        <th>状态</th>
        <th>操作</th>
      </tr>
    </thead>
    <tbody>
      <template v-if="loading">
        <tr v-for="i in 4" :key="`sk-${i}`">
          <td colspan="8"><div class="sk sk-line" style="width: 65%" /></td>
        </tr>
      </template>

      <tr v-else-if="!data.list.length">
        <td colspan="8">
          <div class="empty">
            <div class="empty-ico"><Icon name="ticket" /></div>
            还没有优惠券
            <a @click="openCreate">去创建一张</a>
          </div>
        </td>
      </tr>

      <template v-else>
        <tr v-for="c in data.list" :key="c.id">
          <td>
            <div class="cell-prod">
              <span class="ticket-thumb">券</span>
              <b>{{ c.label }}</b>
            </div>
          </td>
          <td>{{ c.threshold > 0 ? `满 ${money(c.threshold)} 可用` : '无门槛' }}</td>
          <td><b class="amount">{{ money(c.minus) }}</b></td>
          <td class="range">{{ c.startAt }} ~ {{ c.endAt }}</td>
          <td>{{ c.claimed.toLocaleString('zh-CN') }} / {{ c.used.toLocaleString('zh-CN') }}</td>
          <td>
            <div class="rate">
              <div class="rate-bar"><i :style="{ width: `${useRate(c)}%` }" /></div>
              <span>{{ useRate(c) }}%</span>
            </div>
          </td>
          <td>
            <span class="tag" :class="c.status === '进行中' ? 'green' : 'gray'">{{ c.status }}</span>
          </td>
          <td>
            <span class="ops">
              <i :class="{ del: c.status === '进行中' }" @click="toggle(c)">
                {{ c.status === '进行中' ? '停用' : '启用' }}
              </i>
            </span>
          </td>
        </tr>
      </template>
    </tbody>
  </table>

  <!-- 新建优惠券 -->
  <div v-if="creating" class="modal-mask" @click.self="closeModal">
    <form class="modal-card" novalidate @submit.prevent="save">
      <button type="button" class="modal-close" aria-label="关闭" @click="closeModal"><Icon name="close" /></button>
      <h2>新建优惠券</h2>
      <p class="modal-sub">满减券会在购物车按门槛自动匹配（取优惠力度最大的那张）</p>

      <label class="field">
        <span class="f-label">使用门槛（元，填 0 表示无门槛）</span>
        <div class="f-input">
          <Icon name="marketing" />
          <input v-model="form.threshold" inputmode="numeric" placeholder="300">
        </div>
      </label>

      <label class="field">
        <span class="f-label">优惠金额（元）</span>
        <div class="f-input" :class="{ err: errMsg }">
          <Icon name="ticket" />
          <input v-model="form.minus" inputmode="numeric" placeholder="50" @input="errMsg = ''">
        </div>
      </label>

      <div class="field-row">
        <label class="field half">
          <span class="f-label">开始日期</span>
          <div class="f-input"><Icon name="clock" /><input v-model="form.startAt" placeholder="2026-10-15"></div>
        </label>
        <label class="field half">
          <span class="f-label">结束日期</span>
          <div class="f-input"><Icon name="clock" /><input v-model="form.endAt" placeholder="2026-11-15"></div>
        </label>
      </div>

      <p v-if="errMsg" class="modal-err">{{ errMsg }}</p>

      <button type="submit" class="btn-primary btn-lg" :disabled="saving">
        {{ saving ? '创建中…' : '创 建' }}
      </button>
    </form>
  </div>
</template>

<style scoped>
.f-note b {
  color: var(--brand);
}
.ticket-thumb {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: #fff8e6;
  color: #c77e12;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 700;
  flex-shrink: 0;
}
.amount {
  color: var(--brand);
}
.range {
  font-size: 12px;
  color: var(--mut);
}
.rate {
  display: flex;
  align-items: center;
  gap: 8px;
}
.rate-bar {
  width: 64px;
  height: 6px;
  border-radius: 3px;
  background: #f0efec;
  overflow: hidden;
}
.rate-bar i {
  display: block;
  height: 100%;
  background: var(--brand);
  border-radius: 3px;
}
.field-row {
  display: flex;
  gap: 12px;
}
.field-row .half {
  flex: 1;
}
</style>
