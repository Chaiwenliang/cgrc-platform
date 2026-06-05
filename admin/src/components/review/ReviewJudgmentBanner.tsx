import { Link } from "react-router-dom";
import type { ReviewItem } from "../../api/client";
import type { ModelHintStep } from "../ModelHintsPanel";
import {
  deriveReviewConclusion,
  type GovernanceResolutionView,
  type ReviewConclusionView,
  type StandardBasisItem,
} from "../../lib/review-judgment";
import type { ReviewContentSnapshot } from "../../lib/review-console";
import { pickHitDetail } from "../../lib/review-hit-detail";
import { buildReviewerTriggerView } from "../../lib/review-reviewer-copy";
import { ReviewStandardsBasis } from "./ReviewStandardsBasis";

type Props = {
  task: ReviewItem;
  resolution: GovernanceResolutionView | null;
  snapshot: ReviewContentSnapshot | null;
  modelSteps: ModelHintStep[];
  standards: StandardBasisItem[];
};

function toneClass(tone: ReviewConclusionView["tone"]) {
  if (tone === "danger") return "is-danger";
  if (tone === "warn") return "is-warn";
  if (tone === "ok") return "is-ok";
  return "";
}

export function ReviewJudgmentBanner({ task, resolution, snapshot, modelSteps, standards }: Props) {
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

  return (
    <section className="review-verdict-strip panel" aria-label="审核依据">
      <div className={`review-verdict-conclusion ${toneClass(conclusion.tone)}`}>
        <div className="review-verdict-conclusion-label">机审 / AI 意见</div>
        <p className="review-verdict-headline">{trigger.headline}</p>
        {trigger.machineOpinion ? <p className="review-verdict-detail">{trigger.machineOpinion}</p> : null}
        {trigger.facts.length ? (
          <dl className="review-governance-chain-dl review-verdict-facts">
            {trigger.facts.map(({ label, value, mono }) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd className={mono ? "mono" : undefined}>{value}</dd>
              </div>
            ))}
          </dl>
        ) : null}
      </div>

      <ReviewStandardsBasis
        standards={standards}
        hitRule={hitRule}
        governanceDecision={snapshot?.governance_decision}
      />

      <p className="muted small review-verdict-footer-link">
        <Link to={`/content?content_id=${encodeURIComponent(task.content_id)}`} className="text-link">
          查看完整治理链路
        </Link>
      </p>
    </section>
  );
}
