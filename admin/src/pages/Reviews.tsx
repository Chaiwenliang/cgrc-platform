import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { QueueOutcomeBreakdown } from "../components/QueueOutcomeBreakdown";
import { PageShell } from "../components/PageShell";
import { SectionTitle } from "../components/HelpTip";
import {
  api,
  type ReviewItem,
  type ReviewQueueOverviewItem,
  type ReviewQueueTaskList,
} from "../api/client";
import { useAppContext } from "../context";
import { countQueuesByKind } from "../lib/merge-queue-overview";
import { loadReviewQueueOverview } from "../lib/load-queue-overview";
import { ModelHintsPanel } from "../components/ModelHintsPanel";
import { DemoSeedEmptyAction } from "../components/DemoSeedEmptyAction";
import { PAGE_TIPS } from "../lib/governance-intent";
import { ReviewQueueStream } from "../components/review/ReviewQueueStream";
import { reviewQueueHref, reviewQueueStreamHref, reviewTaskHref } from "../lib/review-console";
import { queueLabelFor, SCENE_LABELS } from "../lib/queue-labels";

const STATUS_OPTIONS = [
  { value: "", label: "全部状态" },
  { value: "pending", label: "待认领" },
  { value: "in_progress", label: "进行中" },
  { value: "approved", label: "已通过" },
  { value: "rejected", label: "已驳回" },
];

const TEST_QUEUE_KEY = "review_test_demo";

function todayRange(): { from: string; to: string } {
  const d = new Date();
  const iso = d.toISOString().slice(0, 10);
  return { from: iso, to: iso };
}

function lastDaysRange(days: number): { from: string; to: string } {
  const end = new Date();
  const start = new Date();
  start.setDate(end.getDate() - (days - 1));
  return { from: start.toISOString().slice(0, 10), to: end.toISOString().slice(0, 10) };
}

function formatTime(value?: string) {
  if (!value) return "—";
  return value.slice(0, 19).replace("T", " ");
}

export function ReviewsPage() {
  const { appId, reviewerId, operatorProfile, demoSeedEnabled, apps } = useAppContext();
  const currentApp = useMemo(() => apps.find((a) => a.app_key === appId), [apps, appId]);
  const operatorConsole = currentApp?.integration?.operator_console;
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeQueueKey = searchParams.get("queue") ?? "";
  const queueMode = searchParams.get("mode") ?? "stream";
  const isStreamMode = Boolean(activeQueueKey) && queueMode !== "list";

  const [overview, setOverview] = useState<ReviewQueueOverviewItem[]>([]);
  const [summary, setSummary] = useState({ total_tasks: 0, awaiting: 0, completed: 0 });
  const [queueDetail, setQueueDetail] = useState<ReviewQueueTaskList | null>(null);
  const [tasks, setTasks] = useState<ReviewItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [kindHint, setKindHint] = useState<string | null>(null);
  const [configHint, setConfigHint] = useState<string | null>(null);
  const [statsHint, setStatsHint] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const [createdFrom, setCreatedFrom] = useState("");
  const [createdTo, setCreatedTo] = useState("");
  const [taskStatus, setTaskStatus] = useState("");

  const canSeedReview =
    operatorProfile?.permission_flags.manage_reviews || operatorProfile?.permission_flags.manage_queues;

  const timeQuery = useMemo(
    () => ({
      created_from: createdFrom || undefined,
      created_to: createdTo || undefined,
    }),
    [createdFrom, createdTo],
  );

  const completedBreakdown = useMemo(() => {
    const approved = overview.reduce((s, r) => s + (r.approved ?? 0), 0);
    const rejected = overview.reduce((s, r) => s + (r.rejected ?? 0), 0);
    return [
      { id: "approved", label: "已通过", value: approved, tone: "green" as const },
      { id: "rejected", label: "已驳回", value: rejected, tone: "rose" as const },
    ];
  }, [overview]);

  const loadOverview = useCallback(async () => {
    if (!appId) return;
    setError(null);
    setKindHint(null);
    setConfigHint(null);
    setStatsHint(null);
    try {
      const result = await loadReviewQueueOverview(appId, timeQuery);
      setOverview(result.rows);
      setSummary(result.summary);
      setConfigHint(result.configHint);
      setStatsHint(result.statsHint);
      const kinds = countQueuesByKind(result.allConfigs);
      if (result.rows.length === 0 && kinds.appeal > 0) {
        setKindHint(
          `当前 App 在「队列配置」中有 ${kinds.appeal} 个申诉队列，但没有人审（review）类型队列。新建时请选类型「人审 review」。`,
        );
      } else if (result.rows.length === 0 && result.allConfigs.length > 0) {
        setKindHint(`队列配置共 ${result.allConfigs.length} 条，但没有 review 类型，请检查类型或当前接入 App。`);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, timeQuery]);

  const loadQueueTasks = useCallback(async () => {
    if (!appId || !activeQueueKey) return;
    setError(null);
    try {
      const resp = await api.listReviews(appId, {
        queue_key: activeQueueKey,
        status: taskStatus || undefined,
        ...timeQuery,
        limit: 100,
      }) as ReviewQueueTaskList;
      setQueueDetail(resp);
      setTasks(resp.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, activeQueueKey, taskStatus, timeQuery]);

  useEffect(() => {
    if (activeQueueKey && !isStreamMode) {
      void loadQueueTasks();
    } else if (!activeQueueKey) {
      void loadOverview();
      setQueueDetail(null);
      setTasks([]);
    }
  }, [activeQueueKey, isStreamMode, loadOverview, loadQueueTasks]);

  function openQueue(queueKey: string) {
    setSearchParams({ queue: queueKey, mode: "stream" });
    setTaskStatus("");
  }

  function backToOverview() {
    setSearchParams({});
    setTaskStatus("");
  }

  function openTaskList() {
    if (!activeQueueKey) return;
    setSearchParams({ queue: activeQueueKey, mode: "list" });
  }

  function openTask(reviewId: string) {
    navigate(
      reviewTaskHref(reviewId, {
        queueKey: activeQueueKey || undefined,
        console: operatorConsole,
      }),
    );
  }

  async function claimAndOpen(reviewId: string) {
    setBusyId(reviewId);
    setError(null);
    try {
      await api.claimReview(reviewId, reviewerId);
      openTask(reviewId);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  }

  async function handleSeedReviewQueues() {
    if (!appId) return;
    setError(null);
    try {
      const r = await api.seedDemoReviewQueues(appId);
      alert(r.created > 0 ? `已创建 ${r.created} 个人审测试队列` : "测试队列已存在");
      await loadOverview();
      openQueue(TEST_QUEUE_KEY);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleClaim(id: string) {
    setBusyId(id);
    try {
      await api.claimReview(id, reviewerId);
      await loadQueueTasks();
      await loadOverview();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  }

  async function handleDecide(id: string, decision: "approve" | "reject") {
    setBusyId(id);
    try {
      await api.decideReview(id, reviewerId, decision);
      await loadQueueTasks();
      await loadOverview();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  }

  if (!appId) {
    return <p className="muted">请先选择接入 App。</p>;
  }

  return (
    <PageShell
      title="人审队列"
      tip={PAGE_TIPS.reviews}
      actions={
        <>
          {activeQueueKey ? (
            <button type="button" onClick={backToOverview}>
              ← 返回队列列表
            </button>
          ) : null}
          <button type="button" onClick={() => void (activeQueueKey ? loadQueueTasks() : loadOverview())}>
            刷新
          </button>
        </>
      }
    >

      <div className="panel filters-bar">
        <span className="filters-label">时间范围</span>
        <button type="button" onClick={() => { const r = todayRange(); setCreatedFrom(r.from); setCreatedTo(r.to); }}>
          今天
        </button>
        <button type="button" onClick={() => { const r = lastDaysRange(7); setCreatedFrom(r.from); setCreatedTo(r.to); }}>
          近 7 天
        </button>
        <button type="button" onClick={() => { setCreatedFrom(""); setCreatedTo(""); }}>
          全部
        </button>
        <label>
          起
          <input type="date" value={createdFrom} onChange={(e) => setCreatedFrom(e.target.value)} />
        </label>
        <label>
          止
          <input type="date" value={createdTo} onChange={(e) => setCreatedTo(e.target.value)} />
        </label>
      </div>

      {error ? <div className="alert error">{error}</div> : null}
      {kindHint ? <div className="alert info">{kindHint}</div> : null}
      {configHint ? <div className="alert info">{configHint}</div> : null}
      {statsHint ? <div className="alert info">{statsHint}</div> : null}

      {!activeQueueKey ? (
        <>
          <div className="stat-grid compact queue-overview-stats">
            <div className="stat-card">
              <div className="stat-label">送人审总量</div>
              <div className="stat-value">{summary.total_tasks}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">待审（未完结）</div>
              <div className="stat-value">{summary.awaiting}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">已审完结</div>
              <div className="stat-value">{summary.completed}</div>
            </div>
            <QueueOutcomeBreakdown
              tip="已审完结 = 已通过 + 已驳回。占比为各裁定结果占已完结总量的百分比（受上方时间范围影响）。"
              segments={completedBreakdown}
            />
          </div>

          {overview.length === 0 ? (
            <div className="alert info">
              当前 App（{appId}）下尚未配置人审（review）类型队列。
              <Link to="/queues" className="text-link">
                前往队列配置
              </Link>
              {demoSeedEnabled && canSeedReview ? (
                <DemoSeedEmptyAction onSeed={() => void handleSeedReviewQueues()}>加载演示人审队列</DemoSeedEmptyAction>
              ) : null}
              。
            </div>
          ) : (
            <>
            <p className="muted small" style={{ marginBottom: "0.5rem" }}>
              已配置 <strong>{overview.length}</strong> 个人审队列（与「队列配置」中 review 类型一致）
            </p>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>队列</th>
                    <th>送人审</th>
                    <th>待认领</th>
                    <th>已认领待裁</th>
                    <th>待审合计</th>
                    <th>已通过</th>
                    <th>已驳回</th>
                    <th>已审合计</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {overview.map((row) => (
                    <tr key={row.queue_id} className="row-clickable" onClick={() => openQueue(row.queue_key)}>
                      <td>
                        <strong>{row.display_name}</strong>
                        <div className="muted small mono">{row.queue_key}</div>
                        {!row.enabled ? <span className="badge status-inactive">已停用</span> : null}
                      </td>
                      <td>{row.total}</td>
                      <td>{row.pending}</td>
                      <td>{row.in_progress}</td>
                      <td>
                        <strong>{row.awaiting}</strong>
                      </td>
                      <td>{row.approved}</td>
                      <td>{row.rejected}</td>
                      <td>{row.completed}</td>
                      <td className="actions" onClick={(e) => e.stopPropagation()}>
                        <button type="button" onClick={() => openQueue(row.queue_key)}>
                          进入推流审核
                        </button>
                        <button
                          type="button"
                          className="linkish"
                          onClick={() => {
                            setSearchParams({ queue: row.queue_key, mode: "list" });
                            setTaskStatus("");
                          }}
                        >
                          任务列表
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            </>
          )}
        </>
      ) : isStreamMode ? (
        <ReviewQueueStream
          queueKey={activeQueueKey}
          onExitStream={backToOverview}
          onOpenTaskList={openTaskList}
        />
      ) : (
        <>
          {queueDetail ? (
            <>
              <div className="panel-header-row">
                <SectionTitle
                  title={queueDetail.queue.display_name}
                  tip={`${queueDetail.queue.description ?? queueDetail.queue.queue_key}。本队列共 ${queueDetail.stats.total} 条，待审 ${queueDetail.stats.awaiting}，已审 ${queueDetail.stats.completed}。`}
                  as="h3"
                />
                <div className="review-queue-header-links">
                  <Link to="/queues" className="text-link">
                    队列配置 →
                  </Link>
                  <span className="muted small mono review-queue-path-hint">
                    本队列：{reviewQueueHref(activeQueueKey, operatorConsole)}
                  </span>
                </div>
              </div>
              <p className="muted small review-queue-workspace-hint">
                <Link to={reviewQueueStreamHref(activeQueueKey, operatorConsole)} className="text-link">
                  进入推流审核
                </Link>
                可连续接收本队列送审内容；亦可在此查看任务列表逐条打开。
              </p>

              <div className="toolbar" style={{ marginBottom: "0.75rem" }}>
                <label className="inline-filter">
                  任务状态
                  <select value={taskStatus} onChange={(e) => setTaskStatus(e.target.value)}>
                    {STATUS_OPTIONS.map((s) => (
                      <option key={s.value || "all"} value={s.value}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>创建时间</th>
                      <th>任务 ID</th>
                      <th>内容 ID</th>
                      <th>场景</th>
                      <th>状态</th>
                      <th>命中规则</th>
                      <th>策略包</th>
                      <th>队列</th>
                      <th>认领人</th>
                      <th>操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.length === 0 ? (
                      <tr>
                        <td colSpan={10} className="muted">
                          当前筛选下暂无任务
                        </td>
                      </tr>
                    ) : (
                      tasks.map((item) => {
                        const hasHints = Boolean(item.model_hints?.steps?.length);
                        const expanded = expandedId === item.id;
                        return (
                          <Fragment key={item.id}>
                            <tr className="row-clickable" onClick={() => openTask(item.id)}>
                              <td className="mono">{formatTime(item.created_at)}</td>
                              <td className="mono">{item.id.slice(0, 8)}…</td>
                              <td className="mono" onClick={(e) => e.stopPropagation()}>
                                <Link to={`/content?content_id=${encodeURIComponent(item.content_id)}`} className="text-link">
                                  {item.content_id.slice(0, 8)}…
                                </Link>
                              </td>
                              <td>{queueLabelFor(SCENE_LABELS, item.scene)}</td>
                              <td>
                                <span className={`badge status-${item.status}`}>{item.status}</span>
                              </td>
                              <td>{item.hit_rule_id ?? "—"}</td>
                              <td>{item.policy_bundle ?? "—"}</td>
                              <td className="mono small">{item.queue_key ?? "—"}</td>
                              <td>{item.assignee_id ?? "—"}</td>
                              <td className="actions" onClick={(e) => e.stopPropagation()}>
                                <button type="button" onClick={() => openTask(item.id)}>
                                  打开审核
                                </button>
                                {hasHints ? (
                                  <button type="button" onClick={() => setExpandedId(expanded ? null : item.id)}>
                                    {expanded ? "收起参考" : "模型参考"}
                                  </button>
                                ) : null}
                                {item.status === "pending" ? (
                                  <>
                                    <button type="button" disabled={busyId === item.id} onClick={() => void handleClaim(item.id)}>
                                      认领
                                    </button>
                                    <button type="button" disabled={busyId === item.id} onClick={() => void claimAndOpen(item.id)}>
                                      认领并审核
                                    </button>
                                  </>
                                ) : null}
                                {item.status === "in_progress" && item.assignee_id === reviewerId ? (
                                  <>
                                    <button type="button" disabled={busyId === item.id} onClick={() => void handleDecide(item.id, "approve")}>
                                      通过
                                    </button>
                                    <button type="button" className="danger" disabled={busyId === item.id} onClick={() => void handleDecide(item.id, "reject")}>
                                      驳回
                                    </button>
                                  </>
                                ) : null}
                              </td>
                            </tr>
                            {expanded && hasHints ? (
                              <tr key={`${item.id}-hints`} className="model-hints-row">
                                <td colSpan={10}>
                                  <ModelHintsPanel hints={item.model_hints} />
                                </td>
                              </tr>
                            ) : null}
                          </Fragment>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
              {queueDetail.total > tasks.length ? (
                <p className="muted">显示 {tasks.length} / {queueDetail.total} 条，请缩小时间或状态范围。</p>
              ) : null}
            </>
          ) : (
            <p className="muted">加载队列任务…</p>
          )}
        </>
      )}
    </PageShell>
  );
}
