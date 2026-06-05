import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { PageShell } from "../components/PageShell";
import { StandardQuickCreate, type QuickCreatePayload } from "../components/standards/StandardQuickCreate";
import { StandardVersionWizard } from "../components/standards/StandardVersionWizard";
import { StandardBindingFields } from "../components/standards/StandardBindingFields";
import { StandardLinkagePanel } from "../components/standards/StandardLinkagePanel";
import { StandardConfigGuide } from "../components/standards/StandardConfigGuide";
import { VersionChain, VersionDiffPanel } from "../components/standards/VersionDiff";
import {
  ChipPicker,
  EnumBadge,
  FieldLabel,
  ModuleChips,
  ModuleMultiPicker,
  TechKey,
} from "../components/standards/StandardUI";
import {
  api,
  type AuditLogItem,
  type GovernanceStandardDetail,
  type GovernanceStandardListItem,
  type QueueConfig,
  type StrategyItem,
  type StandardMeeting,
  type StandardRequirement,
  type StandardVersion,
} from "../api/client";
import { useAppContext } from "../context";
import { PAGE_TIPS } from "../lib/governance-intent";
import { DEMO_SEED_LABEL } from "../lib/demo-seed";
import {
  RELATED_MODULE_LABELS,
  RELATED_MODULE_OPTIONS,
  REQUIREMENT_STATUS_LABELS,
  STANDARD_CATEGORY_LABELS,
  STANDARD_CATEGORY_OPTIONS,
  STANDARD_DOMAIN_LABELS,
  STANDARD_DOMAIN_OPTIONS,
  STANDARD_STATUS_LABELS,
  STANDARD_STATUS_OPTIONS,
  STANDARD_AUDIT_ACTION_LABELS,
  VERSION_STATUS_LABELS,
  labelFor,
} from "../lib/standard-labels";
import { joinCsv, splitCsv } from "../lib/standard-utils";
import { suggestNextVersionLabel } from "../lib/standard-version-flow";
import { getDomainGuide, STANDARD_TEMPLATES } from "../lib/standard-templates";
import { formatBundleNote, POLICY_BUNDLE_PRESETS } from "../lib/strategy-labels";
import { strategiesBundleHref } from "../lib/module-links";

type DetailTab = "version" | "meetings" | "effects" | "settings" | "activity";

type DetailDraft = {
  title: string;
  domain: string;
  category: string;
  related_modules: string[];
  bound_queue_keys: string[];
  bound_scenes: string[];
  owner_name: string;
  business_owner: string;
  business_contacts: string;
  policy_bundle: string;
  successor_standard_key: string;
  tags: string;
  next_review_date: string;
  version_label: string;
  change_summary: string;
  rule_content: string;
  requirement_summary: string;
  expected_effect: string;
  actual_effect_notes: string;
  effective_from: string;
  meetings: StandardMeeting[];
  requirements: StandardRequirement[];
};

function formatDate(value?: string) {
  if (!value) return "—";
  return value.slice(0, 10);
}

function statusBadgeClass(status: string) {
  if (status === "active") return "badge status-active";
  if (status === "draft") return "badge status-inactive";
  if (status === "pending_confirm") return "badge status-pending";
  if (status === "deprecated") return "badge status-rejected";
  return "badge";
}

function buildDraft(detail: GovernanceStandardDetail, version: StandardVersion): DetailDraft {
  return {
    title: detail.title,
    domain: detail.domain,
    category: detail.category,
    related_modules: [...(detail.related_modules ?? [])],
    bound_queue_keys: [...(detail.bound_queue_keys ?? [])],
    bound_scenes: [...(detail.bound_scenes ?? [])],
    owner_name: detail.owner_name ?? "",
    business_owner: detail.business_owner ?? "",
    business_contacts: joinCsv(detail.business_contacts),
    policy_bundle: detail.policy_bundle ?? "",
    successor_standard_key: detail.successor_standard_key ?? "",
    tags: joinCsv(detail.tags),
    next_review_date: detail.next_review_date?.slice(0, 10) ?? "",
    version_label: version.version_label,
    change_summary: version.change_summary ?? "",
    rule_content: version.rule_content ?? "",
    requirement_summary: version.requirement_summary ?? "",
    expected_effect: version.expected_effect ?? "",
    actual_effect_notes: version.actual_effect_notes ?? "",
    effective_from: version.effective_from?.slice(0, 10) ?? "",
    meetings: [...(version.meetings ?? [])],
    requirements: [...(version.requirements ?? [])],
  };
}

function GoalCard({
  label,
  value,
  editing,
  multiline,
  onChange,
}: {
  label: string;
  value: string;
  editing: boolean;
  multiline?: boolean;
  onChange: (value: string) => void;
}) {
  return (
    <div className="standards-goal-card">
      <div className="standards-goal-card-label">{label}</div>
      {editing ? (
        multiline ? (
          <textarea rows={3} value={value} onChange={(e) => onChange(e.target.value)} />
        ) : (
          <input value={value} onChange={(e) => onChange(e.target.value)} />
        )
      ) : (
        <div className={`standards-goal-card-value${value.trim() ? "" : " empty"}`}>{value.trim() || "暂未填写"}</div>
      )}
    </div>
  );
}

function MetaItem({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="standards-meta-item">
      <span className="standards-meta-label">{label}</span>
      <span className="standards-meta-value">{value}</span>
    </div>
  );
}

function VersionWorkflow({ status }: { status: string }) {
  const steps = [
    { key: "draft", label: "草稿" },
    { key: "pending_confirm", label: "待确认" },
    { key: "active", label: "生效" },
  ] as const;
  const activeIdx =
    status === "active" ? 2 : status === "pending_confirm" ? 1 : status === "draft" ? 0 : -1;
  if (activeIdx < 0) return null;
  return (
    <div className="standards-workflow" aria-label="版本流转">
      {steps.map((step, idx) => (
        <span key={step.key} className={`standards-workflow-step${idx <= activeIdx ? " done" : ""}${idx === activeIdx ? " current" : ""}`}>
          {step.label}
          {idx < steps.length - 1 ? <span className="standards-workflow-arrow">→</span> : null}
        </span>
      ))}
    </div>
  );
}

function reviewBadge(nextReviewDate?: string) {
  if (!nextReviewDate) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const due = new Date(`${nextReviewDate.slice(0, 10)}T00:00:00`);
  const days = Math.ceil((due.getTime() - today.getTime()) / 86400000);
  if (days < 0) return { text: `复审逾期 ${Math.abs(days)} 天`, className: "badge status-rejected" };
  if (days <= 30) return { text: days === 0 ? "今日复审" : `${days} 天后复审`, className: "badge status-inactive" };
  return null;
}

export function StandardsPage() {
  const [searchParams] = useSearchParams();
  const { appId, operatorId, operatorProfile, metaError, metaLoading, demoSeedEnabled } = useAppContext();
  const canManage = Boolean(operatorProfile?.permission_flags.manage_standards);
  const canView = Boolean(operatorProfile?.permission_flags.view_standards || canManage);

  const [items, setItems] = useState<GovernanceStandardListItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<GovernanceStandardDetail | null>(null);
  const [selectedVersionNo, setSelectedVersionNo] = useState<number | null>(null);
  const [detailTab, setDetailTab] = useState<DetailTab>("version");
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<DetailDraft | null>(null);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [activateDate, setActivateDate] = useState("");
  const [compareVersionNo, setCompareVersionNo] = useState<number | null>(null);
  const [activityLogs, setActivityLogs] = useState<AuditLogItem[]>([]);
  const [linkedStrategies, setLinkedStrategies] = useState<StrategyItem[]>([]);
  const [linkedQueues, setLinkedQueues] = useState<QueueConfig[]>([]);
  const [versionFlowBusy, setVersionFlowBusy] = useState(false);

  const [qDraft, setQDraft] = useState("");
  const [q, setQ] = useState("");
  const [domain, setDomain] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => setQ(qDraft.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [qDraft]);
  const [reviewDueItems, setReviewDueItems] = useState<
    Array<GovernanceStandardListItem & { days_until_review?: number; review_overdue?: boolean }>
  >([]);

  const reviewDueById = useMemo(() => new Map(reviewDueItems.map((i) => [i.id, i])), [reviewDueItems]);

  const successorTarget = useMemo(() => {
    const key = draft?.successor_standard_key.trim() || detail?.successor_standard_key?.trim();
    if (!key) return null;
    return items.find((i) => i.standard_key === key) ?? null;
  }, [draft?.successor_standard_key, detail?.successor_standard_key, items]);

  const loadList = useCallback(async () => {
    if (!appId) return;
    setError(null);
    try {
      const [resp, dueResp] = await Promise.all([
        api.listStandards(appId, {
          q: q || undefined,
          domain: domain || undefined,
          status: statusFilter || undefined,
        }),
        api.listStandardsReviewDue(appId, 30).catch(() => ({ items: [], total: 0, within_days: 30 })),
      ]);
      setItems(resp.items);
      setReviewDueItems(dueResp.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, q, domain, statusFilter]);

  const loadDetail = useCallback(async (id: string) => {
    setError(null);
    try {
      const [resp, activity, strategiesResp, queuesResp] = await Promise.all([
        api.getStandard(id),
        api.listStandardActivity(id).catch(() => ({ items: [], total: 0 })),
        appId ? api.listStrategies(appId).catch(() => ({ items: [] as StrategyItem[] })) : Promise.resolve({ items: [] }),
        appId ? api.listQueues(appId, "review").catch(() => ({ items: [] as QueueConfig[] })) : Promise.resolve({ items: [] }),
      ]);
      setDetail(resp);
      setActivityLogs(activity.items);
      setLinkedStrategies(strategiesResp.items);
      setLinkedQueues(queuesResp.items);
      const verNo = resp.current_version_no || resp.versions[resp.versions.length - 1]?.version_no || null;
      setSelectedVersionNo(verNo);
      const ver = resp.versions.find((v) => v.version_no === verNo) ?? resp.versions[resp.versions.length - 1];
      if (ver) {
        setDraft(buildDraft(resp, ver));
        setActivateDate(ver.effective_from?.slice(0, 10) ?? "");
      }
      setEditing(false);
      setDirty(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    const id = searchParams.get("id");
    if (id) setSelectedId(id);
  }, [searchParams]);

  useEffect(() => {
    if (selectedId) void loadDetail(selectedId);
    else {
      setDetail(null);
      setDraft(null);
    }
  }, [selectedId, loadDetail]);

  const activeVersion = useMemo(() => {
    if (!detail || selectedVersionNo == null) return null;
    return detail.versions.find((v) => v.version_no === selectedVersionNo) ?? null;
  }, [detail, selectedVersionNo]);

  const stats = useMemo(() => {
    const count = (status: string) => items.filter((i) => i.status === status).length;
    return {
      total: items.length,
      active: count("active"),
      draft: count("draft"),
      pending: count("pending_confirm"),
      deprecated: count("deprecated"),
    };
  }, [items]);

  const statsLine = useMemo(() => {
    if (statusFilter) {
      const label = labelFor(STANDARD_STATUS_LABELS, statusFilter);
      return `共 ${stats.total} 条（${label}）`;
    }
    const parts = [`共 ${stats.total}`];
    if (stats.active) parts.push(`生效 ${stats.active}`);
    if (stats.draft) parts.push(`草稿 ${stats.draft}`);
    if (stats.pending) parts.push(`待确认 ${stats.pending}`);
    if (stats.deprecated) parts.push(`废止 ${stats.deprecated}`);
    return parts.join(" · ");
  }, [stats, statusFilter]);

  function patchDraft(patch: Partial<DetailDraft>) {
    setDraft((prev) => (prev ? { ...prev, ...patch } : prev));
    setDirty(true);
  }

  function selectVersion(no: number) {
    if (!detail || dirty) {
      if (dirty && !confirm("有未保存修改，切换版本将丢弃。继续？")) return;
    }
    const ver = detail?.versions.find((v) => v.version_no === no);
    if (detail && ver) {
      setSelectedVersionNo(no);
      setDraft(buildDraft(detail, ver));
      setActivateDate(ver.effective_from?.slice(0, 10) ?? "");
      setDirty(false);
      setEditing(false);
    }
  }

  async function handleQuickCreate(payload: QuickCreatePayload) {
    if (!appId) return;
    setError(null);
    const meetings: StandardMeeting[] = payload.meeting_title
      ? [{ title: payload.meeting_title, confirmed_by: operatorId }]
      : [];
    const requirements: StandardRequirement[] =
      payload.effect_metric || payload.effect_target
        ? [
            {
              ref_code: "",
              title: "效果跟踪",
              effect_metric: payload.effect_metric,
              effect_target: payload.effect_target,
              status: "draft",
            },
          ]
        : [];
    try {
      const record = await api.createStandard({
        app_id: appId,
        standard_key: payload.standard_key,
        title: payload.title,
        domain: payload.domain,
        category: payload.category,
        owner_name: payload.owner_name,
        business_owner: payload.business_owner,
        policy_bundle: payload.policy_bundle,
        related_modules: payload.related_modules,
        rule_content: payload.rule_content,
        requirement_summary: payload.requirement_summary,
        expected_effect: payload.expected_effect,
        effective_from: payload.effective_from,
        meetings,
        requirements,
      });
      await loadList();
      setSelectedId(record.id);
      setDetailTab("version");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      throw e;
    }
  }

  async function handleSeed() {
    if (!appId || !canManage) return;
    setError(null);
    try {
      const r = await api.seedDemoStandards(appId, true);
      setStatusFilter("");
      setDomain("");
      setQDraft("");
      setQ("");
      await loadList();
      const msg =
        r.message ??
        (r.created > 0
          ? `已创建 ${r.created} 条并发布 ${r.activated ?? 0} 条（当前共 ${r.total ?? items.length} 条）`
          : `演示标准已就绪（共 ${r.total ?? 0} 条，本次跳过 ${r.skipped ?? 0} 条）`);
      alert(msg);
      if (r.total && r.total > 0 && !selectedId) {
        const refreshed = await api.listStandards(appId);
        if (refreshed.items[0]) setSelectedId(refreshed.items[0].id);
      }
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(
        msg.includes("successor_standard_key") || msg.includes("schema") || msg.includes("OperationalError")
          ? `${msg} — 请执行：./scripts/cursor-test-env.sh restart 后点击「${DEMO_SEED_LABEL}」`
          : msg,
      );
    }
  }

  async function handleSave() {
    if (!detail || !activeVersion || !draft || !canManage) return;
    setError(null);
    try {
      await api.updateStandard(detail.id, {
        title: draft.title.trim(),
        domain: draft.domain,
        category: draft.category,
        related_modules: draft.related_modules,
        bound_queue_keys: draft.bound_queue_keys,
        bound_scenes: draft.bound_scenes,
        owner_name: draft.owner_name.trim() || undefined,
        business_owner: draft.business_owner.trim() || undefined,
        business_contacts: splitCsv(draft.business_contacts),
        policy_bundle: draft.policy_bundle.trim() || undefined,
        successor_standard_key: draft.successor_standard_key.trim() || undefined,
        tags: splitCsv(draft.tags),
        next_review_date: draft.next_review_date || undefined,
      });
      await api.updateStandardVersion(detail.id, activeVersion.version_no, {
        version_label: draft.version_label.trim() || activeVersion.version_label,
        change_summary: draft.change_summary.trim() || undefined,
        rule_content: draft.rule_content,
        requirement_summary: draft.requirement_summary.trim() || undefined,
        expected_effect: draft.expected_effect.trim() || undefined,
        actual_effect_notes: draft.actual_effect_notes.trim() || undefined,
        effective_from: draft.effective_from || undefined,
        meetings: draft.meetings,
        requirements: draft.requirements,
      });
      await loadDetail(detail.id);
      await loadList();
      setEditing(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleSubmitForConfirm() {
    if (!detail || !activeVersion || !canManage) return;
    setError(null);
    try {
      await api.submitStandardVersion(detail.id, activeVersion.version_no);
      await loadDetail(detail.id);
      await loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleActivate() {
    if (!detail || !activeVersion || !canManage) return;
    setError(null);
    try {
      await api.activateStandardVersion(detail.id, activeVersion.version_no, {
        effective_from: activateDate || undefined,
      });
      await loadDetail(detail.id);
      await loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleNewVersion() {
    if (!detail || !canManage) return;
    setError(null);
    try {
      const nextLabel = suggestNextVersionLabel(detail.versions);
      const ver = await api.createStandardVersion(detail.id, {
        copy_from_version_no: activeVersion?.version_no,
        version_label: nextLabel,
        change_summary: "",
      });
      await loadDetail(detail.id);
      setSelectedVersionNo(ver.version_no);
      setDetailTab("version");
      setEditing(true);
      setDirty(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleVersionFlowSave() {
    setVersionFlowBusy(true);
    try {
      await handleSave();
    } finally {
      setVersionFlowBusy(false);
    }
  }

  async function handleVersionFlowSubmit() {
    setVersionFlowBusy(true);
    try {
      await handleSubmitForConfirm();
    } finally {
      setVersionFlowBusy(false);
    }
  }

  async function handleVersionFlowActivate() {
    setVersionFlowBusy(true);
    try {
      await handleActivate();
    } finally {
      setVersionFlowBusy(false);
    }
  }

  async function handleDeprecate() {
    if (!detail || !canManage) return;
    const successor = window.prompt(
      "废止后由哪条标准替代？填写对方 standard_key（留空表示暂不指定）",
      draft?.successor_standard_key.trim() || detail.successor_standard_key || "",
    );
    if (successor === null) return;
    if (!confirm(`确认废止「${detail.title}」？`)) return;
    setError(null);
    try {
      await api.updateStandard(detail.id, {
        status: "deprecated",
        successor_standard_key: successor.trim() || undefined,
      });
      await loadDetail(detail.id);
      await loadList();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleDelete() {
    if (!detail || !canManage) return;
    if (!confirm(`确认删除「${detail.title}」？`)) return;
    await api.deleteStandard(detail.id);
    setSelectedId(null);
    await loadList();
  }

  function addMeeting() {
    if (!draft) return;
    patchDraft({
      meetings: [...draft.meetings, { title: "评审会", attendees: [], confirmed_by: operatorId }],
    });
    setDetailTab("meetings");
  }

  function addRequirement() {
    if (!draft) return;
    patchDraft({
      requirements: [...draft.requirements, { ref_code: "", title: "管理需求", status: "draft" }],
    });
    setDetailTab("effects");
  }

  const showVersionWizard = Boolean(
    canManage &&
      activeVersion &&
      (activeVersion.status === "draft" || activeVersion.status === "pending_confirm"),
  );

  const detailTabs = useMemo(() => {
    if (!draft) return [] as Array<{ key: DetailTab; label: string }>;
    const all: Array<{ key: DetailTab; label: string }> = [
      { key: "version", label: "版本说明" },
      { key: "meetings", label: `会议纪要${draft.meetings.length ? ` (${draft.meetings.length})` : ""}` },
      { key: "effects", label: `效果跟踪${draft.requirements.length ? ` (${draft.requirements.length})` : ""}` },
      { key: "settings", label: "责任与设置" },
      { key: "activity", label: `变更记录${activityLogs.length ? ` (${activityLogs.length})` : ""}` },
    ];
    if (showVersionWizard) {
      return all.filter((t) => t.key === "settings" || t.key === "activity");
    }
    return all;
  }, [draft, activityLogs.length, showVersionWizard]);

  useEffect(() => {
    if (showVersionWizard && (detailTab === "version" || detailTab === "meetings" || detailTab === "effects")) {
      setDetailTab("settings");
    }
  }, [showVersionWizard, detailTab]);

  useEffect(() => {
    if (showVersionWizard && canManage) {
      setEditing(true);
    }
  }, [showVersionWizard, canManage, selectedVersionNo]);

  if (metaLoading) {
    return <p className="muted">加载账号与权限…</p>;
  }

  if (!canView) {
    return (
      <p className="muted">
        需要「标准查询」或「标准管理」权限。请使用平台管理员账号（如 platform-admin），或在用户管理中为当前角色开通。
      </p>
    );
  }

  if (!appId) {
    return <p className="muted">请先选择接入 App。</p>;
  }

  const hasActiveFilters = Boolean(domain || statusFilter || q);
  const readOnly = !canManage || !editing || showVersionWizard;

  function clearFilters() {
    setDomain("");
    setStatusFilter("");
    setQDraft("");
    setQ("");
  }

  return (
    <PageShell
      className="standards-page-v2"
      title="标准管理"
      tip={PAGE_TIPS.standards}
      actions={
        <>
          {canManage ? (
            <>
              <button type="button" className="btn-primary" onClick={() => setWizardOpen(true)}>
                + 快速新建
              </button>
              {demoSeedEnabled ? (
                <button type="button" onClick={() => void handleSeed()}>
                  {DEMO_SEED_LABEL}（标准）
                </button>
              ) : null}
            </>
          ) : null}
          <button type="button" onClick={() => void loadList()}>
            刷新
          </button>
        </>
      }
    >

      {metaError ? <div className="alert error">账号加载失败：{metaError}</div> : null}
      {error ? <div className="alert error">{error}</div> : null}

      {detail?.status === "deprecated" && (detail.successor_standard_key || successorTarget) ? (
        <div className="alert standards-successor-alert">
          本标准已废止。
          {successorTarget ? (
            <>
              {" "}
              已由{" "}
              <button type="button" className="linkish" onClick={() => setSelectedId(successorTarget.id)}>
                「{successorTarget.title}」
              </button>{" "}
              替代（{detail.successor_standard_key}）
            </>
          ) : detail.successor_standard_key ? (
            <span className="muted small"> 替代标准 key：{detail.successor_standard_key}（列表中未找到）</span>
          ) : null}
        </div>
      ) : null}

      {reviewDueItems.length > 0 ? (
        <div className="alert standards-review-alert">
          <strong>{reviewDueItems.length} 条标准需关注复审</strong>
          <span className="muted small">
            {" "}
            — 未来 30 天内到期或已逾期，请在「责任与设置」中更新下次复审日或完成复盘。
          </span>
        </div>
      ) : null}

      <div className="standards-toolbar">
        <input
          className="standards-search"
          value={qDraft}
          onChange={(e) => setQDraft(e.target.value)}
          placeholder="搜索标题、业务方、标签…"
        />
        <span className="standards-inline-stats muted small">{statsLine}</span>
      </div>

      <div className="standards-filter-rows">
        <div className="standards-filter-group">
          <span className="standards-filter-label muted small">状态</span>
          <div className="standards-chips">
            <button
              type="button"
              className={`standards-chip${statusFilter === "" ? " active" : ""}`}
              onClick={() => setStatusFilter("")}
            >
              全部
            </button>
            {STANDARD_STATUS_OPTIONS.map((o) => (
              <button
                key={o.value}
                type="button"
                className={`standards-chip${statusFilter === o.value ? " active" : ""}`}
                title={`${o.label} · ${o.value}`}
                onClick={() => setStatusFilter(o.value)}
              >
                {o.label}
              </button>
            ))}
          </div>
        </div>
        <div className="standards-filter-group">
          <span className="standards-filter-label muted small">板块</span>
          <div className="standards-chips">
            <button type="button" className={`standards-chip${domain === "" ? " active" : ""}`} onClick={() => setDomain("")}>
              全部
            </button>
            {STANDARD_DOMAIN_OPTIONS.map((o) => (
              <button
                key={o.value}
                type="button"
                className={`standards-chip${domain === o.value ? " active" : ""}`}
                title={`${o.label} · ${o.value}`}
                onClick={() => setDomain(o.value)}
              >
                {o.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="standards-layout-v2">
        <div className="standards-card-list">
          {items.length === 0 ? (
            <div className="muted panel standards-empty-panel">
              {hasActiveFilters ? (
                <>
                  <p>当前筛选下没有匹配的标准。</p>
                  <button type="button" onClick={clearFilters}>
                    清除筛选
                  </button>
                </>
              ) : (
                <p>
                  暂无标准。
                  {canManage
                    ? demoSeedEnabled
                      ? ` 可点击工具栏「${DEMO_SEED_LABEL}（标准）」注入 9 条演示标准，或使用「快速新建」。`
                      : " 请使用「快速新建」录入标准。"
                    : ""}
                </p>
              )}
            </div>
          ) : (
            items.map((row) => (
              <button
                key={row.id}
                type="button"
                className={`standards-card${selectedId === row.id ? " selected" : ""}`}
                onClick={() => setSelectedId(row.id)}
              >
                <div className="standards-card-top">
                  <EnumBadge map={STANDARD_STATUS_LABELS} value={row.status} className={statusBadgeClass(row.status)} />
                  {row.active_version && row.active_version.status !== row.status ? (
                    <span title="当前生效版本状态">
                      <EnumBadge
                        map={VERSION_STATUS_LABELS}
                        value={row.active_version.status}
                        className="badge status-inactive"
                      />
                    </span>
                  ) : null}
                  <EnumBadge map={STANDARD_DOMAIN_LABELS} value={row.domain} className="badge muted-domain" />
                </div>
                <div className="standards-card-title">{row.title}</div>
                <div className="standards-card-meta muted small">
                  {row.owner_name ?? "—"} · {row.business_owner ?? "—"}
                  {row.active_version?.effective_from ? ` · 生效 ${formatDate(row.active_version.effective_from)}` : ""}
                </div>
                {reviewBadge(row.next_review_date) ? (
                  <span className={`standards-card-review ${reviewBadge(row.next_review_date)!.className}`}>
                    {reviewBadge(row.next_review_date)!.text}
                  </span>
                ) : reviewDueById.get(row.id)?.review_overdue ? (
                  <span className="standards-card-review badge status-rejected">复审逾期</span>
                ) : null}
              </button>
            ))
          )}
        </div>

        <div className="standards-doc panel">
          {!detail || !draft || !activeVersion ? (
            <div className="standards-doc-empty">
              <p className="muted">← 选择一条标准</p>
              <p className="muted small">以文档方式阅读；有权限时可点「编辑」统一保存。</p>
            </div>
          ) : (
            <>
              <div className="standards-doc-header">
                <div className="standards-doc-header-main">
                  {editing ? (
                    <input
                      className="standards-doc-title-input"
                      value={draft.title}
                      onChange={(e) => patchDraft({ title: e.target.value })}
                    />
                  ) : (
                    <h2 className="standards-doc-title">{detail.title}</h2>
                  )}
                  <div className="standards-doc-badges">
                    <EnumBadge map={STANDARD_STATUS_LABELS} value={detail.status} className={statusBadgeClass(detail.status)} />
                    <EnumBadge
                      map={VERSION_STATUS_LABELS}
                      value={activeVersion.status}
                      className="badge"
                    />
                    <EnumBadge map={STANDARD_DOMAIN_LABELS} value={detail.domain} className="badge" />
                    <EnumBadge map={STANDARD_CATEGORY_LABELS} value={detail.category} className="badge" />
                    <TechKey label="标准标识" value={detail.standard_key} hintKey="standard_key" />
                  </div>
                  {!showVersionWizard ? (
                    <p className="muted small standards-status-hint">
                      标准状态（{labelFor(STANDARD_STATUS_LABELS, detail.status)}）与当前版本（
                      {labelFor(VERSION_STATUS_LABELS, activeVersion.status)}）可能不同；发布生效后二者一致。
                    </p>
                  ) : null}
                  <div className="standards-version-pills">
                    {detail.versions.map((v) => (
                      <button
                        key={v.version_no}
                        type="button"
                        className={`standards-version-pill${v.version_no === selectedVersionNo ? " active" : ""}`}
                        onClick={() => selectVersion(v.version_no)}
                      >
                        {v.version_label}
                        <em title={`version.status = ${v.status}`}>{labelFor(VERSION_STATUS_LABELS, v.status)}</em>
                      </button>
                    ))}
                  </div>
                  {!showVersionWizard && (activeVersion.status === "draft" || activeVersion.status === "pending_confirm") ? (
                    <VersionWorkflow status={activeVersion.status} />
                  ) : null}
                </div>
                {canManage ? (
                  <div className="toolbar standards-doc-actions">
                    {!showVersionWizard ? (
                      !editing ? (
                        <button type="button" onClick={() => setEditing(true)}>
                          编辑
                        </button>
                      ) : (
                        <>
                          <button type="button" className="btn-primary" disabled={!dirty} onClick={() => void handleSave()}>
                            保存
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setDraft(buildDraft(detail, activeVersion));
                              setDirty(false);
                              setEditing(false);
                            }}
                          >
                            取消
                          </button>
                        </>
                      )
                    ) : null}
                    <button type="button" onClick={() => void handleNewVersion()}>
                      新版本
                    </button>
                    {!showVersionWizard && activeVersion.status === "draft" ? (
                      <button type="button" className="btn-primary" onClick={() => void handleSubmitForConfirm()}>
                        提交确认
                      </button>
                    ) : null}
                    {!showVersionWizard && activeVersion.status !== "active" ? (
                      <span className="standards-activate-inline">
                        <input type="date" value={activateDate} onChange={(e) => setActivateDate(e.target.value)} />
                        <button type="button" className={activeVersion.status === "pending_confirm" ? "btn-primary" : ""} onClick={() => void handleActivate()}>
                          发布生效
                        </button>
                      </span>
                    ) : null}
                    {detail.status === "active" ? (
                      <button type="button" className="danger" onClick={() => void handleDeprecate()}>
                        废止标准
                      </button>
                    ) : null}
                    <button type="button" className="danger" onClick={() => void handleDelete()}>
                      删除
                    </button>
                  </div>
                ) : null}
              </div>

              {showVersionWizard ? (
                <StandardVersionWizard
                  draft={draft}
                  activeVersion={activeVersion}
                  versions={detail.versions}
                  compareVersionNo={compareVersionNo}
                  onCompareNoChange={setCompareVersionNo}
                  onPatch={patchDraft}
                  operatorId={operatorId}
                  activateDate={activateDate}
                  onActivateDateChange={setActivateDate}
                  busy={versionFlowBusy}
                  dirty={dirty}
                  onSave={handleVersionFlowSave}
                  onSubmitForConfirm={handleVersionFlowSubmit}
                  onActivate={handleVersionFlowActivate}
                  standardDomain={detail.domain}
                  policyBundleHint={draft.policy_bundle.trim() || undefined}
                />
              ) : null}

              <div className="standards-meta-strip">
                <MetaItem label="负责人" value={draft.owner_name.trim() || "—"} />
                <MetaItem label="业务方" value={draft.business_owner.trim() || "—"} />
                <MetaItem label="生效日" value={formatDate(draft.effective_from || activeVersion.effective_from)} />
                <MetaItem
                  label="策略包"
                  value={
                    draft.policy_bundle.trim() ? (
                      <Link
                        to={strategiesBundleHref(draft.policy_bundle.trim())}
                        className="text-link standards-inline-code"
                        title="policy_bundle · 跳转策略管理并按包筛选"
                      >
                        {formatBundleNote(draft.policy_bundle.trim())}
                      </Link>
                    ) : (
                      "—"
                    )
                  }
                />
                <MetaItem label="下次复审" value={formatDate(draft.next_review_date)} />
                <MetaItem
                  label="关联模块"
                  value={
                    <ModuleChips
                      map={RELATED_MODULE_LABELS}
                      values={draft.related_modules}
                      linkable
                      bundle={draft.policy_bundle.trim() || undefined}
                    />
                  }
                />
              </div>

              <div className="standards-body-grid">
                <section className="standards-rules-panel">
                  <h3 className="standards-section-heading">
                    规则正文
                    {showVersionWizard ? <span className="muted small">（预览，请在上方向导中编辑）</span> : null}
                  </h3>
                  {!showVersionWizard && editing && canManage ? (
                    <textarea
                      rows={12}
                      className="standards-rule-editor"
                      value={draft.rule_content}
                      onChange={(e) => patchDraft({ rule_content: e.target.value })}
                    />
                  ) : (
                    <div className="standards-prose">{draft.rule_content.trim() || "暂无规则正文"}</div>
                  )}
                </section>
                <aside className="standards-goals-panel">
                  <GoalCard
                    label="管理需求"
                    value={draft.requirement_summary}
                    editing={!readOnly}
                    onChange={(v) => patchDraft({ requirement_summary: v })}
                  />
                  <GoalCard
                    label="预期效果"
                    value={draft.expected_effect}
                    editing={!readOnly}
                    onChange={(v) => patchDraft({ expected_effect: v })}
                  />
                  <GoalCard
                    label="实际效果复盘"
                    value={draft.actual_effect_notes}
                    editing={!readOnly}
                    multiline
                    onChange={(v) => patchDraft({ actual_effect_notes: v })}
                  />
                </aside>
              </div>

              <div className="standards-detail-tabs">
                {detailTabs.map(({ key, label }) => (
                  <button
                    key={key}
                    type="button"
                    className={`standards-detail-tab${detailTab === key ? " active" : ""}`}
                    onClick={() => setDetailTab(key)}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <div className="standards-tab-panel">
                {detailTab === "version" && !showVersionWizard ? (
                  <>
                    <div className="form-grid two-col">
                      <label>
                        <FieldLabel hintKey="version_label">版本标签</FieldLabel>
                        <input readOnly={readOnly} value={draft.version_label} onChange={(e) => patchDraft({ version_label: e.target.value })} />
                      </label>
                      <label>
                        计划生效日
                        <input type="date" readOnly={readOnly} value={draft.effective_from} onChange={(e) => patchDraft({ effective_from: e.target.value })} />
                      </label>
                    </div>
                    <label>
                      变更说明
                      {readOnly ? (
                        <div className="standards-prose compact">{draft.change_summary.trim() || "—"}</div>
                      ) : (
                        <textarea rows={3} value={draft.change_summary} onChange={(e) => patchDraft({ change_summary: e.target.value })} />
                      )}
                    </label>
                    <p className="muted small">
                      <FieldLabel hintKey="approved_by">批准人</FieldLabel> {activeVersion.approved_by ?? "—"} · {formatDate(activeVersion.approved_at)}
                    </p>
                    {detail.versions.length > 1 ? (
                      <>
                        <VersionChain versions={detail.versions} />
                        <VersionDiffPanel
                          versions={detail.versions}
                          currentNo={activeVersion.version_no}
                          compareNo={compareVersionNo}
                          onCompareNoChange={setCompareVersionNo}
                        />
                      </>
                    ) : null}
                  </>
                ) : null}

                {detailTab === "meetings" && !showVersionWizard ? (
                  <>
                    {canManage && editing ? (
                      <button type="button" className="standards-inline-add" onClick={addMeeting}>
                        + 添加会议
                      </button>
                    ) : null}
                    {draft.meetings.length === 0 ? (
                      <p className="muted small">暂无会议确认，可在编辑模式下添加。</p>
                    ) : (
                      draft.meetings.map((m, idx) => (
                        <div key={m.id ?? idx} className="standards-mini-card">
                          {readOnly ? (
                            <>
                              <div className="standards-meeting-title">{m.title || "未命名会议"}</div>
                              <div className="muted small">
                                {m.held_at ?? "—"} · 确认人 {m.confirmed_by ?? "—"}
                              </div>
                              {m.minutes_link ? (
                                <a href={m.minutes_link} target="_blank" rel="noreferrer" className="small">
                                  查看纪要
                                </a>
                              ) : null}
                              {m.minutes_excerpt ? <p className="standards-prose compact">{m.minutes_excerpt}</p> : null}
                            </>
                          ) : (
                            <>
                              <input value={m.title} placeholder="会议主题" onChange={(e) => {
                                const meetings = [...draft.meetings];
                                meetings[idx] = { ...meetings[idx], title: e.target.value };
                                patchDraft({ meetings });
                              }} />
                              <div className="form-grid two-col">
                                <input value={m.held_at ?? ""} placeholder="会议时间" onChange={(e) => {
                                  const meetings = [...draft.meetings];
                                  meetings[idx] = { ...meetings[idx], held_at: e.target.value };
                                  patchDraft({ meetings });
                                }} />
                                <input value={m.confirmed_by ?? ""} placeholder="确认人" onChange={(e) => {
                                  const meetings = [...draft.meetings];
                                  meetings[idx] = { ...meetings[idx], confirmed_by: e.target.value };
                                  patchDraft({ meetings });
                                }} />
                              </div>
                              <label>
                                <FieldLabel hintKey="minutes_link">纪要链接</FieldLabel>
                                <input
                                  value={m.minutes_link ?? ""}
                                  placeholder="飞书文档 / 妙记 / 会议纪要 URL"
                                  onChange={(e) => {
                                    const meetings = [...draft.meetings];
                                    meetings[idx] = { ...meetings[idx], minutes_link: e.target.value };
                                    patchDraft({ meetings });
                                  }}
                                />
                              </label>
                              <textarea rows={2} value={m.minutes_excerpt ?? ""} placeholder="纪要摘要" onChange={(e) => {
                                const meetings = [...draft.meetings];
                                meetings[idx] = { ...meetings[idx], minutes_excerpt: e.target.value };
                                patchDraft({ meetings });
                              }} />
                            </>
                          )}
                        </div>
                      ))
                    )}
                  </>
                ) : null}

                {detailTab === "effects" && !showVersionWizard ? (
                  <>
                    {canManage && editing ? (
                      <button type="button" className="standards-inline-add" onClick={addRequirement}>
                        + 添加跟踪项
                      </button>
                    ) : null}
                    {draft.requirements.length === 0 ? (
                      <p className="muted small">暂无效果跟踪项。</p>
                    ) : (
                      <div className="table-wrap">
                        <table className="standards-effects-table">
                          <thead>
                            <tr>
                              <th><FieldLabel hintKey="ref_code">编号</FieldLabel></th>
                              <th>标题</th>
                              <th>指标</th>
                              <th>目标</th>
                              <th>实际</th>
                              <th><FieldLabel hintKey="requirement_status">状态</FieldLabel></th>
                            </tr>
                          </thead>
                          <tbody>
                            {draft.requirements.map((r, idx) => (
                              <tr key={r.id ?? idx}>
                                <td>
                                  {readOnly ? (
                                    r.ref_code || "—"
                                  ) : (
                                    <input className="table-input" value={r.ref_code ?? ""} onChange={(e) => {
                                      const requirements = [...draft.requirements];
                                      requirements[idx] = { ...requirements[idx], ref_code: e.target.value };
                                      patchDraft({ requirements });
                                    }} />
                                  )}
                                </td>
                                <td>
                                  {readOnly ? (
                                    r.title
                                  ) : (
                                    <input className="table-input" value={r.title} onChange={(e) => {
                                      const requirements = [...draft.requirements];
                                      requirements[idx] = { ...requirements[idx], title: e.target.value };
                                      patchDraft({ requirements });
                                    }} />
                                  )}
                                </td>
                                <td>
                                  {readOnly ? (
                                    r.effect_metric || "—"
                                  ) : (
                                    <input className="table-input" value={r.effect_metric ?? ""} onChange={(e) => {
                                      const requirements = [...draft.requirements];
                                      requirements[idx] = { ...requirements[idx], effect_metric: e.target.value };
                                      patchDraft({ requirements });
                                    }} />
                                  )}
                                </td>
                                <td>
                                  {readOnly ? (
                                    r.effect_target || "—"
                                  ) : (
                                    <input className="table-input" value={r.effect_target ?? ""} onChange={(e) => {
                                      const requirements = [...draft.requirements];
                                      requirements[idx] = { ...requirements[idx], effect_target: e.target.value };
                                      patchDraft({ requirements });
                                    }} />
                                  )}
                                </td>
                                <td>
                                  {readOnly ? (
                                    r.effect_actual || "—"
                                  ) : (
                                    <input className="table-input" value={r.effect_actual ?? ""} onChange={(e) => {
                                      const requirements = [...draft.requirements];
                                      requirements[idx] = { ...requirements[idx], effect_actual: e.target.value };
                                      patchDraft({ requirements });
                                    }} />
                                  )}
                                </td>
                                <td>
                                  {readOnly ? (
                                    <EnumBadge map={REQUIREMENT_STATUS_LABELS} value={r.status ?? "draft"} className="badge" />
                                  ) : (
                                    <select
                                      value={r.status ?? "draft"}
                                      onChange={(e) => {
                                        const requirements = [...draft.requirements];
                                        requirements[idx] = { ...requirements[idx], status: e.target.value };
                                        patchDraft({ requirements });
                                      }}
                                    >
                                      {Object.entries(REQUIREMENT_STATUS_LABELS).map(([value, cnLabel]) => (
                                        <option key={value} value={value} title={value}>
                                          {cnLabel}（{value}）
                                        </option>
                                      ))}
                                    </select>
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </>
                ) : null}

                {detailTab === "activity" ? (
                  <div className="standards-activity-panel">
                    {activityLogs.length === 0 ? (
                      <p className="muted small">暂无变更记录。创建、编辑、提交确认、发布生效、废止等操作会记录在此。</p>
                    ) : (
                      <div className="table-wrap">
                        <table className="standards-activity-table">
                          <thead>
                            <tr>
                              <th>时间</th>
                              <th>操作</th>
                              <th>操作人</th>
                              <th>摘要</th>
                            </tr>
                          </thead>
                          <tbody>
                            {activityLogs.map((log) => (
                              <tr key={log.id}>
                                <td className="mono small">
                                  {log.created_at ? new Date(log.created_at).toLocaleString() : "—"}
                                </td>
                                <td>
                                  <span className="badge" title={log.action}>
                                    {labelFor(STANDARD_AUDIT_ACTION_LABELS, log.action, log.action)}
                                  </span>
                                </td>
                                <td>{log.operator_name ?? log.operator_id}</td>
                                <td>{log.summary ?? "—"}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                ) : null}

                {detailTab === "settings" ? (
                  <div className="standards-settings-panel">
                    <section className="standards-settings-block">
                      <h4 className="standards-settings-heading">分类归属</h4>
                      <label>
                        <FieldLabel hintKey="domain">所属板块</FieldLabel>
                        {readOnly ? (
                          <EnumBadge map={STANDARD_DOMAIN_LABELS} value={draft.domain} className="badge" />
                        ) : (
                          <ChipPicker
                            options={STANDARD_DOMAIN_OPTIONS}
                            value={draft.domain}
                            onChange={(v) => patchDraft({ domain: v })}
                          />
                        )}
                      </label>
                      <label>
                        <FieldLabel hintKey="category">文档类型</FieldLabel>
                        {readOnly ? (
                          <EnumBadge map={STANDARD_CATEGORY_LABELS} value={draft.category} className="badge" />
                        ) : (
                          <ChipPicker
                            options={STANDARD_CATEGORY_OPTIONS}
                            value={draft.category}
                            onChange={(v) => patchDraft({ category: v })}
                          />
                        )}
                      </label>
                    </section>
                    <section className="standards-settings-block">
                      <h4 className="standards-settings-heading">责任信息</h4>
                      <div className="form-grid two-col">
                        <label>
                          治理负责人
                          <input readOnly={readOnly} value={draft.owner_name} onChange={(e) => patchDraft({ owner_name: e.target.value })} />
                        </label>
                        <label>
                          业务方
                          <input readOnly={readOnly} value={draft.business_owner} onChange={(e) => patchDraft({ business_owner: e.target.value })} />
                        </label>
                        <label>
                          <FieldLabel hintKey="business_contacts">业务接口人</FieldLabel>
                          <input readOnly={readOnly} value={draft.business_contacts} onChange={(e) => patchDraft({ business_contacts: e.target.value })} placeholder="多人用顿号分隔" />
                        </label>
                        <label>
                          <FieldLabel hintKey="tags">标签</FieldLabel>
                          <input readOnly={readOnly} value={draft.tags} onChange={(e) => patchDraft({ tags: e.target.value })} placeholder="多个标签用顿号分隔" />
                        </label>
                      </div>
                    </section>
                    <section className="standards-settings-block">
                      <h4 className="standards-settings-heading">系统关联</h4>
                      <div className="standards-domain-callout">
                        <strong>{getDomainGuide(draft.domain).title}</strong>
                        <p className="muted small">{getDomainGuide(draft.domain).summary}</p>
                      </div>
                      <StandardConfigGuide
                        compact
                        steps={
                          STANDARD_TEMPLATES.find((t) => t.domain === draft.domain && t.id !== "blank")?.linkageSteps
                        }
                        policyBundleHint={draft.policy_bundle.trim() || undefined}
                      />
                      <StandardLinkagePanel
                        policyBundle={draft.policy_bundle}
                        boundQueueKeys={draft.bound_queue_keys}
                        boundScenes={draft.bound_scenes}
                        relatedModules={draft.related_modules}
                        strategies={linkedStrategies}
                        queues={linkedQueues}
                      />
                      <StandardBindingFields
                        boundQueueKeys={draft.bound_queue_keys}
                        boundScenes={draft.bound_scenes}
                        queues={linkedQueues}
                        readOnly={readOnly}
                        onChange={(patch) => patchDraft(patch)}
                      />
                      <label>
                        <FieldLabel hintKey="policy_bundle">策略包</FieldLabel>
                        <input
                          readOnly={readOnly}
                          list="standard-policy-bundle-presets"
                          value={draft.policy_bundle}
                          onChange={(e) => patchDraft({ policy_bundle: e.target.value })}
                          placeholder="例如 demo_block_bundle"
                        />
                        <datalist id="standard-policy-bundle-presets">
                          {POLICY_BUNDLE_PRESETS.map((p) => (
                            <option key={p.value} value={p.value}>
                              {p.label}
                            </option>
                          ))}
                        </datalist>
                      </label>
                      <label>
                        <FieldLabel hintKey="successor_standard_key">替代标准</FieldLabel>
                        <input
                          readOnly={readOnly}
                          value={draft.successor_standard_key}
                          onChange={(e) => patchDraft({ successor_standard_key: e.target.value })}
                          placeholder="废止后填写对方 standard_key"
                        />
                        {successorTarget && !editing ? (
                          <button type="button" className="linkish small" onClick={() => setSelectedId(successorTarget.id)}>
                            打开替代标准 →
                          </button>
                        ) : null}
                      </label>
                      <label>
                        <FieldLabel hintKey="related_modules">关联模块</FieldLabel>
                        {readOnly ? (
                          <ModuleChips map={RELATED_MODULE_LABELS} values={draft.related_modules} />
                        ) : (
                          <ModuleMultiPicker
                            options={RELATED_MODULE_OPTIONS}
                            values={draft.related_modules}
                            onChange={(v) => patchDraft({ related_modules: v })}
                          />
                        )}
                      </label>
                      <label>
                        下次复审
                        <input type="date" readOnly={readOnly} value={draft.next_review_date} onChange={(e) => patchDraft({ next_review_date: e.target.value })} />
                      </label>
                    </section>
                  </div>
                ) : null}
              </div>
            </>
          )}
        </div>
      </div>

      <StandardQuickCreate open={wizardOpen} onClose={() => setWizardOpen(false)} onSubmit={handleQuickCreate} />
    </PageShell>
  );
}
