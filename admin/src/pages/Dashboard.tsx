import { Link } from "react-router-dom";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { LabelWithTip, SectionTitle } from "../components/HelpTip";
import { PageShell } from "../components/PageShell";
import { SectionPanel } from "../components/SectionPanel";
import { CollapsiblePanel } from "../components/CollapsiblePanel";
import {
  api,
  type AppealQueueOverviewItem,
  type AuditLogItem,
  type BreakdownBlock,
  type DashboardSummary,
  type ReviewQueueOverviewItem,
  type StrategyImpactItem,
} from "../api/client";
import { useAppContext } from "../context";
import { loadAppealQueueOverview, loadReviewQueueOverview } from "../lib/load-queue-overview";
import {
  APPEAL_STATUS_LABELS,
  EXPOSURE_TIER_LABELS,
  GOVERNANCE_DECISION_LABELS,
  GOVERNANCE_STATUS_LABELS,
  PUBLIC_VISIBILITY_LABELS,
  REVIEW_STATUS_LABELS,
  labelFor,
} from "../lib/governance-labels";
import { formatBundleNote } from "../lib/strategy-labels";

const TIPS = {
  page: "指标按模块分组展示。词库 = 独立 list_key 配置；词条 = 各词库内 words 合计。悬停各模块标题可查看口径说明。",
  content: "已接入内容的治理结果、可见性与曝光分布。分布图占比为占当前 App 内容总量的百分比。",
  reviewAppeal:
    "人审：待认领 + 已认领待裁 = 待处理。申诉：机审路由后，待人工与已认领待裁口径与人审一致；部分申诉可由机审直接驳回（不计入待处理）。",
  wordlist: "策略与词库配置概览。词库主数字为 list_key 总数；悬停卡片标题查看启用数、词条合计等明细。",
  activeStrategy: "当前 App 下 status=active 且已启用的策略数。悬停查看配置总量。",
  wordlistCard: "词库（list_key）总数。悬停查看启用词库数、词条合计及策略引用数。",
  strategyImpact: "按内容命中规则聚合各策略的影响，便于对照上方「治理决策」分布。",
  roadmap:
    "CAP-27 机审与看板相关能力交付进度。部分能力已接入链路但默认离线，需在「模型配置」启用 LLM 后才会走真实模型调用。",
  audit: "人审认领/裁定、申诉处理等操作写入审计日志。",
};

type CapabilityStatus = "done" | "partial" | "planned";

const CAP27_CAPABILITY_ITEMS: Array<{
  status: CapabilityStatus;
  title: string;
  detail: string;
  link?: string;
  linkLabel?: string;
}> = [
  {
    status: "done",
    title: "业务看板指标分区与口径",
    detail: "内容 / 人审申诉 / 策略词库分区展示，中文枚举与待处理口径已统一。",
  },
  {
    status: "done",
    title: "申诉机审路由（App 级）",
    detail: "App 接入页可配置关键词、置信度阈值与自动驳回规则。",
    link: "/apps",
    linkLabel: "App 接入",
  },
  {
    status: "partial",
    title: "内容模型预审 · 质检",
    detail: "治理链路已接入；未配置 LLM 时走离线标记。策略可设 inherit / enforce。",
    link: "/models",
    linkLabel: "模型配置",
  },
  {
    status: "partial",
    title: "申诉模型预审 · 质检",
    detail: "申诉流水线已预留槽位；与机审路由配合，真实 LLM 需模型配置启用。",
    link: "/models",
    linkLabel: "模型配置",
  },
  {
    status: "planned",
    title: "业务看板机审 / 人工 / 结案分层统计",
    detail: "按处置阶段拆分统计与趋势图，尚未开发。",
  },
];

const CAPABILITY_STATUS_LABELS: Record<CapabilityStatus, string> = {
  done: "已上线",
  partial: "部分可用",
  planned: "规划中",
};

function CapabilityProgressPanel() {
  const doneCount = CAP27_CAPABILITY_ITEMS.filter((i) => i.status === "done").length;
  const partialCount = CAP27_CAPABILITY_ITEMS.filter((i) => i.status === "partial").length;
  const plannedCount = CAP27_CAPABILITY_ITEMS.filter((i) => i.status === "planned").length;
  const summary = `已上线 ${doneCount} · 部分可用 ${partialCount} · 规划中 ${plannedCount}`;

  return (
    <CollapsiblePanel
      title="CAP-27 能力进度"
      tip={TIPS.roadmap}
      as="h3"
      defaultOpen={false}
      summary={summary}
      className="roadmap-panel-v2"
    >
      <p className="muted small capability-progress-summary">
        {summary}
        <span className="capability-progress-note">（部分可用 = 链路/配置已通，生产 LLM 待接入）</span>
      </p>
      <ul className="capability-progress-list">
        {CAP27_CAPABILITY_ITEMS.map((item) => (
          <li key={item.title} className={`capability-progress-item capability-progress-item--${item.status}`}>
            <span className={`capability-status capability-status--${item.status}`}>
              {CAPABILITY_STATUS_LABELS[item.status]}
            </span>
            <div className="capability-progress-body">
              <strong className="capability-progress-title">{item.title}</strong>
              <p className="muted small capability-progress-detail">{item.detail}</p>
              {item.link ? (
                <Link to={item.link} className="text-link small">
                  {item.linkLabel ?? "前往配置"} →
                </Link>
              ) : null}
            </div>
          </li>
        ))}
      </ul>
    </CollapsiblePanel>
  );
}

function StatCard({
  label,
  value,
  hint,
  tip,
  to,
  accent,
}: {
  label: string;
  value: number | string;
  hint?: string;
  tip?: string;
  to?: string;
  accent?: "blue" | "amber" | "violet" | "slate" | "rose";
}) {
  const inner = (
    <>
      <div className="stat-card-top">
        <span className="stat-label">
          <LabelWithTip tip={tip}>{label}</LabelWithTip>
        </span>
        {to ? <span className="stat-go">明细</span> : null}
      </div>
      <div className="stat-value">{value}</div>
      {hint ? <div className="stat-hint">{hint}</div> : null}
    </>
  );
  const cls = `stat-card stat-card-v2${accent ? ` stat-card--${accent}` : ""}${to ? " stat-card-link" : ""}`;
  if (to) {
    return (
      <Link to={to} className={cls}>
        {inner}
      </Link>
    );
  }
  return <div className={cls}>{inner}</div>;
}

function Breakdown({
  title,
  tip,
  block,
  labelMap,
  filterKey,
  linkPrefix,
  valueSuffix = "",
}: {
  title: string;
  tip?: string;
  block: BreakdownBlock;
  labelMap?: Record<string, string>;
  filterKey?: string;
  linkPrefix?: string;
  valueSuffix?: string;
}) {
  const entries = Object.entries(block.counts ?? {}).sort((a, b) => b[1] - a[1]);
  if (!entries.length) return null;
  const max = Math.max(...entries.map(([, v]) => v), 1);
  const denom = block.total > 0 ? block.total : entries.reduce((s, [, v]) => s + v, 0);

  return (
    <div className="panel breakdown-panel-v2">
      <SectionTitle title={title} tip={tip} as="h3" className="breakdown-title" />
      <ul className="breakdown-v2">
        {entries.map(([k, v]) => {
          const pct = block.percentages?.[k] ?? (denom > 0 ? Math.round((v / denom) * 1000) / 10 : 0);
          const barPct = Math.round((v / max) * 100);
          const label = labelFor(labelMap ?? {}, k);
          const labelNode = filterKey ? (
            <Link to={`/content?${filterKey}=${encodeURIComponent(k)}`} className="breakdown-link">
              {label}
            </Link>
          ) : linkPrefix ? (
            <Link to={linkPrefix} className="breakdown-link">
              {label}
            </Link>
          ) : (
            <span>{label}</span>
          );
          return (
            <li key={k}>
              <div className="breakdown-v2-head">
                <span className="breakdown-v2-label">{labelNode}</span>
                <span className="breakdown-v2-metrics">
                  <strong>
                    {v}
                    {valueSuffix}
                  </strong>
                  <em>{pct}%</em>
                </span>
              </div>
              <div className="breakdown-v2-bar" aria-hidden>
                <span className="breakdown-v2-fill" style={{ width: `${barPct}%` }} />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function normalizeAppealStats(appeals: DashboardSummary["appeals"]) {
  const pendingHuman = appeals.pending_human ?? 0;
  const claimed = appeals.claimed ?? 0;
  const unclaimed = appeals.unclaimed ?? Math.max(0, pendingHuman - claimed);
  const awaiting =
    appeals.awaiting_human ?? appeals.awaiting ?? pendingHuman;
  return {
    awaiting,
    unclaimed,
    claimed,
    machineRejected: appeals.machine_rejected ?? 0,
    humanCompleted: appeals.human_completed ?? 0,
    total: appeals.total ?? 0,
  };
}

function DashboardQueuePanel({
  title,
  tip,
  to,
  rows,
}: {
  title: string;
  tip?: string;
  to: string;
  rows: ReviewQueueOverviewItem[] | AppealQueueOverviewItem[];
}) {
  if (!rows.length) {
    return (
      <div className="dashboard-queue-panel">
        <SectionTitle title={title} tip={tip} as="h3" className="breakdown-title" />
        <p className="muted small">
          暂无队列。
          <Link to="/queues" className="text-link">
            前往队列配置
          </Link>
        </p>
      </div>
    );
  }
  return (
    <div className="dashboard-queue-panel">
      <div className="dashboard-queue-panel-head">
        <SectionTitle title={title} tip={tip} as="h3" className="breakdown-title" />
        <Link to={to} className="text-link small">
          全部 {rows.length} 个 →
        </Link>
      </div>
      <ul className="dashboard-queue-list">
        {rows.map((row) => (
          <li key={row.queue_key}>
            <Link to={`${to}?queue=${encodeURIComponent(row.queue_key)}`} className="dashboard-queue-name">
              {row.display_name}
              {!row.enabled ? <span className="badge status-inactive">停</span> : null}
            </Link>
            <span className="dashboard-queue-metrics muted small">
              待处理 <strong>{row.awaiting}</strong>
              <span className="dashboard-queue-sep">·</span>
              合计 {row.total}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function DashboardBlock({
  variant,
  title,
  tip,
  children,
}: {
  variant: "content" | "ops" | "config" | "neutral";
  title: string;
  tip?: string;
  children: ReactNode;
}) {
  return (
    <SectionPanel variant={variant} title={title} tip={tip}>
      {children}
    </SectionPanel>
  );
}

export function DashboardPage() {
  const { appId } = useAppContext();
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [activity, setActivity] = useState<AuditLogItem[]>([]);
  const [strategyImpacts, setStrategyImpacts] = useState<StrategyImpactItem[]>([]);
  const [reviewQueues, setReviewQueues] = useState<ReviewQueueOverviewItem[]>([]);
  const [appealQueues, setAppealQueues] = useState<AppealQueueOverviewItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [contentChartsExpanded, setContentChartsExpanded] = useState(false);

  const load = useCallback(async () => {
    if (!appId) return;
    setLoading(true);
    setError(null);
    try {
      const [summary, act, impacts, reviewOverview, appealOverview] = await Promise.all([
        api.dashboard(appId),
        api.dashboardActivity(appId),
        api.strategyImpactList(appId).catch(() => ({ items: [] as StrategyImpactItem[] })),
        loadReviewQueueOverview(appId, {}),
        loadAppealQueueOverview(appId, {}),
      ]);
      setData(summary);
      setActivity(act.items);
      setStrategyImpacts(impacts.items.filter((i) => i.hit_count > 0).slice(0, 8));
      setReviewQueues(reviewOverview.rows);
      setAppealQueues(appealOverview.rows);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }, [appId]);

  useEffect(() => {
    void load();
  }, [load]);

  if (!appId) {
    return (
      <div className="page">
        <p className="muted">请使用管理员账号在「App 接入」中配置业务 App，或从顶部下拉选择。</p>
      </div>
    );
  }

  const wl = data?.wordlists;
  const appealStats = data ? normalizeAppealStats(data.appeals) : null;

  return (
    <PageShell
      className="dashboard-page"
      title="业务看板"
      tip={TIPS.page}
      actions={
        <button type="button" onClick={() => void load()} disabled={loading}>
          {loading ? "刷新中…" : "刷新"}
        </button>
      }
    >
      {error ? <div className="alert error">{error}</div> : null}
      {!data && loading ? <p className="muted">加载中…</p> : null}
      {data ? (
        <div className="dashboard-stack">
          <DashboardBlock variant="content" title="内容治理" tip={TIPS.content}>
            <div className="stat-grid dashboard-stat-row">
              <StatCard
                label="内容条数"
                value={data.content.total}
                tip="已入库的内容总量，可跳转内容明细筛选查看。"
                accent="blue"
                to="/content"
              />
              <StatCard
                label="Webhook 失败"
                value={data.webhooks.failed}
                hint={`投递 ${data.webhooks.total_deliveries} 条`}
                accent="rose"
                to="/webhooks"
              />
              <StatCard label="注册事件" value={data.registration.total_events} accent="slate" to="/registrations" />
            </div>
            <div className="dashboard-chart-grid">
              <Breakdown
                title="治理决策"
                tip="策略/词表命中后的处置结论（block、review、pass 等）"
                block={data.content.by_decision}
                labelMap={GOVERNANCE_DECISION_LABELS}
                filterKey="governance_decision"
              />
              <Breakdown
                title="治理状态"
                block={data.content.by_governance_status}
                labelMap={GOVERNANCE_STATUS_LABELS}
                filterKey="governance_status"
              />
              <Breakdown
                title="公众可见性"
                block={data.content.by_visibility}
                labelMap={PUBLIC_VISIBILITY_LABELS}
                filterKey="public_visibility"
              />
            </div>
            {contentChartsExpanded ? (
              <div className="dashboard-chart-grid">
                <Breakdown title="场景" block={data.content.by_scene} filterKey="scene" />
                <Breakdown
                  title="曝光层级"
                  block={data.content.by_exposure_tier}
                  labelMap={EXPOSURE_TIER_LABELS}
                  filterKey="exposure_tier"
                />
              </div>
            ) : (
              <button
                type="button"
                className="linkish dashboard-expand-charts"
                onClick={() => setContentChartsExpanded(true)}
              >
                展开场景 / 曝光分布 →
              </button>
            )}
          </DashboardBlock>

          <DashboardBlock variant="ops" title="人审与申诉" tip={TIPS.reviewAppeal}>
            <div className="stat-grid dashboard-stat-row">
              <StatCard
                label="人审待处理"
                value={data.reviews.awaiting ?? 0}
                tip={`人审任务共 ${data.reviews.total} 条。待处理 = 待认领 + 已认领待裁。当前：待认领 ${data.reviews.pending ?? 0}，已认领待裁 ${data.reviews.in_progress ?? 0}。`}
                accent="amber"
                to="/reviews"
              />
              <StatCard
                label="申诉待处理"
                value={appealStats?.awaiting ?? 0}
                tip={`申诉待人工共 ${appealStats?.total ?? 0} 条相关统计。待认领 ${appealStats?.unclaimed ?? 0}，已认领待裁 ${appealStats?.claimed ?? 0}。机审驳回 ${appealStats?.machineRejected ?? 0} 条；人工结案 ${appealStats?.humanCompleted ?? 0} 条。`}
                accent="amber"
                to="/appeals"
              />
              <StatCard
                label="生效处罚"
                value={data.penalties.active}
                hint={`记录 ${data.penalties.total} 条`}
                accent="violet"
              />
            </div>
            <div className="dashboard-queue-grid">
              <DashboardQueuePanel
                title="人审队列"
                tip="已配置的 review 类型队列；数字为各队列待处理任务数（与队列页一致）。"
                to="/reviews"
                rows={reviewQueues}
              />
              <DashboardQueuePanel
                title="申诉队列"
                tip="已配置的 appeal 类型队列；数字为各队列待处理任务数。"
                to="/appeals"
                rows={appealQueues}
              />
            </div>
            <div className="dashboard-chart-grid two-col">
              <Breakdown
                title="人审任务状态"
                block={{
                  counts: data.reviews.by_status,
                  percentages: {},
                  total: data.reviews.total,
                }}
                labelMap={REVIEW_STATUS_LABELS}
                linkPrefix="/reviews"
              />
              <Breakdown
                title="申诉状态"
                block={{
                  counts: data.appeals.by_status,
                  percentages: {},
                  total: data.appeals.total,
                }}
                labelMap={APPEAL_STATUS_LABELS}
                linkPrefix="/appeals"
              />
            </div>
          </DashboardBlock>

          <DashboardBlock variant="config" title="策略与词库" tip={TIPS.wordlist}>
            <div className="stat-grid dashboard-stat-row">
              <StatCard
                label="活跃策略"
                value={data.strategies.active}
                tip={`${TIPS.activeStrategy} 共 ${data.strategies.total} 条策略配置。`}
                accent="violet"
                to="/strategies"
              />
              <StatCard
                label="词库"
                value={wl?.total ?? 0}
                tip={`${TIPS.wordlistCard} 启用 ${wl?.enabled ?? 0} 词库，共计 ${wl?.total_words ?? 0} 词条；策略引用 ${wl?.referenced ?? 0} 个。`}
                accent="violet"
                to="/wordlists"
              />
            </div>
            {wl?.by_list_key?.counts && Object.keys(wl.by_list_key.counts).length > 0 ? (
              <div className="dashboard-chart-grid single-wide">
                <Breakdown
                  title="各词库词条数"
                  tip="按 list_key 统计各词库词条数；占比为占全部词条之和的百分比（非词库个数占比）。"
                  block={wl.by_list_key}
                  valueSuffix=" 词条"
                  linkPrefix="/wordlists"
                />
              </div>
            ) : null}
          </DashboardBlock>

          {data.registration.by_decision ? (
            <DashboardBlock variant="neutral" title="注册风控">
              <div className="dashboard-chart-grid single-wide">
                <Breakdown title="注册决策" block={data.registration.by_decision} />
              </div>
            </DashboardBlock>
          ) : null}

          {strategyImpacts.length > 0 ? (
            <section className="dashboard-block dashboard-block--neutral">
              <div className="panel panel-elevated">
                <div className="panel-header-row">
                  <SectionTitle title="策略命中影响（Top）" tip={TIPS.strategyImpact} as="h3" />
                  <Link to="/strategies" className="text-link">
                    策略管理 →
                  </Link>
                </div>
                <div className="table-wrap table-wrap-flat">
                  <table>
                    <thead>
                      <tr>
                        <th>策略</th>
                        <th>策略包</th>
                        <th>命中</th>
                        <th>决策分布</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {strategyImpacts.map((row) => (
                        <tr key={row.strategy_id}>
                          <td>{row.name}</td>
                          <td>
                            <code className="standards-inline-code">{row.bundle}</code>
                            <div className="muted small">{formatBundleNote(row.bundle)}</div>
                          </td>
                          <td>
                            <strong>{row.hit_count}</strong>
                          </td>
                          <td className="reason">
                            {Object.entries(row.by_decision)
                              .map(([k, v]) => `${labelFor(GOVERNANCE_DECISION_LABELS, k)} ${v}`)
                              .join(" · ") || "—"}
                          </td>
                          <td>
                            {row.rule_ids[0] ? (
                              <Link
                                to={`/content?hit_rule_id=${encodeURIComponent(row.rule_ids[0])}`}
                                className="text-link"
                              >
                                内容
                              </Link>
                            ) : (
                              "—"
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </section>
          ) : null}

          <section className="dashboard-block dashboard-block--neutral">
            <CapabilityProgressPanel />
          </section>

          <section className="dashboard-block dashboard-block--neutral">
            <div className="panel panel-elevated">
              <div className="panel-header-row">
                <SectionTitle title="最近操作" tip={TIPS.audit} as="h3" />
                <Link to="/audit-logs" className="text-link">
                  全部 →
                </Link>
              </div>
              {activity.length === 0 ? (
                <p className="muted panel-empty">暂无操作记录</p>
              ) : (
                <div className="table-wrap table-wrap-flat">
                  <table>
                    <thead>
                      <tr>
                        <th>时间</th>
                        <th>操作</th>
                        <th>操作人</th>
                        <th>对象</th>
                        <th>摘要</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activity.map((log) => (
                        <tr key={log.id}>
                          <td className="mono">{log.created_at?.slice(0, 19).replace("T", " ") ?? "—"}</td>
                          <td>{log.action}</td>
                          <td>{log.operator_id}</td>
                          <td className="mono">
                            {log.entity_type}/{log.entity_id.slice(0, 8)}…
                          </td>
                          <td>{log.summary ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </section>
        </div>
      ) : null}
    </PageShell>
  );
}
