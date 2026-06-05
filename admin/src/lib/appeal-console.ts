/** 申诉运营页路径与推流深链 */

import type { OperatorConsoleConfig } from "../api/client";
import { DEFAULT_OPERATOR_CONSOLE } from "./app-integration-labels";

export function normalizeAppealBasePath(path?: string | null): string {
  const raw = (path ?? DEFAULT_OPERATOR_CONSOLE.appeal_path).trim() || DEFAULT_OPERATOR_CONSOLE.appeal_path;
  return raw.startsWith("/") ? raw.replace(/\/+$/, "") || "/appeals" : `/${raw}`.replace(/\/+$/, "");
}

export function appealQueueHref(queueKey: string, console?: OperatorConsoleConfig | null): string {
  const base = normalizeAppealBasePath(console?.appeal_path);
  return `${base}?queue=${encodeURIComponent(queueKey)}`;
}

export function appealQueueStreamHref(queueKey: string, console?: OperatorConsoleConfig | null): string {
  return `${appealQueueHref(queueKey, console)}&mode=stream`;
}

export function appealQueueListHref(queueKey: string, console?: OperatorConsoleConfig | null): string {
  return `${appealQueueHref(queueKey, console)}&mode=list`;
}

export function appealWorkspaceTitle(appealType: string, queueDisplayName?: string): string {
  const typeLabel = appealType === "penalty" ? "处罚申诉" : appealType === "content" ? "内容申诉" : "申诉";
  if (queueDisplayName?.trim()) return `${queueDisplayName} · ${typeLabel}工作台`;
  return `${typeLabel}工作台`;
}

export type AppealTargetContext = {
  kind?: "penalty" | "content";
  penalty_id?: string;
  action?: string;
  action_label?: string;
  status?: string;
  reason_code?: string | null;
  source?: string;
  expires_at?: string | null;
  content_id?: string;
  biz_content_id?: string;
  scene?: string;
  text_preview?: string;
  governance_decision?: string;
  public_visibility?: string;
  hit_rule_id?: string | null;
  created_at?: string;
};

export type AppealContextSnapshot = {
  appeal_type?: string;
  user_id?: string;
  target_id?: string;
  reason?: string;
  machine_route?: string | null;
  machine_recommendation?: string | null;
  machine_confidence?: number | null;
  queue_key?: string | null;
  policy_bundle?: string | null;
  created_at?: string;
  author_profile?: Record<string, unknown>;
  target_context?: AppealTargetContext;
};
