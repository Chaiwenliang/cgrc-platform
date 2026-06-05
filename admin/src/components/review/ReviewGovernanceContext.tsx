import { Link } from "react-router-dom";
import { CollapsiblePanel } from "../CollapsiblePanel";
import type { ContentTraceTimelineItem, ReviewItem } from "../../api/client";
import type { ModelHintStep } from "../ModelHintsPanel";
import {
  deriveReviewConclusion,
  type GovernanceResolutionView,
  type StandardBasisItem,
} from "../../lib/review-judgment";
import type { ReviewContentSnapshot } from "../../lib/review-console";
import { pickHitDetail } from "../../lib/review-hit-detail";
import { buildReviewerTriggerView, reviewerTimelineSummary } from "../../lib/review-reviewer-copy";
import { ReviewGovernanceTimeline } from "./ReviewGovernanceTimeline";
import { ReviewStandardsBasis } from "./ReviewStandardsBasis";

type Props = {
  task: ReviewItem;
  snapshot: ReviewContentSnapshot | null;
  resolution: GovernanceResolutionView | null;
  modelSteps: ModelHintStep[];
  standards: StandardBasisItem[];
};

export function ReviewGovernanceContext({
  task,
  snapshot,
  resolution,
  modelSteps,
  standards,
}: Props) {
  const conclusion = deriveReviewConclusion(task, resolution, snapshot, modelSteps);
  const hitRule = task.hit_rule_id ?? resolution?.hit_rule_id ?? "";
  const hitDetail = pickHitDetail(snapshot);
  const trigger = buildReviewerTriggerView(
    hitDetail,
    task,
    resolution,
    conclusion,
    snapshot?.governance_decision,
  );

  const timeline = (snapshot?.governance_timeline ?? []) as ContentTraceTimelineItem[];
  const latestKind = timeline.length ? timeline[timeline.length - 1]?.kind : undefined;
  const panelSummary = reviewerTimelineSummary(timeline.length, latestKind);

  const toneClass =
    conclusion.tone === "danger" ? "is-danger" : conclusion.tone === "warn" ? "is-warn" : conclusion.tone === "ok" ? "is-ok" : "";

  return (
    <div className="review-governance-context">
      <section className={`review-why-human ${toneClass}`} aria-label="为什么需要人工审核">
        <h3 className="review-why-human-title">为什么需要人工审核？</h3>
        <p className="review-why-human-headline">{trigger.headline}</p>

        <ol className="review-why-human-steps">
          {trigger.steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>

        {trigger.facts.length ? (
          <dl className="review-governance-chain-dl">
            {trigger.facts.map(({ label, value, mono }) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd className={mono ? "mono" : undefined}>{value}</dd>
              </div>
            ))}
          </dl>
        ) : null}

        {trigger.machineOpinion ? (
          <p className="review-why-human-model muted small">
            <strong>补充说明：</strong>
            {trigger.machineOpinion}
          </p>
        ) : null}
      </section>

      <ReviewStandardsBasis
        standards={standards}
        hitRule={hitRule}
        governanceDecision={snapshot?.governance_decision}
        compact
      />

      <CollapsiblePanel
        title="完整处理过程"
        tip="从提交到进入本队列的各步记录；一般只需看上方摘要与参考标准即可裁定。"
        defaultOpen={false}
        summary={panelSummary}
        className="review-governance-expand panel-inner"
      >
        <ReviewGovernanceTimeline
          events={timeline}
          standards={standards}
          hitRule={hitRule}
          governanceDecision={snapshot?.governance_decision}
        />

        <p className="muted small review-governance-trace-link">
          <Link to={`/content?content_id=${encodeURIComponent(task.content_id)}`} className="text-link">
            打开完整内容治理链路 →
          </Link>
        </p>
      </CollapsiblePanel>
    </div>
  );
}
