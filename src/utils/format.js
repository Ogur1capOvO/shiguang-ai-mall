/**
 * 前端格式化工具（原 src/mock/helpers.js 迁移而来，与后端接口无耦合）
 */

/** 金额千分位：48260 → ¥48,260 */
export function money(value, withSymbol = true) {
  const num = Number(value) || 0
  const text = num.toLocaleString('zh-CN', {
    minimumFractionDigits: num % 1 === 0 ? 0 : 2,
    maximumFractionDigits: 2
  })
  return withSymbol ? `¥${text}` : text
}

/** 手机号脱敏：13812344210 → 138****4210 */
export function maskPhone(phone) {
  const text = String(phone || '')
  return text.length === 11 ? `${text.slice(0, 3)}****${text.slice(7)}` : text
}

/** 日期格式化：2026-10-15T09:12 → 10-15 09:12（withYear 时带年份） */
export function formatDate(input, withYear = false) {
  const d = new Date(input)
  if (Number.isNaN(d.getTime())) return String(input || '')
  const p = (n) => String(n).padStart(2, '0')
  const date = `${p(d.getMonth() + 1)}-${p(d.getDate())}`
  const time = `${p(d.getHours())}:${p(d.getMinutes())}`
  return withYear ? `${d.getFullYear()}-${date} ${time}` : `${date} ${time}`
}

/** 库存 → 状态等级 + 文案（后台标签用，规则与后端一致） */
export function stockLevel(stock, offShelf = false) {
  if (offShelf) return { key: 'gray', text: '已下架' }
  if (stock <= 0) return { key: 'red', text: '缺货' }
  if (stock < 100) return { key: 'amber', text: '低库存' }
  return { key: 'green', text: '在售' }
}

/** 用户端展示用的库存文案：充足 / 紧张 / 缺货 */
export function stockText(stock) {
  if (stock <= 0) return '缺货'
  if (stock < 100) return '紧张'
  return '充足'
}
