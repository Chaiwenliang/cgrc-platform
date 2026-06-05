import { LabelWithTip } from "./HelpTip";

export type OutcomeSegment = {
  id: string;
  label: string;
  value: number;
  tone: "green" | "rose" | "amber" | "violet" | "slate";
};

function pct(value: number, total: number) {
  if (total <= 0) return 0;
  return Math.round((value / total) * 1000) / 10;
}

export function QueueOutcomeBreakdown({
  title = "已审完结构成",
  tip = "占当前筛选时间范围内、各队列已完结任务（approve / reject 等）的条数占比。",
  segments,
}: {
  title?: string;
  tip?: string;
  segments: OutcomeSegment[];
}) {
  const total = segments.reduce((s, x) => s + x.value, 0);
  const visible = segments.filter((s) => s.value > 0);

  return (
    <div className="stat-card queue-outcome-card">
      <div className="stat-label">
        <LabelWithTip tip={tip}>{title}</LabelWithTip>
      </div>
      {total <= 0 ? (
        <p className="queue-outcome-empty muted small">暂无已完结任务，占比将在有裁定结果后展示。</p>
      ) : (
        <>
          <div className="queue-outcome-stack" aria-hidden>
            {segments.map((seg) => (
              <span
                key={seg.id}
                className={`queue-outcome-seg queue-outcome-seg--${seg.tone}`}
                style={{ width: `${pct(seg.value, total)}%` }}
                title={`${seg.label} ${seg.value}（${pct(seg.value, total)}%）`}
              />
            ))}
          </div>
          <ul className="queue-outcome-legend">
            {segments.map((seg) => (
              <li key={seg.id}>
                <span className={`queue-outcome-dot queue-outcome-dot--${seg.tone}`} aria-hidden />
                <span className="queue-outcome-legend-label">{seg.label}</span>
                <span className="queue-outcome-legend-metrics">
                  <strong>{seg.value}</strong>
                  <em>{pct(seg.value, total)}%</em>
                </span>
              </li>
            ))}
          </ul>
          {visible.length === 1 ? (
            <p className="queue-outcome-footnote muted small">当前仅一种完结结果。</p>
          ) : null}
        </>
      )}
    </div>
  );
}
