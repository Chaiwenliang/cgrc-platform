import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ReviewWorkspace } from "../components/review/ReviewWorkspace";
import { SectionTitle } from "../components/HelpTip";
import { api, type GovernanceStandardListItem, type ReviewItem } from "../api/client";
import { useAppContext } from "../context";
import {
  buildStandardBasisItems,
  collectModelSteps,
  matchStandardsForReview,
  parseGovernanceResolution,
} from "../lib/review-judgment";
import {
  reviewQueueStreamHref,
  reviewWorkspaceTitle,
  type ReviewContentSnapshot,
} from "../lib/review-console";
import { queueLabelFor, SCENE_LABELS } from "../lib/queue-labels";

const STATUS_LABELS: Record<string, string> = {
  pending: "待认领",
  in_progress: "进行中",
  approved: "已通过",
  rejected: "已驳回",
};

function statusLabel(status: string) {
  return STATUS_LABELS[status] ?? status;
}

export function ReviewTaskPage() {
  const { reviewId } = useParams<{ reviewId: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { appId, reviewerId, apps } = useAppContext();

  const queueKey = searchParams.get("queue") ?? "";
  const currentApp = useMemo(() => apps.find((a) => a.app_key === appId), [apps, appId]);
  const operatorConsole = currentApp?.integration?.operator_console;

  const [task, setTask] = useState<ReviewItem | null>(null);
  const [standards, setStandards] = useState<GovernanceStandardListItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  const load = useCallback(async () => {
    if (!reviewId || !appId) return;
    setError(null);
    try {
      const item = await api.getReview(reviewId);
      if (item.app_id !== appId) {
        setError("该任务不属于当前接入 App");
        setTask(null);
        return;
      }
      setTask(item);
      setNote(item.reviewer_note ?? "");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setTask(null);
    }
  }, [appId, reviewId]);

  useEffect(() => {
    void load();
  }, [load]);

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

  function backHref() {
    if (queueKey) return reviewQueueStreamHref(queueKey, operatorConsole);
    const base = operatorConsole?.review_path?.trim() || "/reviews";
    return base.startsWith("/") ? base : `/${base}`;
  }

  async function handleClaim() {
    if (!task) return;
    setBusy(true);
    setError(null);
    try {
      await api.claimReview(task.id, reviewerId);
      await load();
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
    try {
      await api.decideReview(task.id, reviewerId, decision, note.trim() || undefined);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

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

  if (!appId) {
    return <p className="muted">请先选择接入 App。</p>;
  }

  if (!reviewId) {
    return <p className="muted">缺少审核任务 ID。</p>;
  }

  const pageTitle = task ? reviewWorkspaceTitle(task.scene, undefined) : "审核工作台";

  return (
    <div className="page review-workspace-page">
      <div className="page-header review-workspace-page-header">
        <div className="review-workspace-title-row">
          <SectionTitle title={pageTitle} as="h1" tip="单条任务查看；队列连续审核请从人审队列进入。" />
          {task ? (
            <div className="review-workspace-chips">
              <span className={`badge status-${task.status}`}>{statusLabel(task.status)}</span>
              <span className="badge">{queueLabelFor(SCENE_LABELS, task.scene)}</span>
            </div>
          ) : null}
        </div>
        <div className="toolbar">
          <button type="button" onClick={() => navigate(backHref())}>
            ← 返回队列
          </button>
          <button type="button" onClick={() => void load()}>
            刷新
          </button>
        </div>
      </div>

      {!task ? (
        <p className="muted">{error ? null : "加载审核任务…"}</p>
      ) : (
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
          onNoteChange={setNote}
          onClaim={() => void handleClaim()}
          onApprove={() => void handleDecide("approve")}
          onReject={() => void handleDecide("reject")}
        />
      )}
    </div>
  );
}
