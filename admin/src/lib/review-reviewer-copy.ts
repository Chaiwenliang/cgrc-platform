/** 审核工作台：面向审核员的通俗文案（隐藏内部 rule_id 等技术细节） */

import type { ReviewItem } from "../api/client";
import type { ReviewConclusionView, GovernanceResolutionView } from "./review-judgment";
import { actionLabel } from "./review-judgment";
import type { PolicyHitDetail } from "./review-hit-detail";
import { queueLabelFor, SCENE_LABELS } from "./queue-labels";

export type ReviewerTriggerView = {
  /** 一句话说明为何需要人工 */
  headline: string;
  /** 分步说明（2–4 步） */
  steps: string[];
  /** 关键事实，供快速扫读 */
  facts: { label: string; value: string; mono?: boolean }[];
  /** 机审/模型意见（若有） */
  machineOpinion?: string;
};

function matchCause(detail: PolicyHitDetail | null): string | null {
  if (!detail) return null;
  if (detail.match_source === "keyword" && detail.match_key) {
    return `正文包含关键词「${detail.match_key}」`;
  }
  if (detail.match_source === "wordlist" && detail.match_key) {
    const terms = (detail.matched_terms ?? []).slice(0, 3).join("、");
    return terms
      ? `正文命中词表「${detail.match_key}」中的「${terms}」`
      : `正文命中词表「${detail.match_key}」`;
  }
  if (detail.match_field && detail.match_key) {
    return `${detail.match_field} 满足条件「${detail.match_key}」`;
  }
  return null;
}

function humanMachineDecision(detail: PolicyHitDetail | null, decision?: string | null): string {
  return (
    detail?.triggered_decision_label ??
    detail?.rule_action_label ??
    (decision ? actionLabel(decision) : "送人审")
  );
}

export function buildReviewerTriggerView(
  detail: PolicyHitDetail | null,
  task: Pick<ReviewItem, "hit_rule_id" | "policy_bundle" | "scene" | "queue_key">,
  resolution: GovernanceResolutionView | null,
  conclusion: ReviewConclusionView,
  snapshotDecision?: string | null,
): ReviewerTriggerView {
  const cause = matchCause(detail);
  const machineLabel = humanMachineDecision(detail, snapshotDecision ?? resolution?.disposition_action);
  const sceneLabel = queueLabelFor(SCENE_LABELS, task.scene);
  const bundle = task.policy_bundle ?? resolution?.bundle;
  const ruleId = task.hit_rule_id ?? resolution?.hit_rule_id ?? detail?.hit_rule_id;

  let headline: string;
  if (conclusion.source === "model") {
    headline = `AI 辅助意见：${conclusion.headline}`;
  } else if (cause) {
    headline = `${cause}，机审无法直接结案，需要你人工判断`;
  } else if (conclusion.headline !== "待人审裁定") {
    headline = `${conclusion.headline}，请对照下方标准裁定`;
  } else {
    headline = "机审无法直接判定，需要你人工审核";
  }

  const steps: string[] = [];
  steps.push(`用户提交了${sceneLabel}内容，系统自动扫描`);
  if (cause) {
    steps.push(`检测发现：${cause}`);
  } else if (ruleId) {
    steps.push("检测命中一条需人工复核的策略规则");
  } else {
    steps.push("检测发现疑似风险或边界内容");
  }
  steps.push(`机审结论：${machineLabel}（不确定或策略要求人工复核）`);
  steps.push("任务已分配到当前队列，等待你的通过/驳回裁定");

  const facts: ReviewerTriggerView["facts"] = [];
  if (detail?.match_key) {
    facts.push({
      label: detail.match_source === "wordlist" ? "命中词表" : "命中词",
      value: detail.match_key,
      mono: true,
    });
  }
  facts.push({ label: "机审结论", value: machineLabel });
  if (bundle) facts.push({ label: "策略包", value: bundle, mono: true });
  if (ruleId) facts.push({ label: "内部规则", value: ruleId, mono: true });

  return {
    headline,
    steps,
    facts,
    machineOpinion:
      conclusion.source === "model"
        ? conclusion.detail
        : conclusion.source === "machine"
          ? conclusion.headline
          : undefined,
  };
}

/** 送审链路折叠摘要：审核员可读 */
export function reviewerTimelineSummary(eventCount: number, latestKind?: string): string {
  if (!eventCount) return "暂无处理记录";
  const stageLabels: Record<string, string> = {
    submit: "已提交",
    strategy: "策略命中",
    governance: "机审分流",
    model: "模型评估",
    review: "等待人工",
    audit: "已审计",
  };
  const stage = latestKind ? (stageLabels[latestKind] ?? "处理中") : "处理中";
  if (latestKind === "review" || latestKind === "governance") {
    return `共 ${eventCount} 步 · 当前等待你审核`;
  }
  return `共 ${eventCount} 步 · 当前 ${stage}`;
}
