/** 内容明细：处置日志 action 中文说明 */

export const CONTENT_AUDIT_ACTION_LABELS: Record<string, string> = {
  review_claim: "认领人审任务",
  review_decide: "人审裁定",
  content_governance_patch: "人工修正治理结论",
  strategy_activate: "策略激活",
  strategy_update: "策略更新",
};

export function formatAuditOperator(log: {
  operator_id?: string;
  operator_name?: string | null;
}): string {
  if (log.operator_name) return `${log.operator_name}（${log.operator_id ?? "—"}）`;
  return log.operator_id ?? "—";
}

export function formatAuditAction(action?: string | null): string {
  if (!action) return "操作";
  return CONTENT_AUDIT_ACTION_LABELS[action] ?? action;
}
