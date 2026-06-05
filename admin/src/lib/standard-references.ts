/** 标准 ↔ 策略/队列 反向引用（C 方案互链） */

import type { GovernanceStandardListItem, QueueConfig, StrategyItem } from "../api/client";

export type StandardReferenceMatch = {
  standard: GovernanceStandardListItem;
  reasons: string[];
};

export function extractStrategyReviewQueueKey(config: Record<string, unknown>): string | null {
  const rules = config.rules;
  if (!Array.isArray(rules) || !rules.length) return null;
  const disp = (rules[0] as Record<string, unknown>)?.disposition;
  if (!disp || typeof disp !== "object") return null;
  const key = (disp as Record<string, unknown>).review_queue_key;
  return key != null && String(key).trim() ? String(key).trim() : null;
}

export function extractStrategyScenes(config: Record<string, unknown>): string[] {
  const scope = config.scope;
  if (!scope || typeof scope !== "object") return [];
  const scenes = (scope as Record<string, unknown>).scenes;
  return Array.isArray(scenes) ? scenes.map(String) : [];
}

export function findStandardsForStrategy(
  standards: GovernanceStandardListItem[],
  strategy: StrategyItem,
): StandardReferenceMatch[] {
  const bundle = strategy.bundle;
  const reviewQueue = extractStrategyReviewQueueKey(strategy.config);
  const strategyScenes = extractStrategyScenes(strategy.config);

  const out: StandardReferenceMatch[] = [];
  for (const s of standards) {
    const reasons: string[] = [];
    if (s.policy_bundle && s.policy_bundle === bundle) {
      reasons.push("策略包一致");
    }
    if (reviewQueue && s.bound_queue_keys?.includes(reviewQueue)) {
      reasons.push(`绑定队列 ${reviewQueue}`);
    }
    const boundScenes = s.bound_scenes ?? [];
    if (boundScenes.length && strategyScenes.length) {
      const overlap = boundScenes.filter((sc) => strategyScenes.includes(sc));
      if (overlap.length) reasons.push(`场景 ${overlap.join("、")}`);
    }
    if (reasons.length) out.push({ standard: s, reasons });
  }
  return out.sort((a, b) => a.standard.title.localeCompare(b.standard.title, "zh"));
}

export function findStandardsForQueue(
  standards: GovernanceStandardListItem[],
  queue: QueueConfig,
): StandardReferenceMatch[] {
  const out: StandardReferenceMatch[] = [];
  for (const s of standards) {
    const reasons: string[] = [];
    if (s.bound_queue_keys?.includes(queue.queue_key)) {
      reasons.push("绑定此队列");
    }
    if (s.policy_bundle && queue.match_policy_bundles.includes(s.policy_bundle)) {
      reasons.push(`策略包 ${s.policy_bundle}`);
    }
    const boundScenes = s.bound_scenes ?? [];
    if (boundScenes.length) {
      const pool = queue.match_scenes.length ? queue.match_scenes : boundScenes;
      const overlap = boundScenes.filter((sc) => pool.includes(sc));
      if (overlap.length) reasons.push(`场景 ${overlap.join("、")}`);
    }
    if (reasons.length) out.push({ standard: s, reasons });
  }
  return out.sort((a, b) => a.standard.title.localeCompare(b.standard.title, "zh"));
}

export function findStandardsForQueueKey(
  standards: GovernanceStandardListItem[],
  queueKey: string,
): StandardReferenceMatch[] {
  const out: StandardReferenceMatch[] = [];
  for (const s of standards) {
    if (s.bound_queue_keys?.includes(queueKey)) {
      out.push({ standard: s, reasons: ["绑定此队列"] });
    }
  }
  return out.sort((a, b) => a.standard.title.localeCompare(b.standard.title, "zh"));
}
