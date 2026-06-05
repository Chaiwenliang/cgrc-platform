import { Link } from "react-router-dom";
import { GOVERNANCE_INTENT_SUMMARY } from "../../lib/governance-intent";
import { STANDARD_LINKAGE_PIPELINE } from "../../lib/standard-templates";

type Props = {
  /** 板块专属说明步骤，不传则用默认 pipeline */
  steps?: string[];
  compact?: boolean;
  policyBundleHint?: string;
};

export function StandardConfigGuide({ steps, compact, policyBundleHint }: Props) {
  const items = steps?.length
    ? steps.map((detail, idx) => ({
        id: String(idx),
        label: STANDARD_LINKAGE_PIPELINE[idx]?.label ?? `步骤 ${idx + 1}`,
        detail,
      }))
    : STANDARD_LINKAGE_PIPELINE.map((p) => ({ id: p.id, label: p.label, detail: p.detail }));

  return (
    <div className={`standards-config-guide${compact ? " is-compact" : ""}`}>
      <p className="standards-config-guide-title">标准在治理链路中的位置</p>
      <p className="muted small standards-config-guide-note">
        {GOVERNANCE_INTENT_SUMMARY} 创建后请在详情「责任与设置」填写{" "}
        <code className="standards-inline-code">policy_bundle</code> 以便与策略互链。
      </p>
      <ol className="standards-config-guide-steps">
        {items.map((item, idx) => (
          <li key={item.id}>
            <span className="standards-config-guide-num">{idx + 1}</span>
            <span>
              <strong>{item.label}</strong>
              <span className="muted small"> — {item.detail}</span>
            </span>
          </li>
        ))}
      </ol>
      {policyBundleHint ? (
        <p className="muted small">
          策略包建议：<code className="standards-inline-code">{policyBundleHint}</code>
          {" · "}
          <Link to="/strategies" className="text-link">
            策略管理
          </Link>
          {" · "}
          <Link to="/queues" className="text-link">
            队列配置
          </Link>
          {" · "}
          <Link to="/reviews" className="text-link">
            人审队列
          </Link>
        </p>
      ) : null}
    </div>
  );
}
