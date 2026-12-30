<script setup>
/**
 * 后台 AI 助手页：自然语言定位订单/商品/会员，写操作以草案卡片二次确认
 */
import AiChatPanel from '@/components/ai/AiChatPanel.vue'
</script>

<template>
  <div class="ai-page">
    <section class="ai-guide">
      <h3>能做什么</h3>
      <ul>
        <li>可在一个问题中同时查询商品和订单，展开执行记录查看各步耗时</li>
        <li>按订单号、收件人、买家手机号（精确）定位订单</li>
        <li>按关键词、状态筛选商品，查看库存与上下架状态</li>
        <li>按姓名、手机号、账号查会员及最近订单</li>
        <li>发货、取消订单、上下架、改库存：先生成草案，人工确认后执行</li>
      </ul>
      <p class="ai-tip">手机号等敏感信息在对话中自动脱敏；草案默认 5 分钟有效且只能执行一次。</p>
    </section>

    <section class="ai-chat">
      <AiChatPanel mode="admin" />
    </section>
  </div>
</template>

<style scoped>
.ai-page {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  gap: 18px;
  align-items: stretch;
  height: calc(100vh - 150px);
  min-height: 520px;
}
.ai-guide {
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--card);
  box-shadow: var(--shadow);
  height: fit-content;
}
.ai-guide h3 {
  margin-bottom: 12px;
  font-size: 15px;
}
.ai-guide ul {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.ai-guide li {
  position: relative;
  padding-left: 14px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--ink-2);
}
.ai-guide li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 8px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--brand);
}
.ai-tip {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed var(--line);
  font-size: 12px;
  line-height: 1.7;
  color: var(--mut);
}
.ai-chat {
  min-height: 0;
}
</style>
