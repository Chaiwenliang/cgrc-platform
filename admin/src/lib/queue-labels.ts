/** 队列配置枚举与字段中文映射 */

import { formatBundleNote } from "./strategy-labels";

export const QUEUE_KIND_LABELS: Record<string, string> = {
  review: "人审",
  appeal: "申诉",
};

export const SCENE_LABELS: Record<string, string> = {
  post: "图文发帖",
  comment: "评论",
  ad: "广告图文",
  penalty: "处罚申诉",
  content: "内容申诉",
};

/** 人审队列常用匹配场景 */
export const REVIEW_SCENE_OPTIONS = ["post", "comment", "ad"] as const;

/** 申诉队列常用匹配场景 */
export const APPEAL_SCENE_OPTIONS = ["penalty", "content"] as const;

export const REVIEW_MATCH_STATUS_LABELS: Record<string, string> = {
  pending: "待认领",
  in_progress: "处理中",
  approved: "已通过",
  rejected: "已驳回",
  escalated: "已升级",
};

export const APPEAL_MATCH_STATUS_LABELS: Record<string, string> = {
  pending_human: "待人审",
  unclaimed: "待认领",
  claimed: "已认领",
  resolved: "已结案",
};

export const QUEUE_FIELD_HINTS: Record<string, string> = {
  queue_key: "字段 queue_key：队列唯一标识，仅小写英文与下划线，例如 review_custom。",
  display_name: "字段 display_name：管理台列表与下拉中展示的名称。",
  queue_kind: "字段 queue_kind：review 在人审队列页展示；appeal 在申诉队列页展示。",
  description: "队列说明文字，仅在管理台展示，可选。",
  match_scenes: "字段 match_scenes：匹配内容场景（post/comment/ad 等）；留空表示不限。",
  match_policy_bundles: "字段 match_policy_bundles：匹配策略包；留空表示不限。",
  match_statuses: "字段 match_statuses：匹配任务状态；留空表示不限。",
  priority: "字段 priority：数值越小优先级越高，同任务多队列时优先命中。",
  enabled: "字段 enabled：停用后不再匹配新任务。",
};

export function queueLabelFor(map: Record<string, string>, key: string): string {
  if (!key) return "—";
  return map[key] ?? key;
}

export function formatSceneList(scenes: string[]): string {
  if (!scenes.length) return "不限";
  return scenes.map((s) => queueLabelFor(SCENE_LABELS, s)).join("、");
}

export function formatStatusList(statuses: string[], queueKind: string): string {
  if (!statuses.length) return "不限";
  const map = queueKind === "appeal" ? APPEAL_MATCH_STATUS_LABELS : REVIEW_MATCH_STATUS_LABELS;
  return statuses.map((s) => queueLabelFor(map, s)).join("、");
}

export function formatBundleList(bundles: string[]): string {
  if (!bundles.length) return "不限";
  return bundles.map((b) => formatBundleNote(b)).join("、");
}
