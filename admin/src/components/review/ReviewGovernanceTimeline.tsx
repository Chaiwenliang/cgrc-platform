import { Link } from "react-router-dom";
import type { ContentTraceTimelineItem } from "../../api/client";
import {
  contextualStandardExcerpt,
  standardsForTimelineEvent,
  type StandardBasisItem,
} from "../../lib/review-judgment";
import {
  fmtTimelineTime,
  TIMELINE_KIND_LABEL,
  timelineDetailLines,
} from "../../lib/governance-timeline";

type Props = {
  events: ContentTraceTimelineItem[];
  standards?: StandardBasisItem[];
  hitRule?: string;
  governanceDecision?: string | null;
};

export function ReviewGovernanceTimeline({
  events,
  standards = [],
  hitRule = "",
  governanceDecision,
}: Props) {
  if (!events.length) {
    return <p className="muted small review-governance-timeline-empty">暂无送审链路记录</p>;
  }

  return (
    <div className="review-governance-timeline" aria-label="送审时间线">
      <p className="muted small review-governance-timeline-intro">
        以下内容从提交到进入本队列的处理记录。<strong>策略/机审</strong>是系统自动步骤；<strong>参考标准</strong>是文档依据，供你对照裁定。
      </p>
      <ol className="review-governance-timeline-list">
        {events.map((ev, idx) => {
          const lines = timelineDetailLines(ev);
          const linkedStandards = standardsForTimelineEvent(ev.kind, ev.title, standards);
          const isLast = idx === events.length - 1;
          return (
            <li
              key={`${ev.at ?? "na"}-${ev.kind}-${idx}`}
              className={`review-governance-timeline-item review-governance-timeline-item-${ev.kind}${isLast ? " is-current" : ""}`}
            >
              <div className="review-governance-timeline-rail" aria-hidden />
              <div className="review-governance-timeline-dot" aria-hidden />
              <div className="review-governance-timeline-body">
                <div className="review-governance-timeline-head">
                  <span className={`review-governance-timeline-kind review-governance-timeline-kind-${ev.kind}`}>
                    {TIMELINE_KIND_LABEL[ev.kind] ?? ev.kind}
                  </span>
                  <time className="review-governance-timeline-at mono" dateTime={ev.at ?? undefined}>
                    {fmtTimelineTime(ev.at)}
                  </time>
                </div>
                <div className="review-governance-timeline-title">{ev.title}</div>
                {lines.length ? (
                  <ul className="review-governance-timeline-detail">
                    {lines.map((text) => (
                      <li key={text}>{text}</li>
                    ))}
                  </ul>
                ) : null}
                {linkedStandards.map((std) => (
                  <div key={std.id} className="review-governance-timeline-standard">
                    <div className="review-governance-timeline-standard-head">
                      <span className="review-governance-timeline-standard-label">参考标准</span>
                      <Link to="/standards" className="text-link review-governance-timeline-standard-title">
                        {std.title}
                      </Link>
                      {std.version_label ? <span className="badge">{std.version_label}</span> : null}
                      <span className="muted small mono">{std.standard_key}</span>
                    </div>
                    <p className="review-governance-timeline-standard-reason muted small">{std.match_reason}</p>
                    <blockquote className="review-governance-timeline-standard-excerpt">
                      {contextualStandardExcerpt(std, hitRule, governanceDecision)}
                    </blockquote>
                  </div>
                ))}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
