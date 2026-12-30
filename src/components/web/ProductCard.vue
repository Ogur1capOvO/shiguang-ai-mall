<script setup>
/** 商品卡（首页 / 列表 / 详情推荐 / 购物车推荐共用） */
import { computed } from 'vue'
import { money } from '@/utils/format'

const props = defineProps({
  product: { type: Object, required: true },
  showSales: { type: Boolean, default: true }
})

/** 只显示一个角标，优先取商品自带 tags */
const tag = computed(() => props.product.tags?.[0] || '')
const oldPrice = computed(() =>
  props.product.marketPrice && props.product.marketPrice > props.product.price ? money(props.product.marketPrice) : ''
)
const soldOut = computed(() => props.product.stock <= 0)
</script>

<template>
  <router-link class="gcard" :to="`/product/${product.id}`">
    <div class="g-img" :style="{ backgroundImage: `url(${product.cover})` }">
      <span v-if="tag" class="g-tag" :class="{ hot: tag === '新品' || tag === '特价' }">{{ tag }}</span>
      <span v-if="soldOut" class="g-tag" style="background:#9aa0a8">售罄</span>
    </div>
    <div class="g-info">
      <b>{{ product.name }}</b>
      <div class="g-price">
        <i>¥</i>{{ product.price }}<span v-if="oldPrice" class="g-old">{{ oldPrice }}</span>
      </div>
      <em v-if="showSales">已售 {{ product.sales.toLocaleString('zh-CN') }}</em>
    </div>
  </router-link>
</template>

<style scoped>
.gcard {
  display: block;
  color: inherit;
  text-decoration: none;
}
</style>
