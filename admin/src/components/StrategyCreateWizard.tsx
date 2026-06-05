import { Link } from "react-router-dom";
import type { ReactNode } from "react";
import { LabelWithTip, SectionTitle } from "./HelpTip";
import type {
  QueueConfig,
  StrategyBuilderOptions,
  StrategyTemplate,
  WordlistItem,
} from "../api/client";
import {
  formatBundleNote,
  formatStrategyRuleHint,
  POLICY_BUNDLE_PRESETS,
  STRATEGY_DOMAIN_LABELS,
  STRATEGY_FIELD_HINTS,
  STRATEGY_WIZARD_STEP_TIPS,
  strategyLabelFor,
} from "../lib/strategy-labels";

export type CreateMode = "form" | "template";

const SCENE_OPTIONS = ["post", "comment", "ad"];

const MODEL_MODE_OPTIONS = [
  { key: "inherit", label: "继承 App 模型配置" },
  { key: "off", label: "关闭" },
  { key: "advisory", label: "仅建议（送人审参考）" },
  { key: "enforce", label: "强制执行" },
];

const QC_MODE_OPTIONS = [
  { key: "inherit", label: "继承策略默认" },
  { key: "off", label: "不质检" },
  { key: "model", label: "模型质检" },
  { key: "human", label: "人工质检" },
  { key: "model_advisory", label: "模型建议" },
];

const FORM_STEPS = [
  { id: "basic", title: "基础与处置", required: true },
  { id: "match", title: "匹配规则", required: true },
  { id: "scope", title: "阈值与范围", required: false },
  { id: "routing", title: "队列与模型", required: false },
  { id: "confirm", title: "确认创建", required: false },
] as const;

const TEMPLATE_STEPS = [
  { id: "template", title: "模板与基础", required: true },
  { id: "confirm", title: "确认创建", required: false },
] as const;

function FieldTag({ required }: { required?: boolean }) {
  return (
    <span className={`wizard-field-tag${required ? " is-required" : " is-optional"}`}>
      {required ? "必填" : "可选"}
    </span>
  );
}

function WizardLabel({ children, tip, required }: { children: ReactNode; tip: string; required?: boolean }) {
  return (
    <span className="wizard-field-label">
      <LabelWithTip tip={tip}>{children}</LabelWithTip>
      <FieldTag required={required} />
    </span>
  );
}

function Stepper({
  steps,
  current,
  onJump,
}: {
  steps: ReadonlyArray<{ id: string; title: string; required: boolean }>;
  current: number;
  onJump: (idx: number) => void;
}) {
  return (
    <nav className="wizard-stepper" aria-label="策略配置步骤">
      <ol className="wizard-stepper-list">
        {steps.map((step, idx) => {
          const done = idx < current;
          const active = idx === current;
          return (
            <li key={step.id} className={`wizard-stepper-item${active ? " is-active" : ""}${done ? " is-done" : ""}`}>
              <button type="button" className="wizard-stepper-btn" onClick={() => onJump(idx)} disabled={idx > current + 1}>
                <span className="wizard-stepper-num">{idx + 1}</span>
                <span className="wizard-stepper-text">
                  {step.title}
                  {step.required ? <span className="wizard-stepper-req">必填</span> : null}
                </span>
              </button>
              {idx < steps.length - 1 ? <span className="wizard-stepper-line" aria-hidden /> : null}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export type StrategyWizardFormState = {
  name: string;
  bundle: string;
  action: string;
  priorityTier: string;
  matchSource: "keywords" | "wordlist";
  keywordsText: string;
  wordlistKey: string;
  likesThreshold: string;
  reportsThreshold: string;
  scopeProducts: string;
  scopeScenes: string;
  reviewQueueKey: string;
  appealQueueKey: string;
  ruleQcMode: string;
  preReviewMode: string;
  contentQcMode: string;
  notifyEnabled: boolean;
  notifyTemplateKey: string;
  notifyMessage: string;
};

type Props = {
  mode: CreateMode;
  onModeChange: (mode: CreateMode) => void;
  step: number;
  onStepChange: (step: number) => void;
  stepError: string | null;
  onStepError: (msg: string | null) => void;
  form: StrategyWizardFormState;
  onPatch: (patch: Partial<StrategyWizardFormState>) => void;
  builderOptions: StrategyBuilderOptions | null;
  wordlists: WordlistItem[];
  reviewQueues: QueueConfig[];
  appealQueues: QueueConfig[];
  productOptions: string[];
  templates: StrategyTemplate[];
  templateKey: string;
  onTemplateKeyChange: (key: string) => void;
  selectedTemplate?: StrategyTemplate;
  supportsNotify: boolean;
  previewConfig: Record<string, unknown> | null;
  previewOpen: boolean;
  onPreviewOpenChange: (open: boolean) => void;
  validateStep: (stepIndex: number) => string | null;
  buildSummaryLines: () => string[];
};

export function StrategyCreateWizard(props: Props) {
  const {
    mode,
    onModeChange,
    step,
    onStepChange,
    stepError,
    onStepError,
    form,
    onPatch,
    builderOptions,
    wordlists,
    reviewQueues,
    appealQueues,
    productOptions,
    templates,
    templateKey,
    onTemplateKeyChange,
    selectedTemplate,
    supportsNotify,
    previewConfig,
    previewOpen,
    onPreviewOpenChange,
    validateStep,
    buildSummaryLines,
  } = props;

  const steps = mode === "form" ? FORM_STEPS : TEMPLATE_STEPS;
  const current = steps[step] ?? steps[0];
  const stepTip = STRATEGY_WIZARD_STEP_TIPS[current.id as keyof typeof STRATEGY_WIZARD_STEP_TIPS] ?? "";

  const contentActions = builderOptions?.content_actions ?? [];
  const priorityTiers = builderOptions?.priority_tiers ?? [
    { tier: "P0", label: "P0 最高", priority: 1 },
    { tier: "P1", label: "P1 高", priority: 10 },
    { tier: "P2", label: "P2 中", priority: 50 },
    { tier: "P3", label: "P3 低", priority: 100 },
  ];
  const notifyTemplates = builderOptions?.notify_templates ?? [];

  function goNext() {
    const err = validateStep(step);
    if (err) {
      onStepError(err);
      return;
    }
    onStepError(null);
    onStepChange(Math.min(step + 1, steps.length - 1));
  }

  function goBack() {
    onStepError(null);
    onStepChange(Math.max(step - 1, 0));
  }

  function jumpTo(idx: number) {
    if (idx <= step + 1) {
      onStepError(null);
      onStepChange(idx);
    }
  }

  return (
    <>
      <div className="toolbar wizard-mode-tabs" style={{ marginBottom: "0.75rem" }}>
        <button type="button" className={mode === "form" ? "active-tab" : ""} onClick={() => onModeChange("form")}>
          分步表单（推荐）
        </button>
        <button type="button" className={mode === "template" ? "active-tab" : ""} onClick={() => onModeChange("template")}>
          代码模板
        </button>
      </div>

      <Stepper steps={steps} current={step} onJump={jumpTo} />

      <section className="wizard-step-panel">
        <SectionTitle as="h4" title={current.title} tip={stepTip} />
        {stepError ? <p className="alert error wizard-step-error">{stepError}</p> : null}

        {mode === "form" && current.id === "basic" ? (
          <div className="wizard-step-body">
            <label>
              <WizardLabel tip={STRATEGY_FIELD_HINTS.name} required>
                策略名称
              </WizardLabel>
              <input
                value={form.name}
                onChange={(e) => onPatch({ name: e.target.value })}
                placeholder="例如 block-spam-keywords"
                required
              />
            </label>
            <label>
              <WizardLabel tip={STRATEGY_FIELD_HINTS.bundle} required>
                策略包
              </WizardLabel>
              <input
                list="policy-bundle-presets-wizard"
                value={form.bundle}
                onChange={(e) => onPatch({ bundle: e.target.value })}
                placeholder="default"
                required
              />
              <datalist id="policy-bundle-presets-wizard">
                {POLICY_BUNDLE_PRESETS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </datalist>
              {form.bundle.trim() ? (
                <span className="muted small standards-field-hint">{formatBundleNote(form.bundle.trim())}</span>
              ) : null}
            </label>
            <div className="form-row-2">
              <label>
                <WizardLabel tip={STRATEGY_FIELD_HINTS.action} required>
                  处置动作
                </WizardLabel>
                <select value={form.action} onChange={(e) => onPatch({ action: e.target.value })}>
                  {contentActions.map((a) => (
                    <option key={a.key} value={a.key}>
                      {a.label}（{a.key}）
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <WizardLabel tip={STRATEGY_FIELD_HINTS.priority_tier} required>
                  优先级分级
                </WizardLabel>
                <select value={form.priorityTier} onChange={(e) => onPatch({ priorityTier: e.target.value })} required>
                  {priorityTiers.map((t) => (
                    <option key={t.tier} value={t.tier}>
                      {t.label}（数值 {t.priority}）
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>
        ) : null}

        {mode === "form" && current.id === "match" ? (
          <div className="wizard-step-body">
            <label>
              <WizardLabel tip={STRATEGY_FIELD_HINTS.match_source} required>
                匹配来源
              </WizardLabel>
              <select
                value={form.matchSource}
                onChange={(e) => onPatch({ matchSource: e.target.value as "keywords" | "wordlist" })}
              >
                {(builderOptions?.match_sources ?? [
                  { key: "keywords", label: "手动关键词" },
                  { key: "wordlist", label: "引用词表" },
                ]).map((s) => (
                  <option key={s.key} value={s.key}>
                    {s.label}（{s.key}）
                  </option>
                ))}
              </select>
            </label>
            {form.matchSource === "keywords" ? (
              <label>
                <WizardLabel tip="每行一个关键词，命中任一即触发规则" required>
                  关键词
                </WizardLabel>
                <textarea
                  className="code-input"
                  rows={5}
                  value={form.keywordsText}
                  onChange={(e) => onPatch({ keywordsText: e.target.value })}
                  placeholder={"spam\n违规词"}
                />
              </label>
            ) : (
              <label>
                <WizardLabel tip="引用词库管理中已创建的 list_key" required>
                  词表
                </WizardLabel>
                {wordlists.length === 0 ? (
                  <p className="muted small">
                    暂无词表，请先在
                    <Link to="/wordlists" className="text-link">
                      词库管理
                    </Link>
                    创建。
                  </p>
                ) : (
                  <select value={form.wordlistKey} onChange={(e) => onPatch({ wordlistKey: e.target.value })}>
                    {wordlists.map((w) => (
                      <option key={w.id} value={w.list_key}>
                        {w.display_name} ({w.list_key})
                      </option>
                    ))}
                  </select>
                )}
              </label>
            )}
          </div>
        ) : null}

        {mode === "form" && current.id === "scope" ? (
          <div className="wizard-step-body">
            <p className="muted small wizard-step-hint">本步全部可选；留空表示该维度不限制。</p>
            <div className="form-row-2">
              <label>
                <WizardLabel tip={STRATEGY_FIELD_HINTS.likes_threshold}>点赞数 ≥</WizardLabel>
                <input
                  type="number"
                  min={0}
                  placeholder="不限制"
                  value={form.likesThreshold}
                  onChange={(e) => onPatch({ likesThreshold: e.target.value })}
                />
              </label>
              <label>
                <WizardLabel tip={STRATEGY_FIELD_HINTS.reports_threshold}>举报数 ≥</WizardLabel>
                <input
                  type="number"
                  min={0}
                  placeholder="不限制"
                  value={form.reportsThreshold}
                  onChange={(e) => onPatch({ reportsThreshold: e.target.value })}
                />
              </label>
            </div>
            <label>
              <WizardLabel tip="逗号分隔 product_key；留空=全部产品">生效产品</WizardLabel>
              <input
                value={form.scopeProducts}
                onChange={(e) => onPatch({ scopeProducts: e.target.value })}
                placeholder={productOptions.length ? productOptions.join(", ") : "feed"}
                list="strategy-product-keys-wizard"
              />
              <datalist id="strategy-product-keys-wizard">
                {productOptions.map((k) => (
                  <option key={k} value={k} />
                ))}
              </datalist>
            </label>
            <label>
              <WizardLabel tip="逗号分隔 scene；留空=全部场景">生效场景</WizardLabel>
              <input
                value={form.scopeScenes}
                onChange={(e) => onPatch({ scopeScenes: e.target.value })}
                placeholder={SCENE_OPTIONS.join(", ")}
              />
            </label>
          </div>
        ) : null}

        {mode === "form" && current.id === "routing" ? (
          <div className="wizard-step-body">
            <p className="muted small wizard-step-hint">队列留空则按「队列配置」中的匹配规则自动路由。</p>
            <label>
              <WizardLabel tip="送人审时优先进入的 review 队列">人审队列</WizardLabel>
              <select value={form.reviewQueueKey} onChange={(e) => onPatch({ reviewQueueKey: e.target.value })}>
                <option value="">自动匹配</option>
                {reviewQueues.map((q) => (
                  <option key={q.id} value={q.queue_key}>
                    {q.display_name} ({q.queue_key})
                  </option>
                ))}
              </select>
            </label>
            <label>
              <WizardLabel tip="处罚/申诉场景可选指定 appeal 队列">申诉队列</WizardLabel>
              <select value={form.appealQueueKey} onChange={(e) => onPatch({ appealQueueKey: e.target.value })}>
                <option value="">不指定</option>
                {appealQueues.map((q) => (
                  <option key={q.id} value={q.queue_key}>
                    {q.display_name} ({q.queue_key})
                  </option>
                ))}
              </select>
            </label>
            <div className="form-row-2">
              <label>
                <WizardLabel tip="本规则命中后的质检方式">规则质检模式</WizardLabel>
                <select value={form.ruleQcMode} onChange={(e) => onPatch({ ruleQcMode: e.target.value })}>
                  {QC_MODE_OPTIONS.map((o) => (
                    <option key={o.key} value={o.key}>
                      {o.label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                <WizardLabel tip="送人审前的模型预审；inherit 读取 App 模型配置">内容预审</WizardLabel>
                <select value={form.preReviewMode} onChange={(e) => onPatch({ preReviewMode: e.target.value })}>
                  {MODEL_MODE_OPTIONS.map((o) => (
                    <option key={o.key} value={o.key}>
                      {o.label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label>
              <WizardLabel tip="策略级内容质检默认模式">内容质检</WizardLabel>
              <select value={form.contentQcMode} onChange={(e) => onPatch({ contentQcMode: e.target.value })}>
                {QC_MODE_OPTIONS.map((o) => (
                  <option key={o.key} value={o.key}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <p className="muted small">
              模型接口见
              <Link to="/models" className="text-link">
                模型配置
              </Link>
            </p>
          </div>
        ) : null}

        {mode === "form" && current.id === "confirm" ? (
          <div className="wizard-step-body">
            {supportsNotify ? (
              <section className={`strategy-toggle-card${form.notifyEnabled ? " is-open" : ""}`}>
                <label className="strategy-toggle-row">
                  <input
                    type="checkbox"
                    checked={form.notifyEnabled}
                    onChange={(e) => onPatch({ notifyEnabled: e.target.checked })}
                  />
                  <span className="strategy-toggle-copy">
                    <span className="strategy-toggle-title">处置后发送私信通知</span>
                    <FieldTag />
                  </span>
                </label>
                {form.notifyEnabled ? (
                  <div className="strategy-toggle-body">
                    <label>
                      <WizardLabel tip={STRATEGY_FIELD_HINTS.notify_template_key}>通知模板</WizardLabel>
                      <select
                        value={form.notifyTemplateKey}
                        onChange={(e) => onPatch({ notifyTemplateKey: e.target.value })}
                      >
                        {notifyTemplates.map((t) => (
                          <option key={t.key} value={t.key}>
                            {t.label}（{t.key}）
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      <WizardLabel tip="留空使用模板默认文案">通知文案</WizardLabel>
                      <input
                        value={form.notifyMessage}
                        onChange={(e) => onPatch({ notifyMessage: e.target.value })}
                        placeholder="您的内容因违规已被处理…"
                      />
                    </label>
                  </div>
                ) : null}
              </section>
            ) : (
              <p className="strategy-hint-card muted small">当前处置动作不支持私信推送。</p>
            )}

            <div className="wizard-summary-card">
              <h5>配置摘要</h5>
              <ul>
                {buildSummaryLines().map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </div>

            {previewConfig ? (
              <section className="strategy-preview-panel">
                <button
                  type="button"
                  className="strategy-preview-head"
                  onClick={() => onPreviewOpenChange(!previewOpen)}
                  aria-expanded={previewOpen}
                >
                  <span>JSON 配置预览</span>
                  <span className="strategy-preview-chevron">{previewOpen ? "收起 ▾" : "展开 ▸"}</span>
                </button>
                {previewOpen ? (
                  <pre className="strategy-preview-code">{JSON.stringify(previewConfig, null, 2)}</pre>
                ) : null}
              </section>
            ) : null}
          </div>
        ) : null}

        {mode === "template" && current.id === "template" ? (
          <div className="wizard-step-body">
            <label>
              <WizardLabel tip={STRATEGY_FIELD_HINTS.name} required>
                策略名称
              </WizardLabel>
              <input value={form.name} onChange={(e) => onPatch({ name: e.target.value })} required />
            </label>
            <label>
              <WizardLabel tip={STRATEGY_FIELD_HINTS.bundle} required>
                策略包
              </WizardLabel>
              <input
                list="policy-bundle-presets-wizard-t"
                value={form.bundle}
                onChange={(e) => onPatch({ bundle: e.target.value })}
                required
              />
              <datalist id="policy-bundle-presets-wizard-t">
                {POLICY_BUNDLE_PRESETS.map((p) => (
                  <option key={p.value} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </datalist>
            </label>
            <label>
              <WizardLabel tip={STRATEGY_WIZARD_STEP_TIPS.template} required>
                策略模板
              </WizardLabel>
              <select value={templateKey} onChange={(e) => onTemplateKeyChange(e.target.value)}>
                {templates.map((t) => (
                  <option key={t.template_key} value={t.template_key}>
                    {t.name} · {strategyLabelFor(STRATEGY_DOMAIN_LABELS, t.domain)}（{t.domain}）
                  </option>
                ))}
              </select>
            </label>
            {selectedTemplate ? (
              <>
                <p className="muted small">{selectedTemplate.description}</p>
                <p className="muted small strategy-template-core-hint">
                  规则预览：
                  {formatStrategyRuleHint(
                    (selectedTemplate.config?.rules as Array<{ action?: string; priority_tier?: string }>)?.[0],
                  ) || "—"}
                </p>
              </>
            ) : null}
          </div>
        ) : null}

        {mode === "template" && current.id === "confirm" ? (
          <div className="wizard-step-body">
            <div className="wizard-summary-card">
              <h5>即将创建</h5>
              <ul>
                <li>
                  名称：{form.name || "—"} · 策略包：{form.bundle || "—"}
                </li>
                <li>模板：{selectedTemplate?.name ?? templateKey}</li>
                <li>
                  域：{selectedTemplate ? strategyLabelFor(STRATEGY_DOMAIN_LABELS, selectedTemplate.domain) : "—"}
                </li>
              </ul>
            </div>
            {selectedTemplate ? (
              <pre className="strategy-preview-code">{JSON.stringify(selectedTemplate.config, null, 2)}</pre>
            ) : null}
          </div>
        ) : null}
      </section>

      <div className="wizard-nav form-actions">
        {step > 0 ? (
          <button type="button" onClick={goBack}>
            上一步
          </button>
        ) : (
          <span />
        )}
        {step < steps.length - 1 ? (
          <button type="button" className="wizard-nav-primary" onClick={goNext}>
            下一步
          </button>
        ) : (
          <button type="submit" className="wizard-nav-primary">
            创建策略（draft）
          </button>
        )}
      </div>
    </>
  );
}

export function validateStrategyWizardStep(
  mode: CreateMode,
  stepIndex: number,
  form: StrategyWizardFormState,
  templateKey: string,
  parseKeywords: (text: string) => string[],
): string | null {
  if (mode === "template") {
    if (stepIndex === 0) {
      if (!form.name.trim()) return "请填写策略名称";
      if (!form.bundle.trim()) return "请填写策略包";
      if (!templateKey) return "请选择策略模板";
    }
    return null;
  }
  if (stepIndex === 0) {
    if (!form.name.trim()) return "请填写策略名称";
    if (!form.bundle.trim()) return "请填写策略包";
    if (!form.action) return "请选择处置动作";
    if (!form.priorityTier) return "请选择优先级分级（P0–P3）";
  }
  if (stepIndex === 1) {
    if (form.matchSource === "keywords" && !parseKeywords(form.keywordsText).length) {
      return "请填写至少一个匹配关键词";
    }
    if (form.matchSource === "wordlist" && !form.wordlistKey) {
      return "请选择引用的词表";
    }
  }
  return null;
}
