/** Model pre-review / QC hints for human reviewers — CAP-33 */

export type ModelHintStep = {
  slot?: string;
  label?: string;
  recommendation?: string;
  confidence?: number;
  reason?: string;
  mode?: string;
  applied_decision?: string | null;
};

export type ModelHintsPayload = {
  steps?: ModelHintStep[];
};

const REC_LABELS: Record<string, string> = {
  pass: "通过",
  review: "建议人审",
  block: "拦截",
  reject: "驳回",
};

function recLabel(rec?: string) {
  if (!rec) return "—";
  return REC_LABELS[rec] ?? rec;
}

export function ModelHintsPanel({
  hints,
  compact = false,
}: {
  hints?: ModelHintsPayload | null;
  compact?: boolean;
}) {
  const steps = hints?.steps ?? [];
  if (!steps.length) {
    return compact ? null : <p className="muted small">暂无模型参考</p>;
  }

  return (
    <div className={`model-hints-panel${compact ? " is-compact" : ""}`}>
      {!compact ? <div className="model-hints-title">模型参考（预审 / 质检）</div> : null}
      <ul className="model-hints-list">
        {steps.map((step, idx) => (
          <li key={`${step.slot ?? "step"}-${idx}`} className="model-hints-step">
            <div className="model-hints-step-head">
              <strong>{step.label ?? step.slot ?? "模型步骤"}</strong>
              <span className="badge">{recLabel(step.recommendation)}</span>
              {step.confidence != null ? (
                <span className="muted small">置信 {Math.round(step.confidence * 100)}%</span>
              ) : null}
              {step.applied_decision ? (
                <span className="badge status-active">已应用 {step.applied_decision}</span>
              ) : (
                <span className="muted small">仅建议</span>
              )}
            </div>
            {step.reason ? <p className="model-hints-reason">{step.reason}</p> : null}
            {step.mode ? <p className="muted small">来源：{step.mode}</p> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
