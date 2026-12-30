/**
 * 仪表盘聚合 + 商城公开经营数据
 */
import { request } from './http'

/** 后台仪表盘：KPI / 14 天趋势 / 分类占比 / 待处理订单 / Top5 */
export function getDashboard(token) {
  return request('/admin/dashboard', { token })
}

/** 登录页左侧数据卡（匿名） */
export function getLoginSummary() {
  return request('/shop/login-summary')
}
