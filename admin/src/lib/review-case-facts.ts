/** 审核工作台：Case 核心事实格式化 */

import type { ReviewAuthorAssessment, ReviewContentSnapshot } from "./review-console";
import { userTagLabel } from "./user-tag-labels";

export type AuthorProfile = ReviewAuthorAssessment;

const PENALTY_LABELS: Record<string, string> = {
  warn: "警告",
  mute: "禁言",
  post_ban: "禁发帖/评论",
  login_ban: "封号",
  ad_ban: "禁投广告",
  rate_limit: "限流",
  shadow_restrict: "影子限制",
  review_escalate: "升级人审",
  register_block: "禁止注册",
};

export function fmtReviewTime(value?: string | null): string {
  if (!value) return "—";
  return value.slice(0, 19).replace("T", " ");
}

export function pickSubmittedAt(
  snapshot: ReviewContentSnapshot | null,
  taskCreatedAt?: string | null,
): string | null {
  return snapshot?.created_at ?? taskCreatedAt ?? null;
}

export function authorProfile(snapshot: ReviewContentSnapshot | null): AuthorProfile | null {
  if (!snapshot?.author_profile && !snapshot?.author_user_id) return null;
  const raw = (snapshot.author_profile ?? {}) as AuthorProfile;
  const accountProfile = raw.profile ?? raw.metrics ?? {};
  return {
    ...raw,
    user_id: raw.user_id ?? snapshot.author_user_id,
    tags: raw.tags ?? [],
    policy_bundle: raw.policy_bundle ?? null,
    profile: accountProfile,
    metrics: accountProfile,
    content_metrics: raw.content_metrics ?? snapshot.metrics ?? {},
  };
}

export function formatAccountProfileLines(profile: Record<string, unknown> | undefined): string[] {
  if (!profile) return [];
  const lines: string[] = [];
  if (profile.account_age_days != null) lines.push(`注册 ${profile.account_age_days} 天`);
  if (profile.followers != null) lines.push(`粉丝 ${profile.followers}`);
  if (profile.following != null) lines.push(`关注 ${profile.following}`);
  if (profile.violation_count != null) lines.push(`历史违规 ${profile.violation_count} 次`);
  if (profile.recent_report_count != null) lines.push(`近期被举报 ${profile.recent_report_count} 次`);
  if (profile.register_channel != null) lines.push(`注册渠道 ${profile.register_channel}`);
  return lines;
}

export function formatContentMetricLines(metrics: Record<string, unknown> | undefined): string[] {
  if (!metrics) return [];
  const lines: string[] = [];
  if (metrics.likes != null) lines.push(`点赞 ${metrics.likes}`);
  if (metrics.reports != null) lines.push(`举报 ${metrics.reports}`);
  if (metrics.views != null) lines.push(`浏览 ${metrics.views}`);
  return lines;
}

/** @deprecated 使用 formatAccountProfileLines / formatContentMetricLines */
export function formatAuthorMetricLines(metrics: Record<string, unknown> | undefined): string[] {
  return [...formatAccountProfileLines(metrics), ...formatContentMetricLines(metrics)];
}

export function formatAuthorTagLine(tags: string[] | undefined): string | null {
  if (!tags?.length) return null;
  return tags.map(userTagLabel).slice(0, 6).join(" · ");
}

export function riskLevelLabel(level?: string | null): string {
  if (level === "high") return "高风险";
  if (level === "medium") return "需关注";
  return "常规";
}

export function riskLevelClass(level?: string | null): string {
  if (level === "high") return "risk-high";
  if (level === "medium") return "risk-medium";
  return "risk-low";
}

export function parentAuthorRelationLabel(relation?: string | null): string | null {
  if (relation === "same_author") return "评论作者 = 原帖作者（自评/自回复）";
  if (relation === "different_author") return "评论作者 ≠ 原帖作者";
  return null;
}

export function formatPenaltySummary(assessment: AuthorProfile | null): string {
  if (!assessment) return "—";
  const active = assessment.active_penalty_count ?? 0;
  const historical = assessment.historical_penalty_count ?? 0;
  const restrictions = assessment.restrictions;
  if (restrictions?.dominant) {
    const label = PENALTY_LABELS[restrictions.dominant] ?? restrictions.dominant;
    return `生效中：${label}`;
  }
  if (active > 0) return `生效中处罚 ${active} 条`;
  if (historical > 0) return `历史处罚 ${historical} 条（当前无限制）`;
  return "无处罚记录";
}

export function hasAuthorAssessmentData(assessment: AuthorProfile | null): boolean {
  if (!assessment) return false;
  return Boolean(
    assessment.tags?.length ||
      formatAccountProfileLines(assessment.profile).length ||
      formatContentMetricLines(assessment.content_metrics).length ||
      assessment.risk_hints?.length ||
      (assessment.historical_penalty_count ?? 0) > 0,
  );
}
