import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { QueueOutcomeBreakdown } from "../components/QueueOutcomeBreakdown";
import { AppealReferenceStandards } from "../components/appeals/AppealReferenceStandards";
import { StandardReferencesPanel } from "../components/standards/StandardReferencesPanel";
import { PageShell } from "../components/PageShell";
import { SectionTitle } from "../components/HelpTip";
import {
  api,
  type AppealItem,
  type AppealQueueOverviewItem,
  type AppealQueueTaskList,
  type GovernanceStandardListItem,
  type QueueConfig,
} from "../api/client";
import { countQueuesByKind } from "../lib/merge-queue-overview";
import { loadAppealQueueOverview } from "../lib/load-queue-overview";
import { ModelHintsPanel } from "../components/ModelHintsPanel";
import { DemoSeedEmptyAction } from "../components/DemoSeedEmptyAction";
import { findStandardsForQueue, findStandardsForQueueKey } from "../lib/standard-references";
import { buildStandardBasisItems, matchStandardsForAppeal } from "../lib/review-judgment";
import { useAppContext } from "../context";
import { PAGE_TIPS } from "../lib/governance-intent";
import { AppealQueueStream } from "../components/appeals/AppealQueueStream";
import { appealQueueHref, appealQueueStreamHref } from "../lib/appeal-console";

const STATUS_OPTIONS = [
  { value: "", label: "全部状态" },
  { value: "pending_human", label: "待人工" },
  { value: "approved", label: "已批准" },
  { value: "rejected", label: "已驳回" },
];

const STATUS_LABELS: Record<string, string> = {
  pending_human: "待人工",
  approved: "已批准",
  rejected: "已驳回",
};

const TEST_QUEUE_KEY = "appeal_penalty";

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

function statusLabel(item: AppealItem) {
  if (item.status === "rejected" && item.machine_route === "auto_reject") {
    return "机审驳回";
  }
  return STATUS_LABELS[item.status] ?? item.status;
}

export function AppealsPage() {
  const { appId, reviewerId, operatorProfile, demoSeedEnabled, apps } = useAppContext();
  const currentApp = useMemo(() => apps.find((a) => a.app_key === appId), [apps, appId]);
  const operatorConsole = currentApp?.integration?.operator_console;
  const [searchParams, setSearchParams] = useSearchParams();
  const activeQueueKey = searchParams.get("queue") ?? "";
  const queueMode = searchParams.get("mode") ?? "stream";
  const isStreamMode = Boolean(activeQueueKey) && queueMode !== "list";

  const [overview, setOverview] = useState<AppealQueueOverviewItem[]>([]);
  const [summary, setSummary] = useState({ total_tasks: 0, awaiting: 0, completed: 0 });
  const [queueDetail, setQueueDetail] = useState<AppealQueueTaskList | null>(null);
  const [tasks, setTasks] = useState<AppealItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [kindHint, setKindHint] = useState<string | null>(null);
  const [configHint, setConfigHint] = useState<string | null>(null);
  const [statsHint, setStatsHint] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [standardsCatalog, setStandardsCatalog] = useState<GovernanceStandardListItem[]>([]);
  const [queueConfigs, setQueueConfigs] = useState<QueueConfig[]>([]);

  const [createdFrom, setCreatedFrom] = useState("");
  const [createdTo, setCreatedTo] = useState("");
  const [taskStatus, setTaskStatus] = useState("");

  const canSeedQueues = operatorProfile?.permission_flags.manage_queues;

  const timeQuery = useMemo(
    () => ({
      created_from: createdFrom || undefined,
      created_to: createdTo || undefined,
    }),
    [createdFrom, createdTo],
  );

  const appealStandardRefs = useMemo(() => {
    if (!activeQueueKey) return [];
    const q = queueConfigs.find((c) => c.queue_key === activeQueueKey);
    if (q) return findStandardsForQueue(standardsCatalog, q);
    return findStandardsForQueueKey(standardsCatalog, activeQueueKey);
  }, [activeQueueKey, queueConfigs, standardsCatalog]);

  const completedBreakdown = useMemo(() => {
    const approved = overview.reduce((s, r) => s + (r.approved ?? 0), 0);
    const rejected = overview.reduce((s, r) => s + (r.rejected ?? 0), 0);
    const autoRejected = overview.reduce((s, r) => s + (r.auto_rejected ?? 0), 0);
    return [
      { id: "approved", label: "已批准", value: approved, tone: "green" as const },
      { id: "rejected", label: "人工驳回", value: rejected, tone: "rose" as const },
      { id: "auto_rejected", label: "机审驳回", value: autoRejected, tone: "slate" as const },
    ];
  }, [overview]);

  const loadOverview = useCallback(async () => {
    if (!appId) return;
    setError(null);
    setKindHint(null);
    setConfigHint(null);
    setStatsHint(null);
    try {
      const [result, stdResp, qResp] = await Promise.all([
        loadAppealQueueOverview(appId, timeQuery),
        api.listStandards(appId).catch(() => ({ items: [] as GovernanceStandardListItem[] })),
        api.listQueues(appId, "appeal").catch(() => ({ items: [] as QueueConfig[] })),
      ]);
      setStandardsCatalog(stdResp.items);
      setQueueConfigs(qResp.items);
      setOverview(result.rows);
      setSummary(result.summary);
      setConfigHint(result.configHint);
      setStatsHint(result.statsHint);
      const kinds = countQueuesByKind(result.allConfigs);
      if (result.rows.length === 0 && kinds.review > 0) {
        setKindHint(
          `当前 App 在「队列配置」中有 ${kinds.review} 个人审队列，但没有申诉（appeal）类型队列。新建时请选类型「申诉 appeal」。`,
        );
      } else if (result.rows.length === 0 && result.allConfigs.length > 0) {
        setKindHint(`队列配置共 ${result.allConfigs.length} 条，但没有 appeal 类型，请检查类型或当前接入 App。`);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, timeQuery]);

  const loadQueueTasks = useCallback(async () => {
    if (!appId || !activeQueueKey) return;
    setError(null);
    try {
      const resp = (await api.listAppeals(appId, {
        queue_key: activeQueueKey,
        status: taskStatus || undefined,
        ...timeQuery,
        limit: 100,
      })) as AppealQueueTaskList;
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

  async function handleSeedQueues() {
    if (!appId) return;
    setError(null);
    try {
      const r = await api.seedDemoQueues(appId);
      alert(r.created > 0 ? `已创建 ${r.created} 个申诉测试队列` : "申诉测试队列已存在");
      await loadOverview();
      openQueue(TEST_QUEUE_KEY);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleClaim(id: string) {
    setBusyId(id);
    try {
      await api.claimAppeal(id, reviewerId);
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
      await api.decideAppeal(id, reviewerId, decision);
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
      title="申诉队列"
      tip={PAGE_TIPS.appeals}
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
              <div className="stat-label">申诉总量</div>
              <div className="stat-value">{summary.total_tasks}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">待处理</div>
              <div className="stat-value">{summary.awaiting}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">已审完结</div>
              <div className="stat-value">{summary.completed}</div>
            </div>
            <QueueOutcomeBreakdown
              title="结案结果构成"
              tip="已审完结含人工批准、人工驳回；机审驳回为机审路由结案，单独计入占比（受时间范围影响）。"
              segments={completedBreakdown}
            />
          </div>

          {overview.length === 0 ? (
            <div className="alert info">
              当前 App（{appId}）下尚未配置申诉（appeal）类型队列。
              <Link to="/queues" className="text-link">
                前往队列配置
              </Link>
              {demoSeedEnabled && canSeedQueues ? (
                <DemoSeedEmptyAction onSeed={() => void handleSeedQueues()}>加载演示队列</DemoSeedEmptyAction>
              ) : null}
              。
            </div>
          ) : (
            <>
            <p className="muted small" style={{ marginBottom: "0.5rem" }}>
              已配置 <strong>{overview.length}</strong> 个申诉队列（与「队列配置」中 appeal 类型一致）
            </p>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>队列</th>
                    <th>申诉量</th>
                    <th>待认领</th>
                    <th>已认领待裁</th>
                    <th>待处理合计</th>
                    <th>已批准</th>
                    <th>人工驳回</th>
                    <th>机审驳回</th>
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
                      <td>{row.unclaimed ?? row.pending_human - (row.claimed ?? 0)}</td>
                      <td>{row.claimed ?? row.in_progress ?? 0}</td>
                      <td>
                        <strong>{row.awaiting}</strong>
                      </td>
                      <td>{row.approved}</td>
                      <td>{row.rejected}</td>
                      <td>{row.auto_rejected}</td>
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
        <AppealQueueStream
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
                  tip={`${queueDetail.queue.description ?? queueDetail.queue.queue_key}。本队列共 ${queueDetail.stats.total} 条，待处理 ${queueDetail.stats.awaiting}，已审 ${queueDetail.stats.completed}。`}
                  as="h3"
                />
                <div className="review-queue-header-links">
                  <Link to="/queues" className="text-link">
                    队列配置 →
                  </Link>
                  <span className="muted small mono review-queue-path-hint">
                    本队列：{appealQueueHref(activeQueueKey, operatorConsole)}
                  </span>
                </div>
              </div>
              <p className="muted small review-queue-workspace-hint">
                <Link to={appealQueueStreamHref(activeQueueKey, operatorConsole)} className="text-link">
                  进入推流审核
                </Link>
                可连续接收本队列申诉并按 FIFO 裁定；亦可在此查看任务列表逐条处理。
              </p>

              <div className="toolbar" style={{ marginBottom: "0.75rem" }}>
                <label className="inline-filter">
                  申诉状态
                  <select value={taskStatus} onChange={(e) => setTaskStatus(e.target.value)}>
                    {STATUS_OPTIONS.map((s) => (
                      <option key={s.value || "all"} value={s.value}>
                        {s.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              {appealStandardRefs.length ? (
                <StandardReferencesPanel
                  title="本队列关联治理标准（C 方案）"
                  matches={appealStandardRefs}
                  emptyHint=""
                />
              ) : null}

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>创建时间</th>
                      <th>申诉 ID</th>
                      <th>类型</th>
                      <th>目标</th>
                      <th>用户</th>
                      <th>理由</th>
                      <th>状态</th>
                      <th>机审路由</th>
                      <th>队列</th>
                      <th>认领人</th>
                      <th>操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tasks.length === 0 ? (
                      <tr>
                        <td colSpan={11} className="muted">
                          当前筛选下暂无申诉
                        </td>
                      </tr>
                    ) : (
                      tasks.map((item) => {
                        const hasHints = Boolean(item.model_hints?.steps?.length);
                        const appealStandards = buildStandardBasisItems(
                          matchStandardsForAppeal(standardsCatalog, item, activeQueueKey),
                        );
                        const hasStandards = appealStandards.length > 0;
                        const expandable = hasHints || hasStandards;
                        const expanded = expandedId === item.id;
                        return (
                          <Fragment key={item.id}>
                            <tr>
                              <td className="mono">{formatTime(item.created_at)}</td>
                              <td className="mono">{item.id.slice(0, 8)}…</td>
                              <td>{item.appeal_type}</td>
                              <td className="mono">{item.target_id.slice(0, 8)}…</td>
                              <td>{item.user_id}</td>
                              <td className="reason">{item.reason}</td>
                              <td>
                                <span className={`badge status-${item.status}`}>{statusLabel(item)}</span>
                              </td>
                              <td>{item.machine_route ?? "—"}</td>
                              <td className="mono small">{item.queue_key ?? "—"}</td>
                              <td>{item.assignee_id ?? "—"}</td>
                              <td className="actions">
                                {expandable ? (
                                  <button type="button" onClick={() => setExpandedId(expanded ? null : item.id)}>
                                    {expanded ? "收起详情" : hasStandards && hasHints ? "详情/参考" : hasStandards ? "参考标准" : "模型参考"}
                                  </button>
                                ) : null}
                                {item.status === "pending_human" && !item.assignee_id ? (
                                  <button type="button" disabled={busyId === item.id} onClick={() => void handleClaim(item.id)}>
                                    认领
                                  </button>
                                ) : null}
                                {item.status === "pending_human" && item.assignee_id === reviewerId ? (
                                  <>
                                    <button type="button" disabled={busyId === item.id} onClick={() => void handleDecide(item.id, "approve")}>
                                      批准
                                    </button>
                                    <button type="button" className="danger" disabled={busyId === item.id} onClick={() => void handleDecide(item.id, "reject")}>
                                      驳回
                                    </button>
                                  </>
                                ) : null}
                              </td>
                            </tr>
                            {expanded && expandable ? (
                              <tr className="model-hints-row">
                                <td colSpan={11}>
                                  {hasStandards ? (
                                    <AppealReferenceStandards items={appealStandards} machineRoute={item.machine_route} />
                                  ) : null}
                                  {hasHints ? <ModelHintsPanel hints={item.model_hints} /> : null}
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
