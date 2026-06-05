import { Link } from "react-router-dom";
import { contextualStandardExcerpt, type StandardBasisItem } from "../../lib/review-judgment";

type Props = {
  items: StandardBasisItem[];
  machineRoute?: string | null;
};

export function AppealReferenceStandards({ items, machineRoute }: Props) {
  if (!items.length) return null;

  return (
    <section className="appeal-reference-standards">
      <h4 className="appeal-reference-standards-title">参考标准</h4>
      <p className="muted small">
        标准不是机审命中项；根据申诉队列与类型关联文档，供裁定时对照
      </p>
      <ul className="review-standard-basis-list">
        {items.map((item) => (
          <li key={item.id} className="review-standard-basis-item">
            <div className="review-standard-basis-head">
              <span className="badge">申诉队列环节</span>
              <Link to={`/standards?id=${encodeURIComponent(item.id)}`} className="text-link review-standard-basis-title">
                {item.title}
              </Link>
              <span className="muted small mono">{item.standard_key}</span>
              {item.version_label ? <span className="badge">{item.version_label}</span> : null}
            </div>
            <p className="muted small review-standard-match-reason">{item.match_reason}</p>
            {item.excerpt ? (
              <blockquote className="review-standard-basis-excerpt">
                {contextualStandardExcerpt(item, "", machineRoute)}
              </blockquote>
            ) : (
              <p className="muted small">暂无条文摘录，请在标准管理中补充规则正文。</p>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
