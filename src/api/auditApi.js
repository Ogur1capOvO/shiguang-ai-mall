/**
 * 审计日志接口（超级管理员，真实后端 /api/admin/audit-logs）
 */
import { request } from './http'

export function listAuditLogs(token, params = {}) {
  return request('/admin/audit-logs', { token, query: params })
}
