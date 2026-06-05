import { Link } from "react-router-dom";
import { ReviewCaseHero } from "./ReviewCaseHero";
import { ReviewContentPanel } from "./ReviewContentPanel";
import { ReviewDecisionRail } from "./ReviewDecisionRail";
import { ReviewGovernanceContext } from "./ReviewGovernanceContext";
import { ReviewJudgmentBanner } from "./ReviewJudgmentBanner";
import type { ReviewItem } from "../../api/client";
import type { ModelHintStep } from "../ModelHintsPanel";
import type { StandardBasisItem } from "../../lib/review-judgment";
import type { GovernanceResolutionView } from "../../lib/review-judgment";
import type { ReviewContentSnapshot } from "../../lib/review-console";

const STATUS_LABELS: Record<string, string> = {
  pending: "待认领",
  in_progress: "进行中",
  approved: "已通过",
  rejected: "已驳回",
};

function statusLabel(status: string) {
  return STATUS_LABELS[status] ?? status;
}

export type ReviewStreamMeta = {
  queueDisplayName: string;
  awaiting: number;
  onSkip?: () => void;
  skipDisabled?: boolean;
};

type Props = {
  task: ReviewItem;
  snapshot: ReviewContentSnapshot | null;
  resolution: GovernanceResolutionView | null;
  modelSteps: ModelHintStep[];
  standardBasis: StandardBasisItem[];
  reviewerId: string;
  busy: boolean;
  note: string;
  error: string | null;
  stream?: ReviewStreamMeta | null;
  contentLink?: boolean;
  onNoteChange: (v: string) => void;
  onClaim: () => void;
  onApprove: () => void;
  onReject: () => void;
};

export function ReviewWorkspace({
  task,
  snapshot,
  resolution,
  modelSteps,
  standardBasis,
  reviewerId,
  busy,
  note,
  error,
  stream,
  contentLink = true,
  onNoteChange,
  onClaim,
  onApprove,
  onReject,
}: Props) {
  const canClaim = task.status === "pending";
  const canDecide = task.status === "in_progress" && task.assignee_id === reviewerId;
  const isDone = task.status === "approved" || task.status === "rejected";
  const isStream = Boolean(stream);

  const decisionRail = (
    <ReviewDecisionRail
      status={task.status}
      statusLabel={statusLabel(task.status)}
      assigneeId={task.assignee_id}
      reviewerId={reviewerId}
      canClaim={canClaim}
      canDecide={canDecide}
      isDone={isDone}
      busy={busy}
      note={note}
      reviewerNote={task.reviewer_note}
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
            <span className="muted small">推流审核</span>
            <span className="badge">
              待审 <strong>{stream.awaiting}</strong>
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

      {isStream ? (
        <div className="review-stream-stack panel">
          <ReviewCaseHero task={task} snapshot={snapshot} />
          <ReviewGovernanceContext
            task={task}
            snapshot={snapshot}
            resolution={resolution}
            modelSteps={modelSteps}
            standards={standardBasis}
          />
          {decisionRail}
        </div>
      ) : (
        <>
          <ReviewJudgmentBanner
            task={task}
            resolution={resolution}
            snapshot={snapshot}
            modelSteps={modelSteps}
            standards={standardBasis}
          />
          <div className="review-content-and-actions panel">
            <ReviewContentPanel scene={task.scene} snapshot={snapshot} traceContent={null} />
            {decisionRail}
          </div>
        </>
      )}

      {contentLink && !isStream ? (
        <p className="muted small review-workspace-footer-link">
          <Link to={`/content?content_id=${encodeURIComponent(task.content_id)}`} className="text-link">
            查看内容治理链路
          </Link>
          <span className="mono"> · {task.id.slice(0, 8)}…</span>
        </p>
      ) : null}
    </>
  );
}
