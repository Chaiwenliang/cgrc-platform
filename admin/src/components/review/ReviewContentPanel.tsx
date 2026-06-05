import { Link } from "react-router-dom";
import { SectionTitle } from "../HelpTip";
import type { ReviewContentSnapshot } from "../../lib/review-console";
import { queueLabelFor, SCENE_LABELS } from "../../lib/queue-labels";

type Props = {
  scene: string;
  snapshot: ReviewContentSnapshot | null;
  traceContent?: Record<string, unknown> | null;
};

function pickText(snapshot: ReviewContentSnapshot | null, traceContent?: Record<string, unknown> | null): string {
  const fromSnap = snapshot?.text ?? snapshot?.text_preview;
  if (fromSnap) return String(fromSnap);
  const fromTrace = traceContent?.text ?? traceContent?.text_preview;
  if (fromTrace) return String(fromTrace);
  return "（暂无正文，请确认业务 submit 已携带 content.text）";
}

export function ReviewContentPanel({ scene, snapshot, traceContent }: Props) {
  const sceneLabel = queueLabelFor(SCENE_LABELS, scene);
  const isComment = scene === "comment";
  const text = pickText(snapshot, traceContent);
  const images = snapshot?.images?.length ? snapshot.images : [];
  const parent = snapshot?.parent_context;
  const metadata = snapshot?.metadata ?? {};

  const contentTitle = isComment ? "待审评论" : scene === "post" ? "待审帖子" : `待审内容（${sceneLabel}）`;
  const tip = isComment
    ? "评论场景建议在 content.metadata 中携带 parent_biz_content_id / parent_scene，便于展示所属帖子。"
    : "来自内容提交的文本；完整 payload 可在内容明细查看。";

  return (
    <section className="panel review-content-card">
      <SectionTitle title={contentTitle} as="h3" tip={tip} />
      {isComment && parent ? (
        <div className="review-parent-context">
          <div className="review-parent-context-label">所属内容</div>
          <div className="review-parent-context-body">
            <span className="badge">{queueLabelFor(SCENE_LABELS, String(parent.scene ?? "post"))}</span>
            <span className="review-parent-context-text">{parent.text_preview ?? "—"}</span>
          </div>
          {parent.content_id ? (
            <Link
              to={`/content?content_id=${encodeURIComponent(String(parent.content_id))}`}
              className="text-link small"
            >
              查看父内容链路 →
            </Link>
          ) : null}
        </div>
      ) : null}
      {isComment && !parent && (metadata.parent_biz_content_id || metadata.target_biz_content_id) ? (
        <p className="muted small review-parent-missing">
          已记录父内容业务 ID（{String(metadata.parent_biz_content_id ?? metadata.target_biz_content_id)}），
          但未在中台找到对应内容，请确认父内容已 submit 且 parent_scene 正确。
        </p>
      ) : null}
      <div className={`review-content-text${isComment ? " is-comment" : ""}`}>{text}</div>
      {images.length > 0 ? (
        <ul className="review-content-images muted small">
          {images.map((url) => (
            <li key={url} className="mono">
              {url}
            </li>
          ))}
        </ul>
      ) : null}
      <dl className="review-content-meta review-content-meta-compact">
        <div>
          <dt>作者</dt>
          <dd className="mono">{String(snapshot?.author_user_id ?? traceContent?.author_user_id ?? "—")}</dd>
        </div>
        <div>
          <dt>业务 ID</dt>
          <dd className="mono">{String(snapshot?.biz_content_id ?? traceContent?.biz_content_id ?? "—")}</dd>
        </div>
      </dl>
    </section>
  );
}
