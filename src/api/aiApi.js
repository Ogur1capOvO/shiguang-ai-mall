/**
 * AI 助手接口：买家只读问答 / 管理员问答（含待确认草案）/ 草案确认
 */
import { request } from './http'

/** 买家问答（只读工具，账号由服务端注入） */
export function buyerChat(token, message, options = {}) {
  return request('/app/ai/chat', { method: 'POST', token, body: { message, ...options } })
}

/** 管理员问答：返回 { answer, actions }，actions 为待确认草案 */
export function adminChat(token, message) {
  return request('/admin/ai/chat', { method: 'POST', token, body: { message } })
}

/** 确认或取消草案；approve=false 表示取消 */
export function confirmAiAction(token, actionToken, approve = true) {
  return request(`/admin/ai/actions/${encodeURIComponent(actionToken)}`, {
    method: 'POST',
    token,
    body: { approve }
  })
}

export function buyerGuide(token, message) {
  return request('/app/ai/guide', { method: 'POST', token, body: { message } })
}
