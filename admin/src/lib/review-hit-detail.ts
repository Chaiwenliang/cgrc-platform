import type { ReviewContentSnapshot } from "./review-console";

export type PolicyHitDetail = {
  hit_rule_id?: string;
  match_type?: string;
  match_field?: string;
  match_source?: "keyword" | "wordlist" | "field" | "rule" | string;
  match_key?: string;
  matched_terms?: string[];
  rule_action?: string;
  rule_action_label?: string;
  triggered_decision?: string;
  triggered_decision_label?: string;
  summary?: string;
};

export function pickHitDetail(snapshot: ReviewContentSnapshot | null): PolicyHitDetail | null {
  if (!snapshot?.hit_detail || typeof snapshot.hit_detail !== "object") return null;
  return snapshot.hit_detail as PolicyHitDetail;
}

export function formatHitTriggerLines(detail: PolicyHitDetail | null): string[] {
  if (!detail) return [];
  const lines: string[] = [];
  if (detail.match_source === "wordlist" && detail.match_key) {
    const terms = (detail.matched_terms ?? []).slice(0, 3).join("、");
    lines.push(`命中词表：${detail.match_key}${terms ? `（命中 ${terms}）` : ""}`);
  } else if (detail.match_source === "keyword" && detail.match_key) {
    lines.push(`命中关键词：「${detail.match_key}」`);
  } else if (detail.match_field && detail.match_key) {
    lines.push(`条件：${detail.match_field} = ${detail.match_key}`);
  }
  if (detail.hit_rule_id) lines.push(`触发规则：${detail.hit_rule_id}`);
  if (detail.rule_action_label) lines.push(`规则动作：${detail.rule_action_label}`);
  if (detail.triggered_decision_label) lines.push(`机审结果：${detail.triggered_decision_label}`);
  return lines;
}

export function formatHitChainSummary(detail: PolicyHitDetail | null, fallbackRule?: string): string | null {
  if (detail?.summary) return detail.summary;
  if (fallbackRule) return `命中规则 ${fallbackRule}`;
  return null;
}
