import { SectionTitle } from "../HelpTip";

type Props = {
  status: string;
  statusLabel: string;
  assigneeId?: string | null;
  reviewerId: string;
  canClaim: boolean;
  canDecide: boolean;
  isDone: boolean;
  busy: boolean;
  note: string;
  reviewerNote?: string | null;
  onNoteChange: (v: string) => void;
  onClaim: () => void;
  onApprove: () => void;
  onReject: () => void;
  onSkip?: () => void;
  skipDisabled?: boolean;
};

export function ReviewDecisionRail({
  status,
  statusLabel,
  assigneeId,
  reviewerId,
  canClaim,
  canDecide,
  isDone,
  busy,
  note,
  reviewerNote,
  onNoteChange,
  onClaim,
  onApprove,
  onReject,
  onSkip,
  skipDisabled,
}: Props) {
  return (
    <div className="review-decision-rail">
      <SectionTitle
        title="你的裁定"
        as="h3"
        tip="对照上方内容与参考标准，选择通过或驳回；备注会写入审计记录。"
      />
      {canClaim ? (
        <div className="review-decision-rail-body">
          <p className="muted small">认领后本页即可裁定，无需跳转。</p>
          <div className="review-decision-rail-actions">
            <button type="button" className="primary" disabled={busy} onClick={onClaim}>
              认领并开始审核
            </button>
          </div>
        </div>
      ) : null}

      {canDecide ? (
        <div className="review-decision-rail-body">
          <label className="review-decision-note">
            裁定备注（可选）
            <textarea
              rows={2}
              value={note}
              onChange={(e) => onNoteChange(e.target.value)}
              placeholder="说明通过/驳回理由，可引用上方标准条文…"
            />
          </label>
          <div className="review-decision-rail-actions">
            <button type="button" className="primary" disabled={busy} onClick={onApprove}>
              通过
            </button>
            <button type="button" className="danger" disabled={busy} onClick={onReject}>
              驳回
            </button>
            {onSkip ? (
              <button type="button" disabled={skipDisabled || busy} onClick={onSkip}>
                跳过
              </button>
            ) : null}
          </div>
        </div>
      ) : null}

      {isDone ? (
        <p className="muted small">
          已完结 · {statusLabel}
          {reviewerNote ? ` · 备注：${reviewerNote}` : ""}
        </p>
      ) : null}

      {status === "in_progress" && assigneeId && assigneeId !== reviewerId ? (
        <p className="alert info small">该任务已由 {assigneeId} 认领。</p>
      ) : null}

      {!canClaim && !canDecide && !isDone && status !== "in_progress" ? (
        <p className="muted small">当前状态：{statusLabel}</p>
      ) : null}
    </div>
  );
}
