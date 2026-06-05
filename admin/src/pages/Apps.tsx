import { FormEvent, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CollapsibleCreateSection } from "../components/CollapsibleCreateSection";
import { CollapsiblePanel } from "../components/CollapsiblePanel";
import { AppIntegrationPipelinePanel } from "../components/AppIntegrationPipelinePanel";
import { PageShell } from "../components/PageShell";
import { LabelWithTip, SectionTitle } from "../components/HelpTip";
import {
  api,
  type AppIntegrationConfig,
  type AppealMachineReviewConfig,
  type AppProduct,
  type IntegrationSpecPayload,
  type ManagedApp,
} from "../api/client";
import { useAppContext } from "../context";
import {
  APP_INTEGRATION_STEPS,
  APP_SCENE_LABELS,
  APP_STATUS_LABELS,
  DEFAULT_OPERATOR_CONSOLE,
  enabledProducts,
  formatProductScenes,
  integrationSummaryLines,
  webhookConfigured,
} from "../lib/app-integration-labels";

const SCENES = [
  { id: "post", label: "图文 post" },
  { id: "comment", label: "评论 comment" },
  { id: "ad", label: "广告 ad" },
];

const DEFAULT_PRODUCT: AppProduct = {
  product_key: "feed",
  display_name: "信息流",
  scenes: ["post"],
  enabled: true,
};

const DEFAULT_APPEAL_MACHINE: AppealMachineReviewConfig = {
  enabled: true,
  auto_reject_confidence: 0.95,
  min_reason_length: 5,
  reject_keywords: ["frivolous"],
  short_reason_route: "reject",
};

const DEFAULT_INTEGRATION: AppIntegrationConfig = {
  api_base_url: "http://127.0.0.1:8000",
  webhook_url: "",
  webhook_secret: "",
  callback_events: ["content.governance_completed"],
  checklist_completed: [],
  appeal_machine_review: { ...DEFAULT_APPEAL_MACHINE },
  operator_console: { ...DEFAULT_OPERATOR_CONSOLE },
};

function mergeIntegration(raw?: Partial<AppIntegrationConfig>): AppIntegrationConfig {
  return {
    ...DEFAULT_INTEGRATION,
    ...raw,
    appeal_machine_review: {
      ...DEFAULT_APPEAL_MACHINE,
      ...(raw?.appeal_machine_review ?? {}),
      reject_keywords: raw?.appeal_machine_review?.reject_keywords ?? DEFAULT_APPEAL_MACHINE.reject_keywords,
    },
    operator_console: {
      ...DEFAULT_OPERATOR_CONSOLE,
      ...(raw?.operator_console ?? {}),
    },
  };
}

function ProductAccessChips({ products }: { products: AppProduct[] }) {
  const list = enabledProducts(products);
  if (!list.length) {
    return <span className="muted small">未配置产品</span>;
  }
  return (
    <div className="app-product-chips">
      {list.map((p) => (
        <span key={p.product_key} className="app-product-chip" title={`product_key: ${p.product_key}`}>
          <span className="app-product-chip-name">{p.display_name}</span>
          <code className="app-product-chip-key">{p.product_key}</code>
          <span className="app-product-chip-scenes">{formatProductScenes(p.scenes)}</span>
        </span>
      ))}
    </div>
  );
}

function IntegrationStatusBadges({ item, spec }: { item: ManagedApp; spec: IntegrationSpecPayload | null }) {
  const lines = integrationSummaryLines(item, spec);
  return (
    <ul className="app-integration-badges">
      {lines.map((line) => (
        <li key={line.key}>
          <span className={`badge app-integration-badge${line.ok ? " status-active" : ""}`}>{line.label}</span>
        </li>
      ))}
    </ul>
  );
}

function IntegrationGuidePanel({ spec, defaultOpen }: { spec: IntegrationSpecPayload | null; defaultOpen: boolean }) {
  const apiBase = String(spec?.default_config.api_base_url ?? "http://127.0.0.1:8000");
  return (
    <CollapsiblePanel
      title="接入说明"
      tip="登记内容类型、词表/策略/队列链路，并配置人审与申诉运营页面及 Webhook。"
      as="h2"
      defaultOpen={defaultOpen}
      summary="4 步接入流程"
      className="app-integration-guide"
    >
      <ol className="app-integration-steps">
        {APP_INTEGRATION_STEPS.map((s) => (
          <li key={s.step} className="app-integration-step">
            <span className="app-integration-step-num">{s.step}</span>
            <div>
              <strong>{s.title}</strong>
              <p className="muted small">{s.detail}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="app-integration-guide-foot muted small">
        <span>
          默认 API 基址：<code className="standards-inline-code">{apiBase}</code>
        </span>
        <span>
          模型链路见
          <Link to="/models" className="text-link">
            模型配置
          </Link>
          · 详细 API 见页底规范表
        </span>
      </div>
    </CollapsiblePanel>
  );
}

export function AppsPage() {
  const { reloadMeta, operatorProfile } = useAppContext();
  const [items, setItems] = useState<ManagedApp[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [appKey, setAppKey] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [description, setDescription] = useState("");
  const [products, setProducts] = useState<AppProduct[]>([{ ...DEFAULT_PRODUCT }]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [integration, setIntegration] = useState<AppIntegrationConfig>(mergeIntegration());
  const [integrationSpec, setIntegrationSpec] = useState<IntegrationSpecPayload | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [specOpen, setSpecOpen] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [resp, spec] = await Promise.all([api.listApps(), api.integrationSpec()]);
      setItems(resp.items);
      setIntegrationSpec(spec);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (!operatorProfile?.permission_flags.manage_apps) {
    return <p className="muted">需要管理员权限才能录入 App。请联系平台管理员开通 admin 角色。</p>;
  }

  function updateProduct(idx: number, patch: Partial<AppProduct>) {
    setProducts((prev) => prev.map((p, i) => (i === idx ? { ...p, ...patch } : p)));
  }

  function toggleScene(idx: number, scene: string) {
    setProducts((prev) =>
      prev.map((p, i) => {
        if (i !== idx) return p;
        const scenes = p.scenes.includes(scene) ? p.scenes.filter((s) => s !== scene) : [...p.scenes, scene];
        return { ...p, scenes };
      }),
    );
  }

  function toggleCallbackEvent(event: string) {
    setIntegration((prev) => ({
      ...prev,
      callback_events: prev.callback_events.includes(event)
        ? prev.callback_events.filter((e) => e !== event)
        : [...prev.callback_events, event],
    }));
  }

  function toggleChecklistItem(item: string) {
    setIntegration((prev) => ({
      ...prev,
      checklist_completed: prev.checklist_completed.includes(item)
        ? prev.checklist_completed.filter((i) => i !== item)
        : [...prev.checklist_completed, item],
    }));
  }

  function resetForm() {
    setEditingId(null);
    setAppKey("");
    setDisplayName("");
    setDescription("");
    setProducts([{ ...DEFAULT_PRODUCT }]);
    setIntegration(mergeIntegration());
    setFormOpen(false);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      if (editingId) {
        await api.updateApp(editingId, {
          display_name: displayName.trim(),
          description: description.trim() || undefined,
          products,
          integration,
        });
        resetForm();
      } else {
        await api.createApp({
          app_key: appKey.trim(),
          display_name: displayName.trim(),
          description: description.trim() || undefined,
          products,
        });
        resetForm();
      }
      await load();
      await reloadMeta();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  function startEdit(item: ManagedApp) {
    setEditingId(item.id);
    setAppKey(item.app_key);
    setDisplayName(item.display_name);
    setDescription(item.description ?? "");
    setProducts(item.products.length ? item.products : [{ ...DEFAULT_PRODUCT }]);
    setIntegration(mergeIntegration(item.integration));
    setFormOpen(true);
  }

  async function handleDelete(id: string) {
    setError(null);
    try {
      await api.deleteApp(id);
      await load();
      await reloadMeta();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <PageShell
      className="page-stack"
      title="App 接入"
      tip="登记业务 App、内容类型（产品/场景）、治理链路与运营页面；业务侧以 app_key 调用治理 API。"
      actions={
        <button type="button" onClick={() => void load()}>
          刷新
        </button>
      }
    >
      {error ? <div className="alert error">{error}</div> : null}

      <IntegrationGuidePanel spec={integrationSpec} defaultOpen={items.length === 0} />

      <section className="card app-list-panel">
        <div className="panel-header-row">
          <SectionTitle title="已接入 App" as="h2" tip="点击「配置」编辑产品场景、Webhook 与自检清单。" />
          <span className="muted small">{items.length} 个</span>
        </div>
        <div className="table-wrap">
          <table className="apps-table">
            <thead>
              <tr>
                <th>App</th>
                <th>产品接入</th>
                <th>接入状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={4} className="muted">
                    暂无已录入 App — 请在下方「录入新 App」开始接入
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr key={item.id}>
                    <td className="app-list-app-cell">
                      <code className="standards-inline-code">{item.app_key}</code>
                      <div className="app-list-app-name">{item.display_name}</div>
                      <span className={`badge status-${item.status}`}>
                        {APP_STATUS_LABELS[item.status] ?? item.status}
                      </span>
                    </td>
                    <td className="app-list-products-cell">
                      <ProductAccessChips products={item.products ?? []} />
                    </td>
                    <td className="app-list-status-cell">
                      <IntegrationStatusBadges item={item} spec={integrationSpec} />
                      {webhookConfigured(item.integration) ? (
                        <span className="muted small app-webhook-url" title={item.integration.webhook_url}>
                          {item.integration.webhook_url}
                        </span>
                      ) : null}
                    </td>
                    <td className="actions">
                      <button type="button" onClick={() => startEdit(item)}>
                        配置
                      </button>
                      {operatorProfile.permission_flags.delete_apps ? (
                        <button type="button" className="danger" onClick={() => void handleDelete(item.id)}>
                          删除
                        </button>
                      ) : null}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      <CollapsibleCreateSection
        title={editingId ? "编辑 App / 产品配置" : "录入新 App"}
        tip="先登记 App Key 与产品场景；Webhook 与自检在创建后点「配置」完善。"
        wide
        submitLabel={editingId ? "保存配置" : "提交录入"}
        open={formOpen}
        onOpenChange={setFormOpen}
        onSubmit={handleSubmit}
      >
        <section className="user-form-section">
          <h4 className="user-form-section-title">App 基本信息</h4>
          {!editingId ? (
            <label>
              <LabelWithTip tip="全局唯一，与 API 请求 app_id 一致">App Key</LabelWithTip>
              <input value={appKey} onChange={(e) => setAppKey(e.target.value)} placeholder="app_live" required pattern="[a-z][a-z0-9_]*" />
            </label>
          ) : (
            <p className="muted">
              App Key: <code>{appKey}</code>
            </p>
          )}
          <div className="form-row-2">
            <label>
              显示名称
              <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} placeholder="直播 App" required />
            </label>
            <label>
              说明
              <input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="可选" />
            </label>
          </div>
        </section>

        <section className="user-form-section">
          <h4 className="user-form-section-title">① 内容类型（产品 / 场景）</h4>
          <p className="muted small user-form-section-desc">
            每个产品对应一组 scene；<code>POST /v1/content/submit</code> 的 scene 必须在此范围内，否则会被拒绝。
          </p>
          {products.map((product, idx) => (
            <div key={idx} className="product-block">
              <div className="form-row-2">
                <label>
                  产品 Key
                  <input
                    value={product.product_key}
                    onChange={(e) => updateProduct(idx, { product_key: e.target.value })}
                    required
                    pattern="[a-z][a-z0-9_]*"
                  />
                </label>
                <label>
                  产品名称
                  <input
                    value={product.display_name}
                    onChange={(e) => updateProduct(idx, { display_name: e.target.value })}
                    required
                  />
                </label>
              </div>
              <div className="match-tiles" role="group" aria-label="接入场景">
                {SCENES.map((s) => {
                  const selected = product.scenes.includes(s.id);
                  return (
                    <label key={s.id} className={`match-tile${selected ? " is-selected" : ""}`}>
                      <input type="checkbox" checked={selected} onChange={() => toggleScene(idx, s.id)} />
                      <span className="match-tile-body">
                        <span className="match-tile-label">{APP_SCENE_LABELS[s.id] ?? s.label}</span>
                        <code className="match-tile-key">{s.id}</code>
                      </span>
                    </label>
                  );
                })}
              </div>
            </div>
          ))}
          <button type="button" onClick={() => setProducts((p) => [...p, { product_key: "", display_name: "", scenes: ["post"], enabled: true }])}>
            + 添加产品
          </button>
        </section>

        {!editingId ? (
          <p className="muted small app-create-hint">
            创建后点击列表「配置」，完善 Webhook、事件订阅、接入自检与申诉机审路由。
          </p>
        ) : null}

        {editingId ? (
          <>
            <AppIntegrationPipelinePanel appKey={appKey} products={products} integration={integration} />

            <section className="user-form-section">
              <h4 className="user-form-section-title">② 人审逻辑与审核页面</h4>
              <p className="muted small user-form-section-desc">
                策略命中 <code>review</code> 后按「队列配置」中 review 类型队列的 match 规则路由；审核员在下方路径认领裁定。
              </p>
              <div className="form-row-2">
                <label>
                  <LabelWithTip tip="CGRC 管理端人审队列入口，默认 /reviews">审核运营页路径</LabelWithTip>
                  <input
                    value={integration.operator_console?.review_path ?? DEFAULT_OPERATOR_CONSOLE.review_path}
                    onChange={(e) =>
                      setIntegration((prev) => ({
                        ...prev,
                        operator_console: {
                          ...DEFAULT_OPERATOR_CONSOLE,
                          ...prev.operator_console,
                          review_path: e.target.value,
                        },
                      }))
                    }
                    placeholder="/reviews"
                  />
                </label>
                <label>
                  预览
                  <Link to={integration.operator_console?.review_path || "/reviews"} className="text-link app-console-preview">
                    打开审核页面 →
                  </Link>
                </label>
              </div>
              <p className="muted small">
                人审队列匹配维度见
                <Link to="/queues" className="text-link">
                  队列配置
                </Link>
                · 策略送人审规则见
                <Link to="/strategies" className="text-link">
                  策略管理
                </Link>
              </p>
              <p className="muted small app-review-path-doc">
                审核员入口：队列列表{" "}
                <code className="mono">{integration.operator_console?.review_path || "/reviews"}</code>
                ；某队列任务列表追加{" "}
                <code className="mono">?queue=review_comment</code>
                （示例：评论审核）；单条内容审核工作台为{" "}
                <code className="mono">
                  {(integration.operator_console?.review_path || "/reviews").replace(/\/$/, "")}/{"{review_id}"}?queue=review_comment
                </code>
                。评论场景建议在 submit 的 <code>content.metadata</code> 中携带{" "}
                <code>parent_biz_content_id</code> / <code>parent_scene</code> 以展示所属帖子。
              </p>
              <ul className="muted small app-console-path-doc">
                <li>
                  队列任务列表：
                  <code>
                    {(integration.operator_console?.review_path ?? DEFAULT_OPERATOR_CONSOLE.review_path).replace(/\/$/, "")}
                    ?queue=review_comment
                  </code>
                  （示例：评论审核队列）
                </li>
                <li>
                  单条内容审核工作台：
                  <code>
                    {(integration.operator_console?.review_path ?? DEFAULT_OPERATOR_CONSOLE.review_path).replace(/\/$/, "")}
                    /&#123;review_id&#125;?queue=review_comment
                  </code>
                </li>
                <li>
                  评论场景建议在 submit 的 <code>content.metadata</code> 中携带{" "}
                  <code>parent_biz_content_id</code>、<code>parent_scene</code>（默认 post），审核页将展示所属帖子。
                </li>
              </ul>
            </section>

            <section className="user-form-section">
              <h4 className="user-form-section-title">③ 申诉逻辑与申诉页面</h4>
              <p className="muted small user-form-section-desc">
                用户提交申诉后先走下方机审路由；未自动驳回则进入 appeal 类型队列，由运营在申诉页处理。
              </p>
              <div className="form-row-2">
                <label>
                  <LabelWithTip tip="CGRC 管理端申诉队列入口，默认 /appeals">申诉运营页路径</LabelWithTip>
                  <input
                    value={integration.operator_console?.appeal_path ?? DEFAULT_OPERATOR_CONSOLE.appeal_path}
                    onChange={(e) =>
                      setIntegration((prev) => ({
                        ...prev,
                        operator_console: {
                          ...DEFAULT_OPERATOR_CONSOLE,
                          ...prev.operator_console,
                          appeal_path: e.target.value,
                        },
                      }))
                    }
                    placeholder="/appeals"
                  />
                </label>
                <label>
                  预览
                  <Link to={integration.operator_console?.appeal_path || "/appeals"} className="text-link app-console-preview">
                    打开申诉页面 →
                  </Link>
                </label>
              </div>
              <fieldset className="perm-fieldset appeal-machine-fieldset">
                <legend>申诉机审路由</legend>
                <p className="muted small">达阈值可自动驳回，否则进入人工申诉队列。</p>
                <label className="checkbox-inline">
                  <input
                    type="checkbox"
                    checked={integration.appeal_machine_review?.enabled ?? true}
                    onChange={(e) =>
                      setIntegration((prev) => ({
                        ...prev,
                        appeal_machine_review: {
                          ...(prev.appeal_machine_review ?? DEFAULT_APPEAL_MACHINE),
                          enabled: e.target.checked,
                        },
                      }))
                    }
                  />
                  启用申诉机审
                </label>
                <div className="form-grid two-col">
                  <label>
                    自动驳回置信度阈值
                    <input
                      type="number"
                      min={0}
                      max={1}
                      step={0.01}
                      value={integration.appeal_machine_review?.auto_reject_confidence ?? 0.95}
                      onChange={(e) =>
                        setIntegration((prev) => ({
                          ...prev,
                          appeal_machine_review: {
                            ...(prev.appeal_machine_review ?? DEFAULT_APPEAL_MACHINE),
                            auto_reject_confidence: Number(e.target.value),
                          },
                        }))
                      }
                    />
                  </label>
                  <label>
                    最短申诉理由字数
                    <input
                      type="number"
                      min={0}
                      value={integration.appeal_machine_review?.min_reason_length ?? 5}
                      onChange={(e) =>
                        setIntegration((prev) => ({
                          ...prev,
                          appeal_machine_review: {
                            ...(prev.appeal_machine_review ?? DEFAULT_APPEAL_MACHINE),
                            min_reason_length: Number(e.target.value),
                          },
                        }))
                      }
                    />
                  </label>
                  <label>
                    过短理由处理
                    <select
                      value={integration.appeal_machine_review?.short_reason_route ?? "reject"}
                      onChange={(e) =>
                        setIntegration((prev) => ({
                          ...prev,
                          appeal_machine_review: {
                            ...(prev.appeal_machine_review ?? DEFAULT_APPEAL_MACHINE),
                            short_reason_route: e.target.value as "reject" | "human",
                          },
                        }))
                      }
                    >
                      <option value="reject">过短 → 高置信驳回</option>
                      <option value="human">过短 → 转人工</option>
                    </select>
                  </label>
                  <label>
                    关键词直拒（逗号分隔）
                    <input
                      value={(integration.appeal_machine_review?.reject_keywords ?? []).join(", ")}
                      onChange={(e) =>
                        setIntegration((prev) => ({
                          ...prev,
                          appeal_machine_review: {
                            ...(prev.appeal_machine_review ?? DEFAULT_APPEAL_MACHINE),
                            reject_keywords: e.target.value
                              .split(/[,，]/)
                              .map((s) => s.trim())
                              .filter(Boolean),
                          },
                        }))
                      }
                      placeholder="frivolous"
                    />
                  </label>
                </div>
              </fieldset>
            </section>

            <section className="user-form-section">
              <h4 className="user-form-section-title">④ Webhook 与接入自检</h4>
            <label>
              API 基址
              <input
                value={integration.api_base_url}
                onChange={(e) => setIntegration((prev) => ({ ...prev, api_base_url: e.target.value }))}
                placeholder="http://127.0.0.1:8000"
              />
            </label>
            <div className="form-row-2">
              <label>
                Webhook URL
                <input
                  value={integration.webhook_url}
                  onChange={(e) => setIntegration((prev) => ({ ...prev, webhook_url: e.target.value }))}
                  placeholder="https://biz.example.com/cgrc/webhook"
                />
              </label>
              <label>
                Webhook Secret
                <input
                  value={integration.webhook_secret}
                  onChange={(e) => setIntegration((prev) => ({ ...prev, webhook_secret: e.target.value }))}
                  placeholder="可选"
                />
              </label>
            </div>
            {integrationSpec ? (
              <>
                <div className="scene-checks">
                  <span>订阅事件：</span>
                  {integrationSpec.spec.webhook.recommended_events.map((ev) => (
                    <label key={ev} className="checkbox-inline">
                      <input
                        type="checkbox"
                        checked={integration.callback_events.includes(ev)}
                        onChange={() => toggleCallbackEvent(ev)}
                      />
                      {ev}
                    </label>
                  ))}
                </div>
                <fieldset className="perm-fieldset">
                  <legend>
                    <LabelWithTip tip="勾选表示已在业务侧确认满足该数据质量要求">接入自检清单</LabelWithTip>
                  </legend>
                  <div className="perm-grid">
                    {integrationSpec.spec.data_quality.map((item) => (
                      <label key={item} className="checkbox-inline">
                        <input
                          type="checkbox"
                          checked={integration.checklist_completed.includes(item)}
                          onChange={() => toggleChecklistItem(item)}
                        />
                        {item}
                      </label>
                    ))}
                  </div>
                </fieldset>
              </>
            ) : null}
            <div className="form-actions">
              <button type="button" onClick={resetForm}>
                取消编辑
              </button>
            </div>
          </section>
          </>
        ) : null}
      </CollapsibleCreateSection>

      {integrationSpec ? (
        <section className="card app-spec-panel">
          <button type="button" className="app-spec-toggle" onClick={() => setSpecOpen((v) => !v)}>
            {specOpen ? "收起" : "展开"} API 接入规范（CAP-16）
          </button>
          {specOpen ? (
            <>
              <SectionTitle
                title={integrationSpec.spec.title}
                as="h2"
                tip={`默认 API 基址：${String(integrationSpec.default_config.api_base_url ?? "—")}`}
              />
              <h3 className="app-spec-subtitle">内容 API</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>方法</th>
                      <th>路径</th>
                      <th>必填字段</th>
                      <th>说明</th>
                    </tr>
                  </thead>
                  <tbody>
                    {integrationSpec.spec.content_apis.map((row) => (
                      <tr key={`${row.method}-${row.path}`}>
                        <td className="mono">{row.method}</td>
                        <td className="mono">{row.path}</td>
                        <td className="mono">{row.required_fields?.join(", ") || "—"}</td>
                        <td>{row.notes ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <h3 className="app-spec-subtitle">用户 / 处罚 API</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>方法</th>
                      <th>路径</th>
                      <th>Query</th>
                      <th>说明</th>
                    </tr>
                  </thead>
                  <tbody>
                    {integrationSpec.spec.user_apis.map((row) => (
                      <tr key={`${row.method}-${row.path}`}>
                        <td className="mono">{row.method}</td>
                        <td className="mono">{row.path}</td>
                        <td className="mono">{row.query?.join(", ") || "—"}</td>
                        <td>{row.notes ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </section>
      ) : null}
    </PageShell>
  );
}
