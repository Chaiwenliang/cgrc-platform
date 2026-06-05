import { Link } from "react-router-dom";
import {
  contextualStandardExcerpt,
  type StandardBasisItem,
} from "../../lib/review-judgment";

type Props = {
  standards: StandardBasisItem[];
  hitRule: string;
  governanceDecision?: string | null;
  /** 推流模式只展示前 2 条，摘录更短 */
  compact?: boolean;
};

export function ReviewStandardsBasis({
  standards,
  hitRule,
  governanceDecision,
  compact = false,
}: Props) {
  const visible = compact ? standards.slice(0, 2) : standards;

  return (
    <section className="review-governance-standards-block" aria-label="裁定参考标准">
      <div className="review-governance-standards-head">
        <h3 className="review-governance-standards-heading">对照什么标准裁定？</h3>
        <p className="muted small review-governance-standards-note">
          以下是文档化的判定依据，供你对照内容决定是否通过。<strong>不是</strong>机审自动结论。
        </p>
      </div>

      {visible.length ? (
        <ul className="review-standard-basis-list">
          {visible.map((item) => (
            <li key={item.id} className="review-standard-basis-item">
              <div className="review-standard-basis-head">
                <Link to={`/standards?id=${encodeURIComponent(item.id)}`} className="text-link review-standard-basis-title">
                  {item.title}
                </Link>
                {item.version_label ? <span className="badge">{item.version_label}</span> : null}
              </div>
              {item.excerpt ? (
                <blockquote className="review-standard-basis-excerpt">
                  {contextualStandardExcerpt(item, hitRule, governanceDecision)}
                </blockquote>
              ) : (
                <p className="muted small">暂无条文摘录，请点击标题查看完整标准。</p>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted small review-standard-basis-empty">
          暂未关联生效标准，请按队列运营规范裁定，或联系管理员在
          <Link to="/standards" className="text-link">
            标准管理
          </Link>
          绑定本队列。
        </p>
      )}

      {compact && standards.length > visible.length ? (
        <p className="muted small">另有 {standards.length - visible.length} 条关联标准，展开「完整处理过程」查看。</p>
      ) : null}
    </section>
  );
}
