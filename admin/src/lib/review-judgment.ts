/** 审核工作台：结论推导与标准依据 */

import type { AppealItem, GovernanceStandardListItem, ModelHintsPayload, ReviewItem } from "../api/client";
import type { ModelHintStep } from "../components/ModelHintsPanel";
import type { ReviewContentSnapshot } from "./review-console";

export type GovernanceResolutionView = {
  strategy_id?: string | null;
  strategy_name?: string | null;
  bundle?: string | null;
  product_key?: string | null;
  scene?: string | null;
  hit_rule_id?: string | null;
  disposition_action?: string | null;
  review_queue_key?: string | null;
};

export type ReviewConclusionTone = "ok" | "warn" | "danger" | "neutral";

export type ReviewConclusionView = {
  headline: string;
  tone: ReviewConclusionTone;
  /** 一行附注：规则 / 策略包 / 机审动作 */
  subline?: string;
  /** 仅在有模型理由时展示 */
  detail?: string;
  source: "model" | "machine" | "pending";
};

export type StandardBasisItem = {
  id: string;
  standard_key: string;
  title: string;
  version_label?: string;
  domain: string;
  excerpt: string;
  /** 挂载到时间线的哪一步：策略命中 / 人审队列 */
  bind_kind: "strategy" | "review";
  /** 为何与本 case 关联（展示给审核员） */
  match_reason: string;
  /** 预留：接入 AI 后替换为模型生成的条款引用 */
  ai_citation_pending: boolean;
};

const REC_LABELS: Record<string, string> = {
  pass: "建议通过",
  review: "建议人审",
  block: "建议拦截",
  reject: "建议驳回",
};

const MACHINE_LABELS: Record<string, string> = {
  review: "机审：送人审",
  block: "机审：拦截",
  pass: "机审：放行",
};

const ACTION_LABELS: Record<string, string> = {
  review: "送人审",
  block: "拦截",
  pass: "放行",
  notify: "通知",
};

export function recLabel(rec?: string | null) {
  if (!rec) return "—";
  return REC_LABELS[rec] ?? rec;
}

export function actionLabel(action?: string | null) {
  if (!action) return "—";
  return ACTION_LABELS[action] ?? action;
}

export function toneFromRecommendation(rec?: string | null): ReviewConclusionTone {
  if (rec === "block" || rec === "reject") return "danger";
  if (rec === "review") return "warn";
  if (rec === "pass") return "ok";
  return "neutral";
}

export function parseGovernanceResolution(raw: unknown): GovernanceResolutionView | null {
  if (!raw || typeof raw !== "object") return null;
  const o = raw as Record<string, unknown>;
  return {
    strategy_id: o.strategy_id != null ? String(o.strategy_id) : null,
    strategy_name: o.strategy_name != null ? String(o.strategy_name) : null,
    bundle: o.bundle != null ? String(o.bundle) : null,
    product_key: o.product_key != null ? String(o.product_key) : null,
    scene: o.scene != null ? String(o.scene) : null,
    hit_rule_id: o.hit_rule_id != null ? String(o.hit_rule_id) : null,
    disposition_action: o.disposition_action != null ? String(o.disposition_action) : null,
    review_queue_key: o.review_queue_key != null ? String(o.review_queue_key) : null,
  };
}

export function collectModelSteps(
  hints?: ModelHintsPayload | null,
  snapshotSteps?: unknown,
): ModelHintStep[] {
  const fromHints = hints?.steps ?? [];
  if (fromHints.length) return fromHints;
  if (!Array.isArray(snapshotSteps)) return [];
  return snapshotSteps
    .filter((s): s is ModelHintStep => Boolean(s && typeof s === "object" && (s as ModelHintStep).recommendation))
    .map((s) => ({
      slot: s.slot,
      label: s.label,
      recommendation: s.recommendation,
      confidence: s.confidence,
      reason: s.reason,
      mode: s.mode,
      applied_decision: s.applied_decision,
    }));
}

export function primaryModelStep(steps: ModelHintStep[]): ModelHintStep | null {
  if (!steps.length) return null;
  const applied = steps.find((s) => s.applied_decision);
  if (applied) return applied;
  const review = steps.find((s) => s.recommendation === "review" || s.recommendation === "block");
  return review ?? steps[0];
}

function buildConclusionSubline(
  task: Pick<ReviewItem, "hit_rule_id" | "policy_bundle">,
  resolution: GovernanceResolutionView | null,
): string | undefined {
  const parts: string[] = [];
  const rule = task.hit_rule_id ?? resolution?.hit_rule_id;
  const bundle = task.policy_bundle ?? resolution?.bundle;
  const action = resolution?.disposition_action;
  if (rule) parts.push(rule);
  if (bundle) parts.push(`策略包 ${bundle}`);
  if (action) parts.push(actionLabel(action));
  return parts.length ? parts.join(" · ") : undefined;
}

export function deriveReviewConclusion(
  task: Pick<ReviewItem, "hit_rule_id" | "policy_bundle">,
  resolution: GovernanceResolutionView | null,
  snapshot: ReviewContentSnapshot | null,
  modelSteps: ModelHintStep[],
): ReviewConclusionView {
  const subline = buildConclusionSubline(task, resolution);
  const primary = primaryModelStep(modelSteps);

  if (primary?.recommendation) {
    const conf =
      primary.confidence != null ? `（置信 ${Math.round(primary.confidence * 100)}%）` : "";
    return {
      headline: `${recLabel(primary.recommendation)}${conf}`,
      tone: toneFromRecommendation(primary.recommendation),
      subline,
      detail: primary.reason?.trim() || undefined,
      source: "model",
    };
  }

  const machine = snapshot?.governance_decision;
  if (machine) {
    return {
      headline: MACHINE_LABELS[machine] ?? `机审：${machine}`,
      tone: toneFromRecommendation(machine),
      subline,
      source: "machine",
    };
  }

  return {
    headline: "待人审裁定",
    tone: "warn",
    subline,
    source: "pending",
  };
}

function excerptRuleContent(text: string, maxLen = 200): string {
  const flat = text.replace(/\s+/g, " ").trim();
  if (flat.length <= maxLen) return flat;
  return `${flat.slice(0, maxLen)}…`;
}

function pickContextExcerpt(full: string, hitRule: string, decision?: string | null): string {
  const lines = full.split(/\n+/).map((l) => l.trim()).filter(Boolean);
  if (!lines.length) return excerptRuleContent(full);

  const needles = [hitRule, decision === "review" ? "送人审" : "", decision === "block" ? "block" : ""].filter(Boolean);
  for (const needle of needles) {
    const hit = lines.find((l) => l.includes(needle));
    if (hit) return excerptRuleContent(hit, 160);
  }
  if (decision === "review") {
    const reviewLine = lines.find((l) => /review|送人审|人审/.test(l));
    if (reviewLine) return excerptRuleContent(reviewLine, 160);
  }
  return excerptRuleContent(lines[0] ?? full, 160);
}

export type StandardMatch = {
  standard: GovernanceStandardListItem;
  bind_kind: "strategy" | "review";
  match_reason: string;
  score: number;
};

export function buildStandardBasisItems(matches: StandardMatch[]): StandardBasisItem[] {
  return matches.map(({ standard: s, bind_kind, match_reason }) => ({
    id: s.id,
    standard_key: s.standard_key,
    title: s.title,
    version_label: s.active_version?.version_label,
    domain: s.domain,
    excerpt: excerptRuleContent(s.active_version?.rule_content ?? s.active_version?.requirement_summary ?? ""),
    bind_kind,
    match_reason,
    ai_citation_pending: true,
  }));
}

function hasExplicitBinding(s: GovernanceStandardListItem): boolean {
  return (
    (s.bound_queue_keys?.length ?? 0) > 0 ||
    (s.bound_scenes?.length ?? 0) > 0 ||
    Boolean(s.policy_bundle?.trim())
  );
}

function matchExplicitStandard(
  s: GovernanceStandardListItem,
  task: Pick<ReviewItem, "scene" | "queue_key">,
  bundle: string,
): StandardMatch | null {
  const queues = s.bound_queue_keys ?? [];
  const scenes = s.bound_scenes ?? [];
  const bundleKey = s.policy_bundle?.trim() ?? "";

  if (!queues.length && !scenes.length && !bundleKey) return null;

  const queueOk = !queues.length || Boolean(task.queue_key && queues.includes(task.queue_key));
  const sceneOk = !scenes.length || scenes.includes(task.scene);
  const bundleOk = !bundleKey || bundleKey === bundle;

  if (!queueOk || !sceneOk || !bundleOk) return null;

  const bind_kind: "strategy" | "review" =
    queues.length > 0 || s.domain === "review_ops" || s.domain === "appeal_ops" ? "review" : "strategy";

  const parts: string[] = [];
  if (queues.length && task.queue_key && queues.includes(task.queue_key)) {
    parts.push(`队列 ${task.queue_key}`);
  }
  if (scenes.length && scenes.includes(task.scene)) {
    parts.push(`场景 ${task.scene}`);
  }
  if (bundleKey && bundleKey === bundle) {
    parts.push(`策略包 ${bundleKey}`);
  }

  return {
    standard: s,
    bind_kind,
    match_reason: `标准显式绑定（${parts.join(" · ")}）· 供裁定参考（非机审命中）`,
    score: 10,
  };
}

function matchHeuristicStandards(
  standards: GovernanceStandardListItem[],
  task: Pick<ReviewItem, "hit_rule_id" | "policy_bundle" | "scene" | "queue_key">,
  resolution: GovernanceResolutionView | null,
  snapshot?: Pick<ReviewContentSnapshot, "governance_decision"> | null,
): StandardMatch[] {
  const rule = task.hit_rule_id ?? resolution?.hit_rule_id ?? "";
  const bundle = task.policy_bundle ?? resolution?.bundle ?? "";
  const decision = snapshot?.governance_decision ?? resolution?.disposition_action ?? "";

  const scored: StandardMatch[] = standards.map((s) => {
    let score = 0;
    let bind_kind: "strategy" | "review" = "strategy";
    let match_reason = "";
    const ruleContent = s.active_version?.rule_content ?? "";
    const reqText = (s.active_version?.requirements ?? [])
      .map((r) => `${r.title} ${r.description}`)
      .join(" ");

    if (s.domain === "content_safety" || s.standard_key === "content_block_norm") {
      if (rule && (ruleContent.includes(rule) || rule.includes("review") || rule.includes("suspect"))) {
        score += 5;
        bind_kind = "strategy";
        match_reason = `机审已命中 ${rule}；此标准供裁定参考（非机审直接命中）`;
      } else if (decision === "review" || decision === "block") {
        score += 3;
        bind_kind = "strategy";
        match_reason = `机审决策为 ${actionLabel(String(decision))}；对照内容安全标准参考`;
      }
      if (bundle && s.policy_bundle === bundle) score += 1;
    }

    if (s.domain === "review_ops") {
      if (task.queue_key || decision === "review") {
        score += 4;
        bind_kind = "review";
        match_reason = task.queue_key
          ? `已进入队列 ${task.queue_key}；对照人审标准参考`
          : "送人审后需按人审标准参考规范认领与结案";
      }
      if (bundle && s.policy_bundle === bundle) score += 1;
    }

    if (s.domain === "appeal_ops") {
      score = 0;
    }

    if (rule && reqText.includes(rule)) score += 1;

    return { standard: s, bind_kind, match_reason, score };
  });

  const picked = scored
    .filter(({ score, match_reason }) => score >= 3 && match_reason)
    .sort((a, b) => b.score - a.score);

  const byKind: StandardMatch[] = [];
  const strategyHit = picked.find((m) => m.bind_kind === "strategy");
  const reviewHit = picked.find((m) => m.bind_kind === "review");
  if (strategyHit) byKind.push(strategyHit);
  if (reviewHit) byKind.push(reviewHit);
  return byKind;
}

function pickExplicitMatches(matches: StandardMatch[]): StandardMatch[] {
  const sorted = [...matches].sort((a, b) => {
    if (a.standard.standard_key === "review_decision") return -1;
    if (b.standard.standard_key === "review_decision") return 1;
    return b.score - a.score;
  });
  const byKind: StandardMatch[] = [];
  const strategyHit = sorted.find((m) => m.bind_kind === "strategy");
  const reviewHit = sorted.find((m) => m.bind_kind === "review");
  if (strategyHit) byKind.push(strategyHit);
  if (reviewHit) byKind.push(reviewHit);
  if (!byKind.length && sorted.length) byKind.push(sorted[0]);
  return byKind;
}

export function matchStandardsForReview(
  standards: GovernanceStandardListItem[],
  task: Pick<ReviewItem, "hit_rule_id" | "policy_bundle" | "scene" | "queue_key">,
  resolution: GovernanceResolutionView | null,
  snapshot?: Pick<ReviewContentSnapshot, "governance_decision"> | null,
): StandardMatch[] {
  const bundle = task.policy_bundle ?? resolution?.bundle ?? "";
  const active = standards.filter((s) => s.status === "active" && s.active_version);
  if (!active.length) return [];

  const explicit = active
    .filter(hasExplicitBinding)
    .map((s) => matchExplicitStandard(s, task, bundle))
    .filter((m): m is StandardMatch => m !== null);

  if (explicit.length) {
    return pickExplicitMatches(explicit);
  }

  return matchHeuristicStandards(active, task, resolution, snapshot);
}

export function matchStandardsForAppeal(
  standards: GovernanceStandardListItem[],
  appeal: Pick<AppealItem, "queue_key" | "policy_bundle" | "appeal_type">,
  fallbackQueueKey?: string,
): StandardMatch[] {
  const queueKey = appeal.queue_key ?? fallbackQueueKey ?? "";
  const task = { scene: appeal.appeal_type, queue_key: queueKey };
  const bundle = appeal.policy_bundle ?? "";
  const active = standards.filter((s) => s.status === "active" && s.active_version);
  if (!active.length) return [];

  const explicit = active
    .map((s) => matchExplicitStandard(s, task, bundle))
    .filter((m): m is StandardMatch => m !== null)
    .filter(
      (m) =>
        m.standard.domain === "appeal_ops" ||
        (m.standard.bound_queue_keys?.length ?? 0) > 0,
    );

  if (explicit.length) {
    return [...explicit].sort((a, b) => b.score - a.score).slice(0, 3);
  }

  return active
    .filter((s) => s.domain === "appeal_ops")
    .map((s) => ({
      standard: s,
      bind_kind: "review" as const,
      match_reason: queueKey
        ? `已进入申诉队列 ${queueKey}；对照申诉运营标准参考（非机审命中）`
        : "对照申诉运营标准参考（非机审命中）",
      score: 4,
    }))
    .slice(0, 2);
}

export function standardsForTimelineEvent(
  kind: string,
  title: string,
  standards: StandardBasisItem[],
): StandardBasisItem[] {
  if (kind === "strategy" || kind === "governance") {
    return standards.filter((s) => s.bind_kind === "strategy");
  }
  if (kind === "review" && title.includes("进入人审")) {
    return standards.filter((s) => s.bind_kind === "review");
  }
  return [];
}

export function contextualStandardExcerpt(
  item: StandardBasisItem,
  hitRule: string,
  decision?: string | null,
): string {
  return pickContextExcerpt(item.excerpt, hitRule, decision);
}
