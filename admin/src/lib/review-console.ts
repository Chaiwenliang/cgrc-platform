/** 人审运营页路径与审核工作台深链 */

import type { OperatorConsoleConfig } from "../api/client";
import { DEFAULT_OPERATOR_CONSOLE } from "./app-integration-labels";
import { queueLabelFor, SCENE_LABELS } from "./queue-labels";

export function normalizeReviewBasePath(path?: string | null): string {
  const raw = (path ?? DEFAULT_OPERATOR_CONSOLE.review_path).trim() || DEFAULT_OPERATOR_CONSOLE.review_path;
  return raw.startsWith("/") ? raw.replace(/\/+$/, "") || "/reviews" : `/${raw}`.replace(/\/+$/, "");
}

export function reviewQueueHref(queueKey: string, console?: OperatorConsoleConfig | null): string {
  const base = normalizeReviewBasePath(console?.review_path);
  return `${base}?queue=${encodeURIComponent(queueKey)}`;
}

/** 进入队列推流审核（单屏连续审） */
export function reviewQueueStreamHref(queueKey: string, console?: OperatorConsoleConfig | null): string {
  return `${reviewQueueHref(queueKey, console)}&mode=stream`;
}

export function reviewQueueListHref(queueKey: string, console?: OperatorConsoleConfig | null): string {
  return `${reviewQueueHref(queueKey, console)}&mode=list`;
}

export function reviewTaskHref(
  reviewId: string,
  options?: { queueKey?: string; console?: OperatorConsoleConfig | null },
): string {
  const base = normalizeReviewBasePath(options?.console?.review_path);
  const q = options?.queueKey ? `?queue=${encodeURIComponent(options.queueKey)}` : "";
  return `${base}/${encodeURIComponent(reviewId)}${q}`;
}

export function reviewWorkspaceTitle(scene: string, queueDisplayName?: string): string {
  if (queueDisplayName?.trim()) return `${queueDisplayName} · 审核工作台`;
  const sceneLabel = queueLabelFor(SCENE_LABELS, scene);
  if (scene === "comment") return `${sceneLabel}审核工作台`;
  if (scene === "post") return `${sceneLabel}审核工作台`;
  if (scene === "ad") return `${sceneLabel}审核工作台`;
  return "审核工作台";
}

export type ReviewParentContext = {
  scene?: string;
  biz_content_id?: string;
  content_id?: string;
  text_preview?: string;
  author_user_id?: string;
  created_at?: string;
  author_profile?: ReviewAuthorAssessment;
};

export type ReviewAuthorAssessment = {
  user_id?: string | null;
  tags?: string[];
  policy_bundle?: string | null;
  profile?: Record<string, unknown>;
  metrics?: Record<string, unknown>;
  content_metrics?: Record<string, unknown>;
  restrictions?: {
    actions?: string[];
    dominant?: string | null;
    can_post?: boolean;
    can_comment?: boolean;
    can_ad?: boolean;
    appealing?: boolean;
  };
  penalties?: Array<{
    id?: string;
    action?: string;
    status?: string;
    reason_code?: string | null;
    source?: string;
    expires_at?: string | null;
  }>;
  active_penalty_count?: number;
  historical_penalty_count?: number;
  risk_hints?: string[];
  risk_level?: "low" | "medium" | "high" | string;
  parent_author_relation?: "same_author" | "different_author" | string;
};

/** @deprecated 使用 ReviewAuthorAssessment */
export type ReviewAuthorProfile = ReviewAuthorAssessment;

export type ReviewContentSnapshot = {
  text?: string;
  text_preview?: string;
  images?: string[];
  metadata?: Record<string, unknown>;
  model_steps?: Array<Record<string, unknown>>;
  parent_context?: ReviewParentContext;
  author_user_id?: string;
  author_profile?: ReviewAuthorAssessment;
  biz_content_id?: string;
  trace_id?: string;
  created_at?: string;
  updated_at?: string;
  metrics?: Record<string, unknown>;
  governance_decision?: string;
  public_visibility?: string;
  governance_resolution?: unknown;
  governance_timeline?: Array<{
    at?: string;
    kind: string;
    title: string;
    detail: Record<string, unknown>;
  }>;
  hit_detail?: {
    hit_rule_id?: string;
    match_source?: string;
    match_key?: string;
    matched_terms?: string[];
    rule_action_label?: string;
    triggered_decision_label?: string;
    summary?: string;
  };
};
