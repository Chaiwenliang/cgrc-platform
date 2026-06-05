import { useCallback, useEffect, useMemo, useState } from "react";
import { SectionTitle } from "../HelpTip";
import { ReviewWorkspace } from "./ReviewWorkspace";
import { api, type GovernanceStandardListItem, type ReviewItem } from "../../api/client";
import { useAppContext } from "../../context";
import {
  buildStandardBasisItems,
  collectModelSteps,
  matchStandardsForReview,
  parseGovernanceResolution,
} from "../../lib/review-judgment";
import { reviewWorkspaceTitle, type ReviewContentSnapshot } from "../../lib/review-console";

type Props = {
  queueKey: string;
  onExitStream: () => void;
  onOpenTaskList: () => void;
};

type NextPayload = {
  queue: { queue_key: string; display_name: string; description?: string };
  stats: { awaiting: number; pending: number; in_progress: number };
  task: ReviewItem | null;
  message?: string;
};

export function ReviewQueueStream({ queueKey, onExitStream, onOpenTaskList }: Props) {
  const { appId, reviewerId } = useAppContext();
  const [standards, setStandards] = useState<GovernanceStandardListItem[]>([]);
  const [task, setTask] = useState<ReviewItem | null>(null);
  const [queueMeta, setQueueMeta] = useState<NextPayload["queue"] | null>(null);
  const [awaiting, setAwaiting] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [emptyMessage, setEmptyMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [note, setNote] = useState("");
  const [lastExcludeId, setLastExcludeId] = useState<string | undefined>();

  useEffect(() => {
    if (!appId) return;
    let cancelled = false;
    api
      .listStandards(appId, { status: "active" })
      .then((r) => {
        if (!cancelled) setStandards(r.items);
      })
      .catch(() => {
        if (!cancelled) setStandards([]);
      });
    return () => {
      cancelled = true;
    };
  }, [appId]);

  const pullNext = useCallback(
    async (excludeId?: string) => {
      if (!appId || !queueKey) return;
      setLoading(true);
      setError(null);
      setEmptyMessage(null);
      try {
        const body = (await api.fetchQueueNextReview(appId, queueKey, reviewerId, {
          excludeReviewId: excludeId,
          autoClaim: true,
        })) as NextPayload;
        setQueueMeta(body.queue);
        setAwaiting(body.stats?.awaiting ?? 0);
        if (body.task) {
          setTask(body.task);
          setNote(body.task.reviewer_note ?? "");
          setLastExcludeId(undefined);
        } else {
          setTask(null);
          setEmptyMessage(body.message ?? "当前队列已无待审任务");
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
        setTask(null);
      } finally {
        setLoading(false);
      }
    },
    [appId, queueKey, reviewerId],
  );

  useEffect(() => {
    void pullNext();
  }, [pullNext]);

  const snapshot = (task?.content_snapshot ?? null) as ReviewContentSnapshot | null;
  const resolution = useMemo(
    () => parseGovernanceResolution(snapshot?.governance_resolution),
    [snapshot?.governance_resolution],
  );
  const modelSteps = useMemo(
    () => collectModelSteps(task?.model_hints, snapshot?.model_steps),
    [task?.model_hints, snapshot?.model_steps],
  );
  const standardBasis = useMemo(() => {
    if (!task) return [];
    return buildStandardBasisItems(matchStandardsForReview(standards, task, resolution, snapshot));
  }, [standards, task, resolution, snapshot]);

  async function handleClaim() {
    if (!task) return;
    setBusy(true);
    setError(null);
    try {
      const item = await api.claimReview(task.id, reviewerId);
      setTask(item);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function handleDecide(decision: "approve" | "reject") {
    if (!task) return;
    setBusy(true);
    setError(null);
    const finishedId = task.id;
    try {
      await api.decideReview(task.id, reviewerId, decision, note.trim() || undefined);
      setNote("");
      await pullNext(finishedId);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  function handleSkip() {
    if (!task) return;
    void pullNext(task.id);
  }

  const queueTitle = queueMeta?.display_name ?? queueKey;
  const pageTitle = task ? reviewWorkspaceTitle(task.scene, queueTitle) : `${queueTitle} · 推流审核`;

  if (!appId) {
    return <p className="muted">请先选择接入 App。</p>;
  }

  return (
    <div className="review-queue-stream">
      <div className="page-header review-workspace-page-header">
        <div className="review-workspace-title-row">
          <SectionTitle
            title={pageTitle}
            as="h1"
            tip="进入队列后按 FIFO 推送任务，单屏查看结论、标准依据与正文并完成裁定；完成后自动下一条。"
          />
        </div>
        <div className="toolbar">
          <button type="button" onClick={onExitStream}>
            ← 返回队列列表
          </button>
          <button type="button" onClick={onOpenTaskList}>
            任务列表
          </button>
          <button type="button" disabled={loading || busy} onClick={() => void pullNext(lastExcludeId)}>
            刷新推流
          </button>
        </div>
      </div>

      {loading && !task ? (
        <p className="muted">正在从队列拉取下一条送审内容…</p>
      ) : null}

      {!loading && !task && emptyMessage ? (
        <div className="alert info review-stream-empty">
          {emptyMessage}
          <button type="button" className="linkish" onClick={() => void pullNext()}>
            再试一次
          </button>
        </div>
      ) : null}

      {task ? (
        <ReviewWorkspace
          task={task}
          snapshot={snapshot}
          resolution={resolution}
          modelSteps={modelSteps}
          standardBasis={standardBasis}
          reviewerId={reviewerId}
          busy={busy}
          note={note}
          error={error}
          contentLink
          stream={{
            queueDisplayName: queueTitle,
            awaiting,
            onSkip: handleSkip,
            skipDisabled: busy,
          }}
          onNoteChange={setNote}
          onClaim={() => void handleClaim()}
          onApprove={() => void handleDecide("approve")}
          onReject={() => void handleDecide("reject")}
        />
      ) : null}
    </div>
  );
}
