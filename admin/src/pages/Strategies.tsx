import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CollapsibleCreateSection } from "../components/CollapsibleCreateSection";
import { CollapsiblePanel } from "../components/CollapsiblePanel";
import {
  StrategyCreateWizard,
  validateStrategyWizardStep,
  type CreateMode,
  type StrategyWizardFormState,
} from "../components/StrategyCreateWizard";
import { PageShell } from "../components/PageShell";
import { StrategyChainMini, StrategyChainPanel } from "../components/strategies/StrategyChainPanel";
import { StandardReferencesPanel } from "../components/standards/StandardReferencesPanel";
import { EnumBadge, FieldLabel } from "../components/standards/StandardUI";
import {
  api,
  type AuditLogItem,
  type GovernanceStandardListItem,
  type QueueConfig,
  type StrategyBuildConfigBody,
  type StrategyBuilderOptions,
  type StrategyImpactDetail,
  type StrategyImpactItem,
  type StrategyItem,
  type StrategyTemplate,
  type StrategyVersionItem,
  type WordlistItem,
} from "../api/client";
import { useAppContext } from "../context";
import { PAGE_TIPS } from "../lib/governance-intent";
import { DEMO_SEED_LABEL } from "../lib/demo-seed";
import { findStandardsForStrategy } from "../lib/standard-references";
import {
  formatBundleNote,
  GOVERNANCE_DECISION_LABELS,
  STRATEGY_AUDIT_ACTION_LABELS,
  STRATEGY_DOMAIN_LABELS,
  STRATEGY_FIELD_HINTS,
  STRATEGY_STATUS_LABELS,
  strategyLabelFor,
} from "../lib/strategy-labels";

type DetailTab = "config" | "versions" | "meta" | "activity";

function canActivateStrategy(status: string): boolean {
  return status === "draft" || status === "archived";
}

function parseKeywords(text: string): string[] {
  return text
    .split(/[\n,，;；]+/)
    .map((w) => w.trim())
    .filter(Boolean);
}

function parseCsvList(text: string): string[] {
  return text
    .split(/[\n,，;；]+/)
    .map((s) => s.trim())
    .filter(Boolean);
}

function buildFormBody(
  params: {
    action: string;
    priorityTier: string;
    matchSource: "keywords" | "wordlist";
    keywordsText: string;
    wordlistKey: string;
    likesThreshold: string;
    reportsThreshold: string;
    notifyEnabled: boolean;
    notifyTemplateKey: string;
    notifyMessage: string;
    scopeProducts: string;
    scopeScenes: string;
    reviewQueueKey: string;
    appealQueueKey: string;
    qcMode: string;
    preReviewMode: string;
    contentQcMode: string;
  },
  supportsNotify: boolean,
): StrategyBuildConfigBody {
  const likes = params.likesThreshold.trim() ? Number(params.likesThreshold) : undefined;
  const reports = params.reportsThreshold.trim() ? Number(params.reportsThreshold) : undefined;
  const base: StrategyBuildConfigBody = {
    action: params.action,
    priority_tier: params.priorityTier,
    likes_threshold: likes,
    reports_threshold: reports,
    notify_private_message: supportsNotify && params.notifyEnabled,
    notify_template_key: params.notifyEnabled ? params.notifyTemplateKey : undefined,
    notify_message: params.notifyEnabled ? params.notifyMessage.trim() || undefined : undefined,
  };
  const scope = {
    product_keys: parseCsvList(params.scopeProducts),
    scenes: parseCsvList(params.scopeScenes),
  };
  const disposition = {
    review_queue_key: params.reviewQueueKey.trim() || undefined,
    appeal_queue_key: params.appealQueueKey.trim() || undefined,
    qc_mode: params.qcMode,
  };
  const model_pipeline = {
    content_pre_review: { mode: params.preReviewMode, attach_to_human: true },
    content_qc: { mode: params.contentQcMode },
  };
  if (params.matchSource === "wordlist") {
    return { ...base, wordlist_key: params.wordlistKey || undefined, scope, disposition, model_pipeline };
  }
  return { ...base, keywords: parseKeywords(params.keywordsText), scope, disposition, model_pipeline };
}

export function StrategiesPage() {
  const { appId, apps, demoSeedEnabled } = useAppContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const bundleFilter = searchParams.get("bundle")?.trim() ?? "";
  const [items, setItems] = useState<StrategyItem[]>([]);
  const [impacts, setImpacts] = useState<StrategyImpactItem[]>([]);
  const [templates, setTemplates] = useState<StrategyTemplate[]>([]);
  const [builderOptions, setBuilderOptions] = useState<StrategyBuilderOptions | null>(null);
  const [wordlists, setWordlists] = useState<WordlistItem[]>([]);
  const [mode, setMode] = useState<CreateMode>("form");
  const [templateKey, setTemplateKey] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detailTab, setDetailTab] = useState<DetailTab>("config");
  const [detail, setDetail] = useState<StrategyImpactDetail | null>(null);
  const [strategyMeta, setStrategyMeta] = useState<StrategyItem | null>(null);
  const [versions, setVersions] = useState<StrategyVersionItem[]>([]);
  const [activityLogs, setActivityLogs] = useState<AuditLogItem[]>([]);
  const [metaDraft, setMetaDraft] = useState({
    owner_name: "",
    business_owner: "",
    goal_summary: "",
    expected_effect: "",
  });
  const [metaSaving, setMetaSaving] = useState(false);
  const [name, setName] = useState("");
  const [bundle, setBundle] = useState("default");
  const [action, setAction] = useState("block");
  const [priorityTier, setPriorityTier] = useState("P1");
  const [matchSource, setMatchSource] = useState<"keywords" | "wordlist">("keywords");
  const [keywordsText, setKeywordsText] = useState("spam\n违规");
  const [wordlistKey, setWordlistKey] = useState("");
  const [likesThreshold, setLikesThreshold] = useState("");
  const [reportsThreshold, setReportsThreshold] = useState("");
  const [notifyEnabled, setNotifyEnabled] = useState(false);
  const [notifyTemplateKey, setNotifyTemplateKey] = useState("disposition_block");
  const [notifyMessage, setNotifyMessage] = useState("");
  const [previewConfig, setPreviewConfig] = useState<Record<string, unknown> | null>(null);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [reviewQueues, setReviewQueues] = useState<QueueConfig[]>([]);
  const [appealQueues, setAppealQueues] = useState<QueueConfig[]>([]);
  const [standardsCatalog, setStandardsCatalog] = useState<GovernanceStandardListItem[]>([]);
  const [scopeProducts, setScopeProducts] = useState("");
  const [scopeScenes, setScopeScenes] = useState("");
  const [reviewQueueKey, setReviewQueueKey] = useState("");
  const [appealQueueKey, setAppealQueueKey] = useState("");
  const [preReviewMode, setPreReviewMode] = useState("inherit");
  const [contentQcMode, setContentQcMode] = useState("inherit");
  const [ruleQcMode, setRuleQcMode] = useState("inherit");
  const [createStep, setCreateStep] = useState(0);
  const [createWizardError, setCreateWizardError] = useState<string | null>(null);

  const currentApp = useMemo(() => apps.find((a) => a.app_key === appId), [apps, appId]);
  const productOptions = useMemo(
    () => (currentApp?.products ?? []).map((p) => p.product_key),
    [currentApp],
  );

  const impactById = useMemo(() => new Map(impacts.map((i) => [i.strategy_id, i])), [impacts]);

  const displayedItems = useMemo(() => {
    if (!bundleFilter) return items;
    return items.filter((i) => i.bundle === bundleFilter);
  }, [items, bundleFilter]);

  useEffect(() => {
    if (bundleFilter) setBundle(bundleFilter);
  }, [bundleFilter]);

  const load = useCallback(async () => {
    if (!appId) return;
    setError(null);
    try {
      const [strategies, tpl, wl, impactList, rq, aq, stdResp] = await Promise.all([
        api.listStrategies(appId),
        api.strategyTemplates(),
        api.listWordlists(appId).catch(() => ({ items: [] as WordlistItem[] })),
        api.strategyImpactList(appId).catch(() => ({ items: [] as StrategyImpactItem[] })),
        api.listQueues(appId, "review").catch(() => ({ items: [] as QueueConfig[] })),
        api.listQueues(appId, "appeal").catch(() => ({ items: [] as QueueConfig[] })),
        api.listStandards(appId).catch(() => ({ items: [] as GovernanceStandardListItem[] })),
      ]);
      setItems(strategies.items);
      setImpacts(impactList.items);
      setTemplates(tpl.items);
      setBuilderOptions(tpl.builder_options);
      setWordlists(wl.items);
      setReviewQueues(rq.items);
      setAppealQueues(aq.items);
      setStandardsCatalog(stdResp.items);
      if (!templateKey && tpl.items[0]) setTemplateKey(tpl.items[0].template_key);
      if (!wordlistKey && wl.items[0]) setWordlistKey(wl.items[0].list_key);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, templateKey, wordlistKey]);

  useEffect(() => {
    void load();
  }, [load]);

  const contentActions = builderOptions?.content_actions ?? [];
  const selectedAction = contentActions.find((a) => a.key === action);
  const supportsNotify = selectedAction?.supports_notify ?? false;

  const wizardForm = useMemo<StrategyWizardFormState>(
    () => ({
      name,
      bundle,
      action,
      priorityTier,
      matchSource,
      keywordsText,
      wordlistKey,
      likesThreshold,
      reportsThreshold,
      scopeProducts,
      scopeScenes,
      reviewQueueKey,
      appealQueueKey,
      ruleQcMode,
      preReviewMode,
      contentQcMode,
      notifyEnabled,
      notifyTemplateKey,
      notifyMessage,
    }),
    [
      name,
      bundle,
      action,
      priorityTier,
      matchSource,
      keywordsText,
      wordlistKey,
      likesThreshold,
      reportsThreshold,
      scopeProducts,
      scopeScenes,
      reviewQueueKey,
      appealQueueKey,
      ruleQcMode,
      preReviewMode,
      contentQcMode,
      notifyEnabled,
      notifyTemplateKey,
      notifyMessage,
    ],
  );

  function patchWizardForm(patch: Partial<StrategyWizardFormState>) {
    if (patch.name !== undefined) setName(patch.name);
    if (patch.bundle !== undefined) setBundle(patch.bundle);
    if (patch.action !== undefined) setAction(patch.action);
    if (patch.priorityTier !== undefined) setPriorityTier(patch.priorityTier);
    if (patch.matchSource !== undefined) setMatchSource(patch.matchSource);
    if (patch.keywordsText !== undefined) setKeywordsText(patch.keywordsText);
    if (patch.wordlistKey !== undefined) setWordlistKey(patch.wordlistKey);
    if (patch.likesThreshold !== undefined) setLikesThreshold(patch.likesThreshold);
    if (patch.reportsThreshold !== undefined) setReportsThreshold(patch.reportsThreshold);
    if (patch.scopeProducts !== undefined) setScopeProducts(patch.scopeProducts);
    if (patch.scopeScenes !== undefined) setScopeScenes(patch.scopeScenes);
    if (patch.reviewQueueKey !== undefined) setReviewQueueKey(patch.reviewQueueKey);
    if (patch.appealQueueKey !== undefined) setAppealQueueKey(patch.appealQueueKey);
    if (patch.ruleQcMode !== undefined) setRuleQcMode(patch.ruleQcMode);
    if (patch.preReviewMode !== undefined) setPreReviewMode(patch.preReviewMode);
    if (patch.contentQcMode !== undefined) setContentQcMode(patch.contentQcMode);
    if (patch.notifyEnabled !== undefined) setNotifyEnabled(patch.notifyEnabled);
    if (patch.notifyTemplateKey !== undefined) setNotifyTemplateKey(patch.notifyTemplateKey);
    if (patch.notifyMessage !== undefined) setNotifyMessage(patch.notifyMessage);
  }

  function handleCreateModeChange(next: CreateMode) {
    setMode(next);
    setCreateStep(0);
    setCreateWizardError(null);
  }

  function buildSummaryLines(): string[] {
    const lines: string[] = [
      `名称：${name.trim() || "—"} · 策略包：${bundle.trim() || "—"}`,
      `处置：${strategyLabelFor(GOVERNANCE_DECISION_LABELS, action, action)} · 优先级：${priorityTier}`,
    ];
    if (matchSource === "keywords") {
      const kw = parseKeywords(keywordsText);
      lines.push(`匹配：关键词 ${kw.length ? kw.slice(0, 5).join("、") + (kw.length > 5 ? "…" : "") : "未填"}`);
    } else {
      lines.push(`匹配：词表 ${wordlistKey || "未选"}`);
    }
    const scopeParts: string[] = [];
    if (likesThreshold.trim()) scopeParts.push(`点赞≥${likesThreshold}`);
    if (reportsThreshold.trim()) scopeParts.push(`举报≥${reportsThreshold}`);
    if (scopeProducts.trim()) scopeParts.push(`产品 ${scopeProducts.trim()}`);
    if (scopeScenes.trim()) scopeParts.push(`场景 ${scopeScenes.trim()}`);
    lines.push(scopeParts.length ? `范围：${scopeParts.join(" · ")}` : "范围：不限制");
    const routeParts: string[] = [];
    if (reviewQueueKey) routeParts.push(`人审 ${reviewQueueKey}`);
    if (appealQueueKey) routeParts.push(`申诉 ${appealQueueKey}`);
    if (ruleQcMode !== "inherit") routeParts.push(`规则质检 ${ruleQcMode}`);
    if (preReviewMode !== "inherit") routeParts.push(`预审 ${preReviewMode}`);
    if (contentQcMode !== "inherit") routeParts.push(`质检 ${contentQcMode}`);
    lines.push(routeParts.length ? `路由：${routeParts.join(" · ")}` : "路由：平台默认");
    if (supportsNotify && notifyEnabled) {
      lines.push(`通知：${notifyTemplateKey}${notifyMessage.trim() ? "（自定义文案）" : ""}`);
    }
    return lines;
  }

  useEffect(() => {
    if (!supportsNotify) setNotifyEnabled(false);
    if (supportsNotify && !notifyTemplateKey) {
      setNotifyTemplateKey(`disposition_${action}`);
    }
  }, [action, supportsNotify, notifyTemplateKey]);

  useEffect(() => {
    if (mode !== "form") return;
    void (async () => {
      try {
        const resp = await api.buildStrategyConfig(
          buildFormBody(
            {
              action,
              priorityTier,
              matchSource,
              keywordsText,
              wordlistKey,
              likesThreshold,
              reportsThreshold,
              notifyEnabled,
              notifyTemplateKey,
              notifyMessage,
              scopeProducts,
              scopeScenes,
              reviewQueueKey,
              appealQueueKey,
              qcMode: ruleQcMode,
              preReviewMode,
              contentQcMode,
            },
            supportsNotify,
          ),
        );
        setPreviewConfig(resp.config);
      } catch {
        setPreviewConfig(null);
      }
    })();
  }, [
    mode,
    action,
    priorityTier,
    matchSource,
    keywordsText,
    wordlistKey,
    likesThreshold,
    reportsThreshold,
    notifyEnabled,
    notifyTemplateKey,
    notifyMessage,
    supportsNotify,
    scopeProducts,
    scopeScenes,
    reviewQueueKey,
    appealQueueKey,
    ruleQcMode,
    preReviewMode,
    contentQcMode,
  ]);

  async function openDetail(strategyId: string) {
    if (!appId) return;
    setSelectedId(strategyId);
    setDetail(null);
    setStrategyMeta(null);
    setVersions([]);
    setActivityLogs([]);
    try {
      const [impact, meta, ver, activity] = await Promise.all([
        api.strategyImpact(appId, strategyId),
        api.getStrategy(strategyId),
        api.listStrategyVersions(strategyId),
        api.strategyActivity(strategyId),
      ]);
      setDetail(impact);
      setStrategyMeta(meta);
      setVersions(ver.items);
      setActivityLogs(activity.items);
      setMetaDraft({
        owner_name: meta.owner_name ?? "",
        business_owner: meta.business_owner ?? "",
        goal_summary: meta.goal_summary ?? "",
        expected_effect: meta.expected_effect ?? "",
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleSeed() {
    if (!appId) return;
    setError(null);
    try {
      const r = await api.seedDemoStrategies(appId);
      alert(r.created > 0 ? `已创建 ${r.created} 条演示策略` : "演示策略已存在");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleSaveMeta() {
    if (!selectedId || !strategyMeta) return;
    if (strategyMeta.status === "active") {
      setError("生效中的策略不可改归属与目标，请先停用");
      return;
    }
    setMetaSaving(true);
    setError(null);
    try {
      const updated = await api.updateStrategy(selectedId, {
        owner_name: metaDraft.owner_name.trim() || undefined,
        business_owner: metaDraft.business_owner.trim() || undefined,
        goal_summary: metaDraft.goal_summary.trim() || undefined,
        expected_effect: metaDraft.expected_effect.trim() || undefined,
      });
      setStrategyMeta(updated);
      await load();
      const activity = await api.strategyActivity(selectedId);
      setActivityLogs(activity.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setMetaSaving(false);
    }
  }

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setCreateWizardError(null);
    const stepCount = mode === "form" ? 5 : 2;
    for (let i = 0; i < stepCount - 1; i++) {
      const stepErr = validateStrategyWizardStep(mode, i, wizardForm, templateKey, parseKeywords);
      if (stepErr) {
        setCreateStep(i);
        setCreateWizardError(stepErr);
        return;
      }
    }
    if (!name.trim()) return;
    if (mode === "template" && !selected) {
      setCreateWizardError("请选择策略模板");
      return;
    }
    try {
      let config: Record<string, unknown>;
      let domain = "content";
      if (mode === "form") {
        const built = await api.buildStrategyConfig(
          buildFormBody(
            {
              action,
              priorityTier,
              matchSource,
              keywordsText,
              wordlistKey,
              likesThreshold,
              reportsThreshold,
              notifyEnabled,
              notifyTemplateKey,
              notifyMessage,
              scopeProducts,
              scopeScenes,
              reviewQueueKey,
              appealQueueKey,
              qcMode: ruleQcMode,
              preReviewMode,
              contentQcMode,
            },
            supportsNotify,
          ),
        );
        config = built.config;
      } else if (selected) {
        config = selected.config;
        domain = selected.domain;
      } else {
        return;
      }
      await api.createStrategy({
        app_id: appId,
        domain,
        bundle,
        name: name.trim(),
        config,
      });
      setName("");
      setCreateStep(0);
      setCreateWizardError(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function runAction(id: string, actionName: "activate" | "deactivate" | "delete") {
    setBusyId(id);
    setError(null);
    try {
      if (actionName === "activate") await api.activateStrategy(id);
      else if (actionName === "deactivate") await api.deactivateStrategy(id);
      else await api.deleteStrategy(id);
      if (selectedId === id) {
        setSelectedId(null);
        setDetail(null);
        setStrategyMeta(null);
        setVersions([]);
        setActivityLogs([]);
      }
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusyId(null);
    }
  }

  const selected = templates.find((t) => t.template_key === templateKey);
  const selectedStrategy = items.find((i) => i.id === selectedId);
  const strategyStandardRefs = useMemo(
    () => (selectedStrategy ? findStandardsForStrategy(standardsCatalog, selectedStrategy) : []),
    [standardsCatalog, selectedStrategy],
  );
  const selectedImpact = useMemo(
    () => (selectedId ? impactById.get(selectedId) ?? detail : null),
    [selectedId, impactById, detail],
  );

  if (!appId) {
    return <p className="muted">请先选择接入 App。</p>;
  }

  return (
    <PageShell
      title="策略管理"
      tip={PAGE_TIPS.strategies}
      actions={
        <>
          {demoSeedEnabled ? (
            <button type="button" onClick={() => void handleSeed()}>
              {DEMO_SEED_LABEL}（策略）
            </button>
          ) : null}
          <button type="button" onClick={() => void load()}>
            刷新
          </button>
        </>
      }
    >
      {error ? <div className="alert error">{error}</div> : null}

      {bundleFilter ? (
        <div className="alert standards-bundle-filter-banner">
          正在筛选策略包 <code>{bundleFilter}</code>（{formatBundleNote(bundleFilter)}）· 共 {displayedItems.length} 条
          <button type="button" className="linkish" onClick={() => setSearchParams({})}>
            清除筛选
          </button>
        </div>
      ) : null}

      <div className="strategy-page">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>名称</th>
                <th>治理链路</th>
                <th>策略域</th>
                <th>策略包</th>
                <th>命中</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {displayedItems.length === 0 ? (
                <tr>
                  <td colSpan={7} className="muted">
                    {bundleFilter ? `策略包「${bundleFilter}」下暂无策略` : "暂无策略"}
                  </td>
                </tr>
              ) : (
                displayedItems.map((item) => {
                  const impact = impactById.get(item.id);
                  return (
                    <tr
                      key={item.id}
                      className={selectedId === item.id ? "row-selected" : "row-clickable"}
                      onClick={() => void openDetail(item.id)}
                    >
                      <td>
                        <strong>{item.name}</strong>
                        <div className="muted small">v{item.version}</div>
                      </td>
                      <td className="strategy-table-chain">
                        <StrategyChainMini strategy={item} />
                      </td>
                      <td>
                        <EnumBadge map={STRATEGY_DOMAIN_LABELS} value={item.domain} className="badge" />
                      </td>
                      <td title={item.bundle}>
                        <code className="standards-inline-code">{item.bundle}</code>
                        <div className="muted small">{formatBundleNote(item.bundle)}</div>
                      </td>
                      <td>
                        <strong>{impact?.hit_count ?? 0}</strong>
                      </td>
                      <td>
                        <EnumBadge map={STRATEGY_STATUS_LABELS} value={item.status} className={`badge status-${item.status}`} />
                      </td>
                      <td className="actions" onClick={(e) => e.stopPropagation()}>
                        {canActivateStrategy(item.status) ? (
                          <button type="button" disabled={busyId === item.id} onClick={() => void runAction(item.id, "activate")}>
                            激活
                          </button>
                        ) : null}
                        {item.status === "active" ? (
                          <button type="button" disabled={busyId === item.id} onClick={() => void runAction(item.id, "deactivate")}>
                            停用
                          </button>
                        ) : null}
                        {item.status !== "active" ? (
                          <button type="button" className="danger" disabled={busyId === item.id} onClick={() => void runAction(item.id, "delete")}>
                            删除
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {selectedId ? (
          <section className="strategy-detail-panel ui-section ui-section--default">
            {!detail || !strategyMeta ? (
              <p className="muted">加载策略详情…</p>
            ) : (
              <>
                <div className="strategy-detail-header">
                  <div>
                    <h3 className="strategy-detail-name">{selectedStrategy?.name ?? strategyMeta.name}</h3>
                    <p className="muted small">
                      v{strategyMeta.version} · {strategyLabelFor(STRATEGY_STATUS_LABELS, strategyMeta.status)} ·{" "}
                      <code className="standards-inline-code">{strategyMeta.bundle}</code>
                    </p>
                  </div>
                  <div className="toolbar strategy-detail-actions">
                    {canActivateStrategy(strategyMeta.status) ? (
                      <button type="button" disabled={busyId === strategyMeta.id} onClick={() => void runAction(strategyMeta.id, "activate")}>
                        激活
                      </button>
                    ) : null}
                    {strategyMeta.status === "active" ? (
                      <button type="button" disabled={busyId === strategyMeta.id} onClick={() => void runAction(strategyMeta.id, "deactivate")}>
                        停用
                      </button>
                    ) : null}
                    {strategyMeta.status !== "active" ? (
                      <button type="button" className="danger" disabled={busyId === strategyMeta.id} onClick={() => void runAction(strategyMeta.id, "delete")}>
                        删除
                      </button>
                    ) : null}
                    <button type="button" className="linkish" onClick={() => setSelectedId(null)}>
                      收起
                    </button>
                  </div>
                </div>

                <StrategyChainPanel
                  strategy={strategyMeta}
                  impact={selectedImpact}
                  standardRefs={strategyStandardRefs}
                  reviewQueues={reviewQueues}
                  appealQueues={appealQueues}
                />

                <div className="standards-detail-tabs strategy-detail-tabs" role="tablist">
                  {(
                    [
                      ["config", "配置明细"],
                      ["versions", "版本"],
                      ["meta", "归属目标"],
                      ["activity", "配置日志"],
                    ] as const
                  ).map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      role="tab"
                      className={detailTab === key ? "standards-detail-tab active active-tab" : "standards-detail-tab"}
                      onClick={() => setDetailTab(key)}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                {detailTab === "config" ? (
                  <div className="strategy-scope-detail">
                    {(() => {
                      const cfg = strategyMeta.config as Record<string, unknown>;
                      const scope = (cfg.scope as Record<string, unknown>) ?? {};
                      const pipe = (cfg.model_pipeline as Record<string, Record<string, unknown>>) ?? {};
                      const rules = (cfg.rules as Array<Record<string, unknown>>) ?? [];
                      const disp = (rules[0]?.disposition as Record<string, unknown>) ?? {};
                      return (
                        <>
                          <dl className="strategy-scope-dl">
                            <dt>生效产品</dt>
                            <dd>
                              {(scope.product_keys as string[])?.length
                                ? (scope.product_keys as string[]).join("、")
                                : "全部"}
                            </dd>
                            <dt>生效场景</dt>
                            <dd>
                              {(scope.scenes as string[])?.length ? (scope.scenes as string[]).join("、") : "全部"}
                            </dd>
                            <dt>人审队列</dt>
                            <dd>{String(disp.review_queue_key ?? "自动匹配")}</dd>
                            <dt>申诉队列</dt>
                            <dd>{String(disp.appeal_queue_key ?? "—")}</dd>
                            <dt>规则质检</dt>
                            <dd>{String(disp.qc_mode ?? "inherit")}</dd>
                            <dt>内容预审</dt>
                            <dd>{String(pipe.content_pre_review?.mode ?? "inherit")}</dd>
                            <dt>内容质检</dt>
                            <dd>{String(pipe.content_qc?.mode ?? "inherit")}</dd>
                            <dt>规则数</dt>
                            <dd>{detail.rule_ids.length}</dd>
                          </dl>
                          <StandardReferencesPanel matches={strategyStandardRefs} />
                          <CollapsiblePanel title="原始 JSON 配置" as="h4" defaultOpen={false} summary="高级">
                            <pre className="strategy-preview-code">{JSON.stringify(cfg, null, 2)}</pre>
                          </CollapsiblePanel>
                        </>
                      );
                    })()}
                  </div>
                ) : null}

                {detailTab === "versions" ? (
                  <div className="standards-version-list">
                    {versions.length === 0 ? (
                      <p className="muted">暂无版本快照</p>
                    ) : (
                      <ul>
                        {versions.map((v) => (
                          <li key={v.id}>
                            <strong>v{v.version_no}</strong>
                            {v.change_summary ? <span className="muted small"> · {v.change_summary}</span> : null}
                            {v.created_by ? (
                              <div className="muted small">操作人：{v.created_by}</div>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    )}
                    <p className="muted small">修改配置并保存时会自动递增版本并留存快照。</p>
                  </div>
                ) : null}

                {detailTab === "meta" ? (
                  <div className="standards-settings-block">
                    <label>
                      <FieldLabel hint={STRATEGY_FIELD_HINTS.name}>策略负责人</FieldLabel>
                      <input
                        value={metaDraft.owner_name}
                        onChange={(e) => setMetaDraft((d) => ({ ...d, owner_name: e.target.value }))}
                        disabled={strategyMeta.status === "active"}
                      />
                    </label>
                    <label>
                      业务归属
                      <input
                        value={metaDraft.business_owner}
                        onChange={(e) => setMetaDraft((d) => ({ ...d, business_owner: e.target.value }))}
                        disabled={strategyMeta.status === "active"}
                      />
                    </label>
                    <label>
                      策略目标
                      <textarea
                        rows={2}
                        value={metaDraft.goal_summary}
                        onChange={(e) => setMetaDraft((d) => ({ ...d, goal_summary: e.target.value }))}
                        disabled={strategyMeta.status === "active"}
                      />
                    </label>
                    <label>
                      预期效果
                      <textarea
                        rows={2}
                        value={metaDraft.expected_effect}
                        onChange={(e) => setMetaDraft((d) => ({ ...d, expected_effect: e.target.value }))}
                        disabled={strategyMeta.status === "active"}
                      />
                    </label>
                    {strategyMeta.status !== "active" ? (
                      <button type="button" disabled={metaSaving} onClick={() => void handleSaveMeta()}>
                        {metaSaving ? "保存中…" : "保存归属与目标"}
                      </button>
                    ) : (
                      <p className="muted small">生效中策略需先停用再编辑元数据。</p>
                    )}
                  </div>
                ) : null}

                {detailTab === "activity" ? (
                  <div className="standards-activity-list">
                    {activityLogs.length === 0 ? (
                      <p className="muted">暂无配置操作记录</p>
                    ) : (
                      <ul>
                        {activityLogs.map((log) => (
                          <li key={log.id}>
                            <strong>{strategyLabelFor(STRATEGY_AUDIT_ACTION_LABELS, log.action, log.action)}</strong>
                            <div>{log.summary}</div>
                            <div className="muted small">
                              {log.operator_name || log.operator_id || "—"} · {log.created_at?.slice(0, 19) ?? ""}
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ) : null}
              </>
            )}
          </section>
        ) : (
          <p className="muted strategy-select-hint">点击列表中的策略，下方将展示完整治理链路与运行效果。</p>
        )}
      </div>

      <CollapsibleCreateSection
        title="新建策略（draft）"
        tip="分步向导：先填必填项（基础、匹配），再按需配置范围、队列与模型；最后确认创建。"
        wide
        showSubmit={false}
        onSubmit={handleCreate}
      >
        <StrategyCreateWizard
          mode={mode}
          onModeChange={handleCreateModeChange}
          step={createStep}
          onStepChange={setCreateStep}
          stepError={createWizardError}
          onStepError={setCreateWizardError}
          form={wizardForm}
          onPatch={patchWizardForm}
          builderOptions={builderOptions}
          wordlists={wordlists}
          reviewQueues={reviewQueues}
          appealQueues={appealQueues}
          productOptions={productOptions}
          templates={templates}
          templateKey={templateKey}
          onTemplateKeyChange={setTemplateKey}
          selectedTemplate={selected}
          supportsNotify={supportsNotify}
          previewConfig={previewConfig}
          previewOpen={previewOpen}
          onPreviewOpenChange={setPreviewOpen}
          validateStep={(idx) => validateStrategyWizardStep(mode, idx, wizardForm, templateKey, parseKeywords)}
          buildSummaryLines={buildSummaryLines}
        />
      </CollapsibleCreateSection>

    </PageShell>
  );
}