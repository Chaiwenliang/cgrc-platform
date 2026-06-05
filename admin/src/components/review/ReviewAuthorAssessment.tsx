import type { ReviewContentSnapshot } from "../../lib/review-console";
import {
  authorProfile,
  fmtReviewTime,
  formatAccountProfileLines,
  formatAuthorTagLine,
  formatContentMetricLines,
  formatPenaltySummary,
  hasAuthorAssessmentData,
  parentAuthorRelationLabel,
  pickSubmittedAt,
  riskLevelClass,
  riskLevelLabel,
} from "../../lib/review-case-facts";
import { userTagLabel } from "../../lib/user-tag-labels";

type Props = {
  snapshot: ReviewContentSnapshot | null;
  taskCreatedAt?: string | null;
  compact?: boolean;
};

function AssessmentRow({ label, value, emptyHint }: { label: string; value: string; emptyHint?: string }) {
  const display = value.trim() ? value : emptyHint ?? "—";
  const isEmpty = !value.trim();
  return (
    <div className="review-assessment-row">
      <span className="review-assessment-label">{label}</span>
      <span className={`review-assessment-value${isEmpty ? " is-empty" : ""}`}>{display}</span>
    </div>
  );
}

export function ReviewAuthorAssessment({ snapshot, taskCreatedAt, compact }: Props) {
  const assessment = authorProfile(snapshot);
  const submittedAt = pickSubmittedAt(snapshot, taskCreatedAt);
  const authorId = assessment?.user_id ?? snapshot?.author_user_id ?? "—";
  const accountLines = formatAccountProfileLines(assessment?.profile);
  const contentLines = formatContentMetricLines(assessment?.content_metrics);
  const tagLine = formatAuthorTagLine(assessment?.tags);
  const relation = parentAuthorRelationLabel(assessment?.parent_author_relation);
  const riskHints = assessment?.risk_hints ?? [];
  const hasData = hasAuthorAssessmentData(assessment);

  return (
    <section className="review-author-assessment" aria-label="评论作者评估">
      <div className="review-author-assessment-head">
        <div>
          <h3 className="review-author-assessment-title">评论作者评估</h3>
          <p className="muted small review-author-assessment-sub">
            结合账号画像、标签与处罚记录，辅助判断评论风险；业务需在 submit 时上报 user_profile。
          </p>
        </div>
        <span className={`badge review-risk-badge ${riskLevelClass(assessment?.risk_level)}`}>
          {riskLevelLabel(assessment?.risk_level)}
        </span>
      </div>

      <div className="review-author-assessment-identity">
        <span className="mono">{authorId}</span>
        <span className="review-author-assessment-dot">·</span>
        <span className="mono">{fmtReviewTime(submittedAt)}</span>
        {assessment?.policy_bundle ? (
          <>
            <span className="review-author-assessment-dot">·</span>
            <span>策略包 {assessment.policy_bundle}</span>
          </>
        ) : null}
      </div>

      {assessment?.tags?.length ? (
        <div className="review-author-tag-chips" aria-label="用户标签">
          {assessment.tags.map((tag) => (
            <span key={tag} className="badge review-author-tag">
              {userTagLabel(tag)}
            </span>
          ))}
        </div>
      ) : null}

      <div className={`review-author-assessment-grid${compact ? " is-compact" : ""}`}>
        <AssessmentRow
          label="账号指标"
          value={accountLines.join(" · ")}
          emptyHint="业务未上报（context.user_profile 或 metadata.user_profile）"
        />
        <AssessmentRow
          label="本条内容数据"
          value={contentLines.join(" · ")}
          emptyHint="暂无互动数据"
        />
        <AssessmentRow label="用户标签" value={tagLine ?? ""} emptyHint="暂无标签" />
        <AssessmentRow label="历史处罚" value={formatPenaltySummary(assessment)} />
        {relation ? <AssessmentRow label="与原帖关系" value={relation} /> : null}
      </div>

      {riskHints.length ? (
        <ul className="review-author-risk-hints">
          {riskHints.map((hint) => (
            <li key={hint}>{hint}</li>
          ))}
        </ul>
      ) : !hasData ? (
        <p className="muted small review-author-assessment-empty">
          当前缺少作者评估数据，审核准确性受限。请业务在内容 submit 接口携带账号画像（注册天数、粉丝、违规次数等）并维护用户标签。
        </p>
      ) : null}
    </section>
  );
}
