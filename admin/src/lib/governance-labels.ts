/** 看板与明细中的治理枚举中文说明 */

export const GOVERNANCE_DECISION_LABELS: Record<string, string> = {
  block: "拦截",
  review: "送人审",
  suspect: "嫌疑",
  allow: "放行",
  demote: "下沉",
  fold: "折叠",
  author_only: "仅自见",
};

export const PUBLIC_VISIBILITY_LABELS: Record<string, string> = {
  public: "公开",
  hidden: "隐藏",
  author_only: "仅作者可见",
  folded: "折叠",
};

export const GOVERNANCE_STATUS_LABELS: Record<string, string> = {
  pending: "待治理",
  running: "治理中",
  completed: "已完成",
  failed: "失败",
};

export const EXPOSURE_TIER_LABELS: Record<string, string> = {
  normal: "正常",
  reduced: "降权",
  suppressed: "抑制",
};

export const REVIEW_STATUS_LABELS: Record<string, string> = {
  pending: "待认领",
  in_progress: "已认领待裁",
  approved: "已通过",
  rejected: "已驳回",
};

export const APPEAL_STATUS_LABELS: Record<string, string> = {
  pending_human: "待人工",
  approved: "已批准",
  rejected: "已驳回",
};

export const MACHINE_ROUTE_LABELS: Record<string, string> = {
  human_required: "转人工",
  auto_reject: "机审驳回",
};

export function labelFor(map: Record<string, string>, key: string): string {
  return map[key] ?? key;
}
