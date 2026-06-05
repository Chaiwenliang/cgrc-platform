/** 从策略 config 解析 C 方案链路视图 */

import type { StrategyItem } from "../api/client";
import { confidenceRoutingForAction } from "./governance-intent";
import {
  formatBundleNote,
  formatStrategyRuleHint,
  GOVERNANCE_DECISION_LABELS,
  inferPriorityTier,
  strategyLabelFor,
} from "./strategy-labels";

export type StrategyChainView = {
  bundle: string;
  bundleNote: string;
  matchKind: "keywords" | "wordlist" | "rule" | "unknown";
  matchSummary: string;
  matchDetail: string;
  action: string;
  actionLabel: string;
  priorityTier: string | null;
  scopeProducts: string[];
  scopeScenes: string[];
  scopeThresholds: string[];
  reviewQueueKey: string | null;
  appealQueueKey: string | null;
  preReviewMode: string;
  contentQcMode: string;
  qcMode: string;
  ruleHint: string;
};

function readConfig(strategy: StrategyItem): Record<string, unknown> {
  return (strategy.config as Record<string, unknown>) ?? {};
}

export function parseStrategyChain(strategy: StrategyItem): StrategyChainView {
  const cfg = readConfig(strategy);
  const scope = (cfg.scope as Record<string, unknown>) ?? {};
  const pipe = (cfg.model_pipeline as Record<string, Record<string, unknown>>) ?? {};
  const rules = (cfg.rules as Array<Record<string, unknown>>) ?? [];
  const rule = rules[0] ?? {};
  const disp = (rule.disposition as Record<string, unknown>) ?? {};
  const match = (rule.match as Record<string, unknown>) ?? {};

  const action = String(rule.action ?? "");
  const priorityTier = inferPriorityTier(rule as { priority_tier?: string; priority?: number });
  const wordlistKey = cfg.wordlist_key != null ? String(cfg.wordlist_key) : match.wordlist_key != null ? String(match.wordlist_key) : "";
  const keywords = Array.isArray(cfg.keywords)
    ? cfg.keywords.map(String)
    : Array.isArray(match.keywords)
      ? match.keywords.map(String)
      : [];

  let matchKind: StrategyChainView["matchKind"] = "unknown";
  let matchSummary = "未配置匹配";
  let matchDetail = "";

  if (wordlistKey) {
    matchKind = "wordlist";
    matchSummary = `词表 ${wordlistKey}`;
    matchDetail = "引用词表命中";
  } else if (keywords.length) {
    matchKind = "keywords";
    const preview = keywords.slice(0, 4).join("、");
    matchSummary = keywords.length > 4 ? `${preview}… 等 ${keywords.length} 词` : preview;
    matchDetail = "关键词匹配";
  } else if (rules.length) {
    matchKind = "rule";
    matchSummary = String(rule.rule_id ?? rule.id ?? "规则");
    matchDetail = "结构化规则";
  }

  const scopeProducts = Array.isArray(scope.product_keys) ? scope.product_keys.map(String) : [];
  const scopeScenes = Array.isArray(scope.scenes) ? scope.scenes.map(String) : [];
  const scopeThresholds: string[] = [];
  if (scope.likes_threshold != null) scopeThresholds.push(`点赞≥${scope.likes_threshold}`);
  if (scope.reports_threshold != null) scopeThresholds.push(`举报≥${scope.reports_threshold}`);

  return {
    bundle: strategy.bundle,
    bundleNote: formatBundleNote(strategy.bundle),
    matchKind,
    matchSummary,
    matchDetail,
    action,
    actionLabel: strategyLabelFor(GOVERNANCE_DECISION_LABELS, action, action || "—"),
    priorityTier,
    scopeProducts,
    scopeScenes,
    scopeThresholds,
    reviewQueueKey: disp.review_queue_key != null ? String(disp.review_queue_key) : null,
    appealQueueKey: disp.appeal_queue_key != null ? String(disp.appeal_queue_key) : null,
    preReviewMode: String(pipe.content_pre_review?.mode ?? "inherit"),
    contentQcMode: String(pipe.content_qc?.mode ?? "inherit"),
    qcMode: String(disp.qc_mode ?? "inherit"),
    ruleHint: formatStrategyRuleHint(rule as { action?: string; priority_tier?: string; priority?: number }),
  };
}

export function formatStrategyChainMini(chain: StrategyChainView): string {
  const actionLabel =
    chain.action === "review" ? confidenceRoutingForAction(chain.action).label : chain.actionLabel;
  const parts: string[] = [chain.matchSummary, actionLabel];
  if (chain.reviewQueueKey) parts.push(chain.reviewQueueKey);
  else if (chain.action === "review") parts.push("队列自动匹配");
  return parts.filter(Boolean).join(" → ");
}
