import type { AppealItem } from "../../api/client";
import type { AppealContextSnapshot } from "../../lib/appeal-console";
import type { StandardBasisItem } from "../../lib/review-judgment";
import { AppealReferenceStandards } from "./AppealReferenceStandards";
import { buildAppealWhyHumanHeadline, machineRouteLabel } from "../../lib/appeal-case-facts";
import { ModelHintsPanel } from "../ModelHintsPanel";

type Props = {
  item: AppealItem;
  snapshot: AppealContextSnapshot | null;
  standards: StandardBasisItem[];
};

export function AppealGovernanceContext({ item, snapshot, standards }: Props) {
  const trigger = buildAppealWhyHumanHeadline(snapshot, item);
  const routeLabel = machineRouteLabel(item.machine_route);

  return (
    <div className="review-governance-context">
      <section className="review-why-human is-warn" aria-label="为什么需要人工处理">
        <h3 className="review-why-human-title">为什么需要人工处理？</h3>
        <p className="review-why-human-headline">{trigger.headline}</p>
        <ol className="review-why-human-steps">
          {trigger.steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
        <dl className="review-governance-chain-dl">
          <div>
            <dt>机审路由</dt>
            <dd>{routeLabel}</dd>
          </div>
          {item.machine_recommendation ? (
            <div>
              <dt>机审建议</dt>
              <dd className="mono">{item.machine_recommendation}</dd>
            </div>
          ) : null}
          {item.machine_confidence != null ? (
            <div>
              <dt>机审置信度</dt>
              <dd className="mono">{Math.round(item.machine_confidence * 100)}%</dd>
            </div>
          ) : null}
        </dl>
      </section>

      {standards.length ? (
        <AppealReferenceStandards items={standards} machineRoute={item.machine_route} />
      ) : null}

      {item.model_hints?.steps?.length ? (
        <section className="appeal-model-hints-wrap">
          <h4 className="review-case-content-label">模型参考</h4>
          <ModelHintsPanel hints={item.model_hints} />
        </section>
      ) : null}
    </div>
  );
}
