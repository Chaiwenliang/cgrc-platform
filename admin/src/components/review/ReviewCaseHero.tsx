import type { ReviewItem } from "../../api/client";
import type { ReviewContentSnapshot } from "../../lib/review-console";
import { fmtReviewTime, pickSubmittedAt } from "../../lib/review-case-facts";
import { queueLabelFor, SCENE_LABELS } from "../../lib/queue-labels";
import { ReviewAuthorAssessment } from "./ReviewAuthorAssessment";

type Props = {
  task: ReviewItem;
  snapshot: ReviewContentSnapshot | null;
};

function pickText(snapshot: ReviewContentSnapshot | null): string {
  const t = snapshot?.text ?? snapshot?.text_preview;
  return t ? String(t) : "（暂无正文）";
}

export function ReviewCaseHero({ task, snapshot }: Props) {
  const sceneLabel = queueLabelFor(SCENE_LABELS, task.scene);
  const isComment = task.scene === "comment";
  const text = pickText(snapshot);
  const parent = snapshot?.parent_context;
  const submittedAt = pickSubmittedAt(snapshot, task.created_at);
  const authorId = snapshot?.author_profile?.user_id ?? snapshot?.author_user_id ?? "—";

  const caseLabel = isComment ? "待审评论" : task.scene === "post" ? "待审帖子" : `待审${sceneLabel}`;

  return (
    <section className="review-case-hero" aria-label="当前审核内容">
      <div className="review-case-hero-head">
        <h2 className="review-case-hero-title">{caseLabel}</h2>
        <span className="badge">{sceneLabel}</span>
      </div>

      {isComment ? (
        <ReviewAuthorAssessment snapshot={snapshot} taskCreatedAt={task.created_at} />
      ) : (
        <div className="review-case-facts" aria-label="核心信息">
          <div className="review-case-fact">
            <span className="review-case-fact-label">内容作者</span>
            <span className="review-case-fact-value mono">{authorId}</span>
          </div>
          <div className="review-case-fact">
            <span className="review-case-fact-label">发送时间</span>
            <span className="review-case-fact-value mono">{fmtReviewTime(submittedAt)}</span>
          </div>
          {snapshot?.biz_content_id ? (
            <div className="review-case-fact">
              <span className="review-case-fact-label">业务 ID</span>
              <span className="review-case-fact-value mono">{String(snapshot.biz_content_id)}</span>
            </div>
          ) : null}
        </div>
      )}

      {isComment && parent ? (
        <div className="review-case-parent-card">
          <div className="review-case-parent-head">
            <span className="review-case-parent-label">被回复的原帖</span>
          </div>
          <dl className="review-case-parent-facts">
            <div>
              <dt>原帖作者</dt>
              <dd className="mono">{parent.author_user_id ?? "—"}</dd>
            </div>
            <div>
              <dt>原帖时间</dt>
              <dd className="mono">{fmtReviewTime(parent.created_at)}</dd>
            </div>
            <div>
              <dt>原帖类型</dt>
              <dd>{queueLabelFor(SCENE_LABELS, String(parent.scene ?? "post"))}</dd>
            </div>
          </dl>
          <p className="review-case-parent-text">{parent.text_preview ?? "（原帖正文不可用）"}</p>
        </div>
      ) : null}

      <div className="review-case-comment-block">
        {isComment ? (
          <div className="review-case-comment-meta">
            <span className="mono">{authorId}</span>
            <span>·</span>
            <span className="mono">{fmtReviewTime(submittedAt)}</span>
            {snapshot?.biz_content_id ? (
              <>
                <span>·</span>
                <span className="mono">{snapshot.biz_content_id}</span>
              </>
            ) : null}
          </div>
        ) : (
          <div className="review-case-content-label">内容正文</div>
        )}
        <div className={`review-case-hero-body${isComment ? " is-comment" : ""}`}>{text}</div>
      </div>

      {snapshot?.images?.length ? (
        <div className="review-content-images-wrap">
          <div className="review-case-content-label">图片</div>
          <ul className="review-content-images">
            {snapshot.images.map((url) => (
              <li key={url}>
                <a href={url} target="_blank" rel="noreferrer" className="text-link mono">
                  查看图片
                </a>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
