import { Link } from "react-router-dom";
import type { StandardReferenceMatch } from "../../lib/standard-references";
import { STANDARD_STATUS_LABELS, labelFor } from "../../lib/standard-labels";

type Props = {
  title?: string;
  matches: StandardReferenceMatch[];
  emptyHint?: string;
};

export function StandardReferencesPanel({
  title = "关联治理标准",
  matches,
  emptyHint = "暂无标准通过策略包 / 绑定队列 / 场景引用本配置。可在标准管理 → 系统关联中填写绑定。",
}: Props) {
  return (
    <section className="standards-references-panel">
      <h4 className="standards-references-title">{title}</h4>
      {matches.length === 0 ? (
        <p className="muted small">{emptyHint}</p>
      ) : (
        <ul className="standards-references-list">
          {matches.map(({ standard: s, reasons }) => (
            <li key={s.id}>
              <Link to={`/standards?id=${encodeURIComponent(s.id)}`} className="text-link">
                {s.title}
              </Link>
              <span className="muted small">
                {" "}
                · {s.standard_key} · {labelFor(STANDARD_STATUS_LABELS, s.status)}
              </span>
              <div className="muted small standards-references-reasons">{reasons.join(" · ")}</div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
