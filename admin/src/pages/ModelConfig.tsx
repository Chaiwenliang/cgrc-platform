import { FormEvent, useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { HelpTip, LabelWithTip, SectionTitle } from "../components/HelpTip";
import { PageShell } from "../components/PageShell";
import {
  api,
  type AppModelSlotConfig,
  type AppModelConfigResponse,
  type ModelSlotCatalogItem,
  type ModelSlotResolved,
} from "../api/client";
import { useAppContext } from "../context";
import {
  configFromSlotMode,
  MODEL_FIELD_HINTS,
  MODEL_PIPELINE_LABELS,
  MODEL_PIPELINE_TIPS,
  MODEL_SLOT_HINTS,
  MODEL_SLOT_MODE_OPTIONS,
  MODEL_SLOT_MODE_SHORT,
  MODEL_SLOT_OFF_HINTS,
  mergeModelCatalog,
  modeLabel,
  modelLabelFor,
  previewEffectiveSlot,
  slotModeFromConfig,
  validateModelOverrides,
  type ModelSlotMode,
} from "../lib/model-labels";

const DEFAULT_SLOT: AppModelSlotConfig = {
  enabled: false,
  use_platform_default: true,
  base_url: "",
  model: "",
  timeout_seconds: undefined,
};

function emptyOverrides(keys: string[]): Record<string, AppModelSlotConfig> {
  return Object.fromEntries(keys.map((key) => [key, { ...DEFAULT_SLOT }]));
}

function ModelFieldLabel({ children, tip }: { children: ReactNode; tip: string }) {
  return <LabelWithTip tip={tip}>{children}</LabelWithTip>;
}

function ModeTiles({ mode, onChange }: { mode: ModelSlotMode; onChange: (m: ModelSlotMode) => void }) {
  return (
    <div className="model-mode-tiles" role="radiogroup" aria-label="接入方式">
      {MODEL_SLOT_MODE_OPTIONS.map((opt) => (
        <label key={opt.value} className={`model-mode-tile${mode === opt.value ? " is-selected" : ""}`}>
          <input type="radio" name="slot-mode" checked={mode === opt.value} onChange={() => onChange(opt.value)} />
          <span className="model-mode-tile-body">
            <span className="model-mode-tile-label">{opt.label}</span>
            <span className="model-mode-tile-hint">{opt.hint}</span>
          </span>
        </label>
      ))}
    </div>
  );
}

function SlotOverview({
  catalog,
  overrides,
  platformDefaults,
}: {
  catalog: ModelSlotCatalogItem[];
  overrides: Record<string, AppModelSlotConfig>;
  platformDefaults?: Record<string, ModelSlotResolved>;
}) {
  return (
    <div className="model-slot-overview">
      <span className="model-slot-overview-label muted small">槽位一览</span>
      <ul className="model-slot-overview-list">
        {catalog.map((slot) => {
          const mode = slotModeFromConfig(overrides[slot.key] ?? DEFAULT_SLOT);
          const preview = previewEffectiveSlot(
            mode,
            overrides[slot.key] ?? DEFAULT_SLOT,
            platformDefaults?.[slot.key],
          );
          const incomplete = mode === "custom" && Boolean(preview.warn);
          return (
            <li key={slot.key}>
              <a href={`#model-slot-${slot.key}`} className={`model-slot-overview-chip${incomplete ? " is-warn" : ""}`}>
                <span className="model-slot-overview-name">{slot.label}</span>
                <span className={`model-slot-overview-mode mode-${mode}`}>{MODEL_SLOT_MODE_SHORT[mode]}</span>
              </a>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function PlatformSlotSummary({
  slotKey,
  label,
  platform,
}: {
  slotKey: string;
  label: string;
  platform?: ModelSlotResolved & { retention_days?: number };
}) {
  if (!platform) return null;
  return (
    <tr>
      <td>{label}</td>
      <td>{platform.enabled ? "是" : "否"}</td>
      <td>
        <code className="standards-inline-code">{platform.base_url || "—"}</code>
      </td>
      <td>{platform.model || "—"}</td>
      <td>{platform.api_key_configured ? "已配置" : "未配置"}</td>
      <td>
        {slotKey === "assistant" && platform.retention_days != null ? (
          <span className="muted small">{platform.retention_days} 天</span>
        ) : (
          "—"
        )}
      </td>
      <td title={slotKey}>
        <span className="muted small">{slotKey}</span>
      </td>
    </tr>
  );
}

function SlotCard({
  slotKey,
  meta,
  override,
  platform,
  onPatch,
}: {
  slotKey: string;
  meta?: ModelSlotCatalogItem;
  override: AppModelSlotConfig;
  platform?: ModelSlotResolved & { retention_days?: number };
  onPatch: (patch: Partial<AppModelSlotConfig>) => void;
}) {
  const mode = slotModeFromConfig(override);
  const slotHint = MODEL_SLOT_HINTS[slotKey] ?? meta?.description ?? "";
  const offHint =
    MODEL_SLOT_OFF_HINTS[slotKey] ??
    (slotKey === "assistant"
      ? MODEL_SLOT_OFF_HINTS.assistant
      : "策略若设为 inherit，本槽位不会参与调用。");

  const effective = previewEffectiveSlot(mode, override, platform);
  const customIncomplete = mode === "custom" && Boolean(effective.warn);

  function setMode(next: ModelSlotMode) {
    onPatch(configFromSlotMode(next));
  }

  return (
    <fieldset
      id={`model-slot-${slotKey}`}
      className={`model-slot-fieldset${customIncomplete ? " is-incomplete" : ""}`}
    >
      <div className="model-slot-head">
        <SectionTitle as="h3" title={meta?.label ?? slotKey} tip={slotHint} />
        <span className={`badge model-slot-mode-badge mode-${mode}`}>{modeLabel(mode)}</span>
      </div>

      {slotKey === "assistant" && platform?.retention_days != null ? (
        <p className="muted small model-slot-hint-box">
          <LabelWithTip tip={MODEL_FIELD_HINTS.retention_days}>对话日志保留</LabelWithTip>
          ：平台默认 {platform.retention_days} 天（config.yaml，App 不可覆盖）
        </p>
      ) : null}

      <div className="model-mode-block">
        <ModeTiles mode={mode} onChange={setMode} />
      </div>

      <div className={`model-effective-preview${effective.warn ? " has-warn" : ""}`}>
        <span className="model-effective-label">保存后将生效</span>
        <p className="model-effective-summary">{effective.summary}</p>
        {effective.warn ? <p className="model-slot-warn">{effective.warn}</p> : null}
      </div>

      {mode === "custom" ? (
        <div className="model-custom-panel">
          <div className="form-row-2 model-custom-fields">
            <label>
              <ModelFieldLabel tip={MODEL_FIELD_HINTS.base_url}>
                API 地址 <span className="model-required-tag">必填</span>
              </ModelFieldLabel>
              <input
                value={override.base_url ?? ""}
                onChange={(e) => onPatch({ base_url: e.target.value })}
                placeholder="http://llm.internal/v1"
                className={!override.base_url?.trim() ? "input-warn" : ""}
                required
              />
            </label>
            <label>
              <ModelFieldLabel tip={MODEL_FIELD_HINTS.model}>
                模型名 <span className="model-required-tag">必填</span>
              </ModelFieldLabel>
              <input
                value={override.model ?? ""}
                onChange={(e) => onPatch({ model: e.target.value })}
                placeholder="gpt-4o-mini"
                className={!override.model?.trim() ? "input-warn" : ""}
                required
              />
            </label>
            <label>
              <ModelFieldLabel tip={MODEL_FIELD_HINTS.timeout_seconds}>
                超时（秒） <span className="model-optional-tag">可选</span>
              </ModelFieldLabel>
              <input
                type="number"
                min={5}
                max={300}
                placeholder={platform?.timeout_seconds ? String(platform.timeout_seconds) : "30"}
                value={override.timeout_seconds ?? ""}
                onChange={(e) =>
                  onPatch({
                    timeout_seconds: e.target.value ? Number(e.target.value) : undefined,
                  })
                }
              />
            </label>
          </div>
        </div>
      ) : null}

      {mode === "off" ? <p className="muted small model-slot-hint-box">{offHint}</p> : null}
    </fieldset>
  );
}

/** 治理助手放首位，避免长页面向下滚动时找不到 */
const PIPELINE_ORDER = ["assistant", "content", "appeal"] as const;

export function ModelConfigPage() {
  const { appId, operatorProfile } = useAppContext();
  const canManage = Boolean(operatorProfile?.permission_flags.manage_apps);
  const [catalog, setCatalog] = useState<ModelSlotCatalogItem[]>([]);
  const [data, setData] = useState<AppModelConfigResponse | null>(null);
  const [overrides, setOverrides] = useState<Record<string, AppModelSlotConfig>>({});
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [platformOpen, setPlatformOpen] = useState(false);

  const slotKeys = useMemo(() => catalog.map((s) => s.key), [catalog]);

  const slotLabelMap = useMemo(
    () => Object.fromEntries(catalog.map((s) => [s.key, s.label])),
    [catalog],
  );

  const applyAppConfig = useCallback(
    (cfg: AppModelConfigResponse, keys: string[]) => {
      setData(cfg);
      const next = emptyOverrides(keys);
      for (const key of keys) {
        next[key] = { ...DEFAULT_SLOT, ...(cfg.app_overrides[key] ?? {}) };
      }
      setOverrides(next);
    },
    [],
  );

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const cat = await api.getModelCatalog();
        if (cancelled) return;
        const merged = mergeModelCatalog(cat.slots);
        setCatalog(merged);
      } catch (e) {
        if (cancelled) return;
        setCatalog(mergeModelCatalog([]));
        setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const loadAppConfig = useCallback(async () => {
    if (!appId || !slotKeys.length) return;
    setError(null);
    try {
      const cfg = await api.getAppModelConfig(appId);
      applyAppConfig(cfg, slotKeys);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, slotKeys, applyAppConfig]);

  useEffect(() => {
    void loadAppConfig();
  }, [loadAppConfig]);

  const slotsByPipeline = useMemo(() => {
    const groups: Record<string, string[]> = {};
    for (const slot of catalog) {
      const pipeline = slot.pipeline || "content";
      groups[pipeline] = groups[pipeline] ?? [];
      groups[pipeline].push(slot.key);
    }
    return groups;
  }, [catalog]);

  const validationError = useMemo(
    () => validateModelOverrides(overrides, slotLabelMap),
    [overrides, slotLabelMap],
  );

  if (!canManage) {
    return <p className="muted">需要 App 管理权限才能配置模型接口。</p>;
  }

  function slotMeta(key: string) {
    return catalog.find((s) => s.key === key);
  }

  function patchSlot(key: string, patch: Partial<AppModelSlotConfig>) {
    setOverrides((prev) => ({ ...prev, [key]: { ...prev[key], ...patch } }));
    setSaved(false);
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!appId) return;
    const vErr = validateModelOverrides(overrides, slotLabelMap);
    if (vErr) {
      setError(vErr);
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const resp = await api.updateAppModelConfig(appId, overrides);
      setData(resp);
      setSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  function renderPipelineGroup(pipeline: string) {
    const keys = slotsByPipeline[pipeline] ?? [];
    if (!keys.length) return null;
    const title = modelLabelFor(MODEL_PIPELINE_LABELS, pipeline);
    const tip = MODEL_PIPELINE_TIPS[pipeline] ?? "";
    return (
      <section key={pipeline} className="model-pipeline-group">
        <SectionTitle as="h2" title={`${title}链路`} tip={tip} />
        {keys.map((key) => (
          <SlotCard
            key={key}
            slotKey={key}
            meta={slotMeta(key)}
            override={overrides[key] ?? { ...DEFAULT_SLOT }}
            platform={data?.platform_defaults[key] as (ModelSlotResolved & { retention_days?: number }) | undefined}
            onPatch={(patch) => patchSlot(key, patch)}
          />
        ))}
      </section>
    );
  }

  return (
    <PageShell className="page-stack" title="模型配置" tip={MODEL_FIELD_HINTS.page}>

      {!appId ? <p className="alert">请先在顶部选择接入 App。</p> : null}
      {error ? <p className="alert error">{error}</p> : null}
      {saved ? <p className="alert ok">已保存 App 级模型配置。</p> : null}

      {data && catalog.length ? (
        <section className="card model-platform-card">
          <button type="button" className="model-platform-toggle" onClick={() => setPlatformOpen((v) => !v)}>
            {platformOpen ? "收起" : "展开"} 平台默认（只读参考）
            <HelpTip text={MODEL_FIELD_HINTS.platform_defaults} ariaLabel="平台默认说明" />
          </button>
          {platformOpen ? (
            <>
              <p className="muted small model-platform-note">
                运维在 config.yaml 维护；选择「跟随平台默认」时将使用下表地址与模型。
                <span className="title-with-tip title-with-tip--inline">
                  <HelpTip text={MODEL_FIELD_HINTS.api_key} ariaLabel="API Key 说明" />
                </span>
              </p>
              <div className="table-wrap">
                <table className="model-platform-table">
                  <thead>
                    <tr>
                      <th>槽位</th>
                      <th>启用</th>
                      <th>API 地址</th>
                      <th>模型</th>
                      <th>
                        <LabelWithTip tip={MODEL_FIELD_HINTS.api_key}>API Key</LabelWithTip>
                      </th>
                      <th>
                        <LabelWithTip tip={MODEL_FIELD_HINTS.retention_days}>日志保留</LabelWithTip>
                      </th>
                      <th>Key</th>
                    </tr>
                  </thead>
                  <tbody>
                    {slotKeys.map((key) => (
                      <PlatformSlotSummary
                        key={key}
                        slotKey={key}
                        label={slotMeta(key)?.label ?? key}
                        platform={data.platform_defaults[key] as ModelSlotResolved & { retention_days?: number }}
                      />
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </section>
      ) : null}

      <form className="card form-card model-config-form" onSubmit={onSubmit}>
        <SectionTitle
          as="h2"
          title={`App 覆盖（${appId ?? "未选择"}）`}
          tip="保存后立即写入 App integration.model_endpoints；策略 inherit 读取此处生效配置。"
        />

        {catalog.length ? (
          <SlotOverview catalog={catalog} overrides={overrides} platformDefaults={data?.platform_defaults} />
        ) : null}

        {PIPELINE_ORDER.map((pipeline) => renderPipelineGroup(pipeline))}

        {validationError ? (
          <p className="alert error model-validation-banner">{validationError}</p>
        ) : null}

        <div className="form-actions">
          <button type="submit" disabled={!appId || saving || Boolean(validationError)}>
            {saving ? "保存中…" : "保存 App 模型配置"}
          </button>
        </div>
      </form>

      <p className="muted small page-desc">
        策略侧模型模式见
        <Link to="/strategies" className="text-link">
          策略管理
        </Link>
        （内容预审/质检）· App 接入见
        <Link to="/apps" className="text-link">
          App 接入
        </Link>
      </p>
    </PageShell>
  );
}
