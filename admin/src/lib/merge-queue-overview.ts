import type { AppealQueueOverviewItem, QueueConfig, ReviewQueueOverviewItem } from "../api/client";

export function normalizeQueueKind(kind: string | undefined | null): string {
  return (kind ?? "").trim().toLowerCase();
}

const ZERO_REVIEW_STATS = {
  total: 0,
  pending: 0,
  in_progress: 0,
  awaiting: 0,
  completed: 0,
  approved: 0,
  rejected: 0,
  by_status: {} as Record<string, number>,
};

const ZERO_APPEAL_STATS = {
  total: 0,
  pending_human: 0,
  unclaimed: 0,
  claimed: 0,
  in_progress: 0,
  awaiting: 0,
  completed: 0,
  approved: 0,
  rejected: 0,
  auto_rejected: 0,
  by_status: {} as Record<string, number>,
};

function mergeRows<T extends ReviewQueueOverviewItem | AppealQueueOverviewItem>(
  configs: QueueConfig[],
  statsRows: T[],
  kind: "review" | "appeal",
  zero: typeof ZERO_REVIEW_STATS | typeof ZERO_APPEAL_STATS,
): T[] {
  const configList = configs.filter((q) => normalizeQueueKind(q.queue_kind) === kind);
  const configByKey = new Map(configList.map((q) => [q.queue_key, q]));
  const statsByKey = new Map(statsRows.map((r) => [r.queue_key, r]));
  const keys = new Set([...configByKey.keys(), ...statsByKey.keys()]);

  const merged = [...keys].map((queueKey) => {
    const q = configByKey.get(queueKey);
    const stats = statsByKey.get(queueKey);
    return {
      ...(stats ?? zero),
      queue_id: q?.id ?? stats?.queue_id ?? queueKey,
      queue_key: queueKey,
      display_name: q?.display_name ?? stats?.display_name ?? queueKey,
      description: q?.description ?? stats?.description,
      enabled: q?.enabled ?? stats?.enabled ?? true,
      priority: q?.priority ?? stats?.priority ?? 100,
    } as T;
  });

  merged.sort((a, b) => (a.priority ?? 100) - (b.priority ?? 100) || a.queue_key.localeCompare(b.queue_key));
  return merged;
}

export function mergeReviewQueueOverview(
  configs: QueueConfig[],
  statsRows: ReviewQueueOverviewItem[],
): ReviewQueueOverviewItem[] {
  return mergeRows(configs, statsRows, "review", ZERO_REVIEW_STATS);
}

export function mergeAppealQueueOverview(
  configs: QueueConfig[],
  statsRows: AppealQueueOverviewItem[],
): AppealQueueOverviewItem[] {
  return mergeRows(configs, statsRows, "appeal", ZERO_APPEAL_STATS);
}

export function summarizeReviewQueues(rows: ReviewQueueOverviewItem[]) {
  return {
    total_tasks: rows.reduce((s, r) => s + r.total, 0),
    awaiting: rows.reduce((s, r) => s + r.awaiting, 0),
    completed: rows.reduce((s, r) => s + r.completed, 0),
  };
}

export function summarizeAppealQueues(rows: AppealQueueOverviewItem[]) {
  const awaiting = rows.reduce((s, r) => s + r.awaiting, 0);
  const unclaimed = rows.reduce(
    (s, r) =>
      s +
      (r.unclaimed ??
        Math.max(0, (r.pending_human ?? 0) - (r.claimed ?? r.in_progress ?? 0))),
    0,
  );
  const claimed = rows.reduce((s, r) => s + (r.claimed ?? r.in_progress ?? 0), 0);
  return {
    total_tasks: rows.reduce((s, r) => s + r.total, 0),
    awaiting,
    unclaimed,
    claimed,
    completed: rows.reduce((s, r) => s + r.completed, 0),
  };
}

export function countQueuesByKind(configs: QueueConfig[]) {
  return {
    review: configs.filter((q) => normalizeQueueKind(q.queue_kind) === "review").length,
    appeal: configs.filter((q) => normalizeQueueKind(q.queue_kind) === "appeal").length,
    other: configs.filter((q) => {
      const k = normalizeQueueKind(q.queue_kind);
      return k !== "review" && k !== "appeal";
    }).length,
  };
}
