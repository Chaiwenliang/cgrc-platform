import type { AppealItem } from "../../api/client";
import type { AppealContextSnapshot } from "../../lib/appeal-console";
import type { StandardBasisItem } from "../../lib/review-judgment";
import { AppealCaseHero } from "./AppealCaseHero";
import { AppealDecisionRail } from "./AppealDecisionRail";
import { AppealGovernanceContext } from "./AppealGovernanceContext";

const STATUS_LABELS: Record<string, string> = {
  pending_human: "待人工",
  approved: "已批准",
  rejected: "已驳回",
};

function statusLabel(status: string, machineRoute?: string | null) {
  if (status === "rejected" && machineRoute === "auto_reject") return "机审驳回";
  return STATUS_LABELS[status] ?? status;
}

export type AppealStreamMeta = {
  queueDisplayName: string;
  awaiting: number;
  onSkip?: () => void;
  skipDisabled?: boolean;
};

type Props = {
  item: AppealItem;
  snapshot: AppealContextSnapshot | null;
  standards: StandardBasisItem[];
  reviewerId: string;
  busy: boolean;
  note: string;
  error: string | null;
  stream?: AppealStreamMeta | null;
  onNoteChange: (v: string) => void;
  onClaim: () => void;
  onApprove: () => void;
  onReject: () => void;
};

export function AppealWorkspace({
  item,
  snapshot,
  standards,
  reviewerId,
  busy,
  note,
  error,
  stream,
  onNoteChange,
  onClaim,
  onApprove,
  onReject,
}: Props) {
  const canClaim = item.status === "pending_human" && !item.assignee_id;
  const canDecide = item.status === "pending_human" && item.assignee_id === reviewerId;
  const isDone = item.status === "approved" || item.status === "rejected";

  const decisionRail = (
    <AppealDecisionRail
      status={item.status}
      statusLabel={statusLabel(item.status, item.machine_route)}
      assigneeId={item.assignee_id}
      reviewerId={reviewerId}
      canClaim={canClaim}
      canDecide={canDecide}
      isDone={isDone}
      busy={busy}
      note={note}
      reviewerNote={item.reviewer_note}
      onNoteChange={onNoteChange}
      onClaim={onClaim}
      onApprove={onApprove}
      onReject={onReject}
      onSkip={stream?.onSkip}
      skipDisabled={stream?.skipDisabled || busy}
    />
  );

  return (
    <>
      {stream ? (
        <div className="review-stream-status panel">
          <div className="review-stream-status-main">
            <strong>{stream.queueDisplayName}</strong>
            <span className="muted small">推流处理</span>
            <span className="badge">
              待处理 <strong>{stream.awaiting}</strong>
            </span>
          </div>
          {stream.onSkip ? (
            <button type="button" disabled={stream.skipDisabled || busy} onClick={stream.onSkip}>
              跳过，下一条
            </button>
          ) : null}
        </div>
      ) : null}

      {error ? <div className="alert error">{error}</div> : null}

      <div className="review-stream-stack panel">
        <AppealCaseHero item={item} snapshot={snapshot} />
        <AppealGovernanceContext item={item} snapshot={snapshot} standards={standards} />
        {decisionRail}
      </div>
    </>
  );
}
