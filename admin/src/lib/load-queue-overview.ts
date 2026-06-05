import { api, type AppealQueueOverviewItem, type QueueConfig, type ReviewQueueOverviewItem } from "../api/client";
import {
  mergeAppealQueueOverview,
  mergeReviewQueueOverview,
  summarizeAppealQueues,
  summarizeReviewQueues,
} from "./merge-queue-overview";

export type QueueOverviewSummary = {
  total_tasks: number;
  awaiting: number;
  completed: number;
  unclaimed?: number;
  claimed?: number;
};

export type QueueOverviewLoadResult<T> = {
  rows: T[];
  summary: QueueOverviewSummary;
  configHint: string | null;
  statsHint: string | null;
  configCount: number;
  allConfigs: QueueConfig[];
};

const CONFIG_HINT =
  "未能读取「队列配置」列表（权限或网络），下方仅展示有任务统计的队列。完整列表请打开「队列配置」页核对。";
const STATS_HINT = "未能加载队列任务统计，仍展示已配置的队列（任务数可能为 0）。";

export async function loadReviewQueueOverview(
  appId: string,
  timeQuery: { created_from?: string; created_to?: string },
): Promise<QueueOverviewLoadResult<ReviewQueueOverviewItem>> {
  let allConfigs: QueueConfig[] = [];
  let configItems: QueueConfig[] = [];
  let configHint: string | null = null;
  try {
    const resp = await api.listQueues(appId);
    allConfigs = resp.items;
    configItems = resp.items;
  } catch {
    configHint = CONFIG_HINT;
  }
  if (allConfigs.length) {
    try {
      const resp = await api.listQueues(appId, "review");
      configItems = resp.items;
    } catch {
      configItems = allConfigs;
    }
  }

  let statsItems: ReviewQueueOverviewItem[] = [];
  let statsHint: string | null = null;
  try {
    const resp = await api.reviewQueuesOverview(appId, timeQuery);
    statsItems = resp.items;
  } catch {
    statsHint = STATS_HINT;
  }

  const rows = mergeReviewQueueOverview(configItems, statsItems);
  return {
    rows,
    summary: summarizeReviewQueues(rows),
    configHint,
    statsHint,
    configCount: configItems.length,
    allConfigs,
  };
}

export async function loadAppealQueueOverview(
  appId: string,
  timeQuery: { created_from?: string; created_to?: string },
): Promise<QueueOverviewLoadResult<AppealQueueOverviewItem>> {
  let allConfigs: QueueConfig[] = [];
  let configItems: QueueConfig[] = [];
  let configHint: string | null = null;
  try {
    const resp = await api.listQueues(appId);
    allConfigs = resp.items;
    configItems = resp.items;
  } catch {
    configHint = CONFIG_HINT;
  }
  if (allConfigs.length) {
    try {
      const resp = await api.listQueues(appId, "appeal");
      configItems = resp.items;
    } catch {
      configItems = allConfigs;
    }
  }

  let statsItems: AppealQueueOverviewItem[] = [];
  let statsHint: string | null = null;
  try {
    const resp = await api.appealQueuesOverview(appId, timeQuery);
    statsItems = resp.items;
  } catch {
    statsHint = STATS_HINT;
  }

  const rows = mergeAppealQueueOverview(configItems, statsItems);
  return {
    rows,
    summary: summarizeAppealQueues(rows),
    configHint,
    statsHint,
    configCount: configItems.length,
    allConfigs,
  };
}
