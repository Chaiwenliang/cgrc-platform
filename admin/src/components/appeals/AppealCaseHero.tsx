import type { AppealItem } from "../../api/client";
import type { AppealContextSnapshot } from "../../lib/appeal-console";
import { appealTypeLabel, fmtAppealTime } from "../../lib/appeal-case-facts";

type Props = {
  item: AppealItem;
  snapshot: AppealContextSnapshot | null;
};

function FactCell({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="review-case-fact">
      <span className="review-case-fact-label">{label}</span>
      <span className={`review-case-fact-value${mono ? " mono" : ""}`}>{value}</span>
    </div>
  );
}

export function AppealCaseHero({ item, snapshot }: Props) {
  const target = snapshot?.target_context;
  const submittedAt = snapshot?.created_at ?? item.created_at;

  return (
    <section className="review-case-hero" aria-label="当前申诉">
      <div className="review-case-hero-head">
        <h2 className="review-case-hero-title">待处理申诉</h2>
        <span className="badge">{appealTypeLabel(item.appeal_type)}</span>
      </div>

      <div className="review-case-facts" aria-label="申诉核心信息">
        <FactCell label="申诉用户" value={item.user_id} mono />
        <FactCell label="提交时间" value={fmtAppealTime(submittedAt)} mono />
        <FactCell label="申诉类型" value={appealTypeLabel(item.appeal_type)} />
        <FactCell label="目标 ID" value={item.target_id} mono />
        {item.policy_bundle ? <FactCell label="策略包" value={item.policy_bundle} mono /> : null}
      </div>

      <div className="review-case-parent-card">
        <div className="review-case-parent-head">
          <span className="review-case-parent-label">用户申诉理由</span>
        </div>
        <p className="review-case-parent-text">{item.reason || "（未填写理由）"}</p>
      </div>

      {target?.kind === "penalty" ? (
        <div className="review-case-parent-card">
          <div className="review-case-parent-head">
            <span className="review-case-parent-label">被申诉的处罚</span>
          </div>
          <dl className="review-case-parent-facts">
            <div>
              <dt>处罚类型</dt>
              <dd>{target.action_label ?? target.action ?? "—"}</dd>
            </div>
            <div>
              <dt>当前状态</dt>
              <dd className="mono">{target.status ?? "—"}</dd>
            </div>
            <div>
              <dt>原因码</dt>
              <dd className="mono">{target.reason_code ?? "—"}</dd>
            </div>
          </dl>
        </div>
      ) : null}

      {target?.kind === "content" ? (
        <div className="review-case-parent-card">
          <div className="review-case-parent-head">
            <span className="review-case-parent-label">被申诉的内容</span>
          </div>
          <dl className="review-case-parent-facts">
            <div>
              <dt>场景</dt>
              <dd>{target.scene ?? "—"}</dd>
            </div>
            <div>
              <dt>原治理结论</dt>
              <dd className="mono">{target.governance_decision ?? "—"}</dd>
            </div>
            <div>
              <dt>可见性</dt>
              <dd className="mono">{target.public_visibility ?? "—"}</dd>
            </div>
          </dl>
          <p className="review-case-parent-text">{target.text_preview ?? "（正文不可用）"}</p>
        </div>
      ) : null}
    </section>
  );
}
