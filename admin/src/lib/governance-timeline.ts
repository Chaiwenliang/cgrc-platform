import type { ContentTraceTimelineItem } from "../api/client";
import { actionLabel, recLabel } from "./review-judgment";
import { formatHitTriggerLines, type PolicyHitDetail } from "./review-hit-detail";
import { queueLabelFor, SCENE_LABELS } from "./queue-labels";

export const TIMELINE_KIND_LABEL: Record<string, string> = {
  submit: "提交",
  model: "模型",
  strategy: "策略",
  governance: "机审",
  review: "人审",
  webhook: "回调",
  appeal: "申诉",
  audit: "审计",
};

export function fmtTimelineTime(value?: string | null) {
  if (!value) return "—";
  return value.slice(0, 19).replace("T", " ");
}

function line(label: string, value: unknown): string | null {
  if (value == null || value === "") return null;
  return `${label}：${String(value)}`;
}

export function timelineDetailLines(ev: ContentTraceTimelineItem): string[] {
  const d = ev.detail ?? {};
  const hitDetail =
    d.hit_detail && typeof d.hit_detail === "object" ? (d.hit_detail as PolicyHitDetail) : null;
  const triggerLines = formatHitTriggerLines(hitDetail);

  switch (ev.kind) {
    case "submit":
      return [
        line("场景", queueLabelFor(SCENE_LABELS, String(d.scene ?? ""))),
        line("作者", d.author_user_id),
        line("业务 ID", d.biz_content_id),
      ].filter(Boolean) as string[];
    case "strategy": {
      const meta = [
        line("生效策略", d.strategy_name ?? d.strategy_id),
        line("策略包", d.policy_bundle ?? d.bundle),
        line("人审队列", d.review_queue_key),
      ].filter(Boolean) as string[];
      return triggerLines.length ? [...triggerLines, ...meta] : [
        line("命中规则", d.hit_rule_id),
        line("策略包", d.policy_bundle ?? d.bundle),
        line("处置", d.disposition_label ?? actionLabel(String(d.disposition_action ?? ""))),
        line("人审队列", d.review_queue_key),
      ].filter(Boolean) as string[];
    }
    case "model":
      return [
        line("建议", recLabel(String(d.recommendation ?? ""))),
        d.confidence != null ? line("置信", `${Math.round(Number(d.confidence) * 100)}%`) : null,
        line("模式", d.mode_label ?? d.mode),
        line("理由", d.reason),
      ].filter(Boolean) as string[];
    case "governance": {
      const outcome = [
        line("可见性", d.visibility_label ?? d.public_visibility),
        line("曝光层级", d.exposure_tier),
      ].filter(Boolean) as string[];
      return triggerLines.length ? [...triggerLines, ...outcome] : [
        line("决策", d.decision_label ?? d.governance_decision),
        line("可见性", d.visibility_label ?? d.public_visibility),
        line("规则", d.hit_rule_id),
        line("策略包", d.policy_bundle),
        line("曝光层级", d.exposure_tier),
      ].filter(Boolean) as string[];
    }
    case "review":
      return [
        line("队列", d.queue_key),
        line("规则", d.hit_rule_id),
        line("策略包", d.policy_bundle),
        line("审核员", d.assignee_id),
        line("状态", d.status),
        line("备注", d.reviewer_note),
      ].filter(Boolean) as string[];
    case "webhook":
      return [
        line("事件", d.event_type),
        line("状态", d.status),
        line("重试", d.attempts),
      ].filter(Boolean) as string[];
    case "appeal":
      return [
        line("用户", d.user_id),
        line("路由", d.machine_route),
        line("队列", d.queue_key),
        line("理由", d.reason),
      ].filter(Boolean) as string[];
    case "audit":
      return [
        line("操作", d.action),
        line("操作人", d.operator_id),
      ].filter(Boolean) as string[];
    default:
      return Object.entries(d)
        .slice(0, 4)
        .map(([k, v]) => line(k, v))
        .filter(Boolean) as string[];
  }
}

export function timelineSummary(events: ContentTraceTimelineItem[]): string {
  if (!events.length) return "暂无链路";
  const latest = events[events.length - 1];
  const stage = TIMELINE_KIND_LABEL[latest.kind] ?? latest.kind;
  return `${events.length} 个环节 · 当前 ${stage}`;
}
