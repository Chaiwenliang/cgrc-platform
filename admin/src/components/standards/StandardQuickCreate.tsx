import { FormEvent, useMemo, useState } from "react";
import { ChipPicker, FieldLabel, TechKey } from "./StandardUI";
import { StandardConfigGuide } from "./StandardConfigGuide";
import { STANDARD_CATEGORY_OPTIONS, STANDARD_DOMAIN_OPTIONS } from "../../lib/standard-labels";
import {
  STANDARD_TEMPLATES,
  composeRuleContent,
  emptySectionValues,
  getDomainGuide,
  getStandardTemplate,
  validateRuleSections,
} from "../../lib/standard-templates";
import { suggestStandardKey } from "../../lib/standard-utils";

export type QuickCreatePayload = {
  standard_key: string;
  title: string;
  domain: string;
  category?: string;
  owner_name?: string;
  business_owner?: string;
  policy_bundle?: string;
  related_modules?: string[];
  rule_content?: string;
  requirement_summary?: string;
  expected_effect?: string;
  effective_from?: string;
  meeting_title?: string;
  effect_metric?: string;
  effect_target?: string;
};

type Props = {
  open: boolean;
  onClose: () => void;
  onSubmit: (payload: QuickCreatePayload) => Promise<void>;
};

const STEP_LABELS = ["选择类型", "规则配置", "确认创建"];

export function StandardQuickCreate({ open, onClose, onSubmit }: Props) {
  const [step, setStep] = useState(0);
  const [stepError, setStepError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [templateId, setTemplateId] = useState("review_decision");
  const [title, setTitle] = useState("");
  const [domain, setDomain] = useState("review_ops");
  const [category, setCategory] = useState("policy");
  const [ownerName, setOwnerName] = useState("");
  const [businessOwner, setBusinessOwner] = useState("");
  const [policyBundle, setPolicyBundle] = useState("");
  const [sectionValues, setSectionValues] = useState<Record<string, string>>(() =>
    emptySectionValues(getStandardTemplate("review_decision").ruleSections),
  );
  const [requirementSummary, setRequirementSummary] = useState(
    () => getStandardTemplate("review_decision").requirement_summary,
  );
  const [expectedEffect, setExpectedEffect] = useState(
    () => getStandardTemplate("review_decision").expected_effect,
  );
  const [withMeeting, setWithMeeting] = useState(false);
  const [meetingTitle, setMeetingTitle] = useState("标准评审会");
  const [withEffect, setWithEffect] = useState(true);
  const [effectMetric, setEffectMetric] = useState(
    () => getStandardTemplate("review_decision").effect_metric ?? "",
  );
  const [effectTarget, setEffectTarget] = useState(
    () => getStandardTemplate("review_decision").effect_target ?? "",
  );
  const [effectiveFrom, setEffectiveFrom] = useState("");

  const template = useMemo(() => getStandardTemplate(templateId), [templateId]);
  const domainGuide = useMemo(() => getDomainGuide(domain), [domain]);
  const previewKey = useMemo(() => suggestStandardKey(title), [title]);
  const composedRule = useMemo(
    () => composeRuleContent(template.ruleSections, sectionValues),
    [template.ruleSections, sectionValues],
  );

  if (!open) return null;

  function applyTemplate(id: string) {
    const t = getStandardTemplate(id);
    setTemplateId(id);
    setDomain(t.domain);
    setCategory(t.category);
    setSectionValues(emptySectionValues(t.ruleSections));
    if (!title.trim() || title === getStandardTemplate(templateId).titleExample) {
      setTitle("");
    }
    if (t.requirement_summary) setRequirementSummary(t.requirement_summary);
    if (t.expected_effect) setExpectedEffect(t.expected_effect);
    if (t.effect_metric) {
      setEffectMetric(t.effect_metric);
      setWithEffect(true);
    }
    if (t.effect_target) setEffectTarget(t.effect_target);
    setStepError(null);
  }

  function reset() {
    setStep(0);
    setStepError(null);
    setTemplateId("review_decision");
    setTitle("");
    setDomain("review_ops");
    setCategory("policy");
    setOwnerName("");
    setBusinessOwner("");
    setPolicyBundle("");
    setSectionValues(emptySectionValues(getStandardTemplate("review_decision").ruleSections));
    setRequirementSummary(getStandardTemplate("review_decision").requirement_summary);
    setExpectedEffect(getStandardTemplate("review_decision").expected_effect);
    setWithMeeting(false);
    setMeetingTitle("标准评审会");
    setWithEffect(true);
    setEffectMetric(getStandardTemplate("review_decision").effect_metric ?? "");
    setEffectTarget(getStandardTemplate("review_decision").effect_target ?? "");
    setEffectiveFrom("");
  }

  function patchSection(key: string, value: string) {
    setSectionValues((prev) => ({ ...prev, [key]: value }));
  }

  function tryNext(fromStep: number) {
    setStepError(null);
    if (fromStep === 0) {
      if (!title.trim()) {
        setStepError("请填写标准名称");
        return;
      }
      setStep(1);
      return;
    }
    if (fromStep === 1) {
      const err = validateRuleSections(template.ruleSections, sectionValues);
      if (err) {
        setStepError(err);
        return;
      }
      setStep(2);
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const err = validateRuleSections(template.ruleSections, sectionValues);
    if (err) {
      setStepError(err);
      setStep(1);
      return;
    }
    setBusy(true);
    try {
      await onSubmit({
        standard_key: previewKey,
        title: title.trim(),
        domain,
        category,
        owner_name: ownerName.trim() || undefined,
        business_owner: businessOwner.trim() || undefined,
        policy_bundle: policyBundle.trim() || undefined,
        related_modules: template.related_modules.length ? template.related_modules : undefined,
        rule_content: composedRule || undefined,
        requirement_summary: requirementSummary.trim() || undefined,
        expected_effect: expectedEffect.trim() || undefined,
        effective_from: effectiveFrom || undefined,
        meeting_title: withMeeting ? meetingTitle.trim() || "评审会" : undefined,
        effect_metric: withEffect ? effectMetric.trim() || undefined : undefined,
        effect_target: withEffect ? effectTarget.trim() || undefined : undefined,
      });
      reset();
      onClose();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="standards-modal-backdrop" onClick={onClose} role="presentation">
      <form
        className="standards-modal panel standards-quick-create-modal"
        onClick={(e) => e.stopPropagation()}
        onSubmit={(e) => void handleSubmit(e)}
      >
        <div className="standards-modal-head">
          <div>
            <h2>快速新建标准</h2>
            <p className="muted small">先选类型，再按分段填写规则；标准给人看，策略/队列负责自动执行。</p>
          </div>
          <button type="button" className="standards-modal-close" onClick={onClose} aria-label="关闭">
            ×
          </button>
        </div>

        <div className="standards-wizard-steps">
          {STEP_LABELS.map((label, idx) => (
            <span key={label} className={step === idx ? "active" : step > idx ? "done" : ""}>
              {idx + 1}. {label}
            </span>
          ))}
        </div>

        {stepError ? <p className="alert error wizard-step-error">{stepError}</p> : null}

        {step === 0 ? (
          <div className="standards-wizard-body">
            <fieldset className="standards-template-picker">
              <legend>从哪类标准开始？</legend>
              <div className="standards-template-tiles">
                {STANDARD_TEMPLATES.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    className={`standards-template-tile${templateId === t.id ? " is-selected" : ""}`}
                    onClick={() => applyTemplate(t.id)}
                  >
                    <span className="standards-template-tile-label">{t.label}</span>
                    <span className="standards-template-tile-desc">{t.description}</span>
                  </button>
                ))}
              </div>
            </fieldset>

            <StandardConfigGuide
              compact
              steps={template.linkageSteps}
              policyBundleHint={template.policy_bundle_hint}
            />

            <label>
              <FieldLabel required>标准名称</FieldLabel>
              <input
                required
                autoFocus
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={template.titleExample}
              />
            </label>
            {title.trim() ? (
              <div className="standards-wizard-preview">
                <TechKey label="预生成标识" value={previewKey} hintKey="standard_key" />
              </div>
            ) : null}

            <div className="standards-domain-callout">
              <strong>{domainGuide.title}</strong>
              <p className="muted small">{domainGuide.summary}</p>
            </div>

            <label>
              <FieldLabel hintKey="domain">所属板块</FieldLabel>
              <ChipPicker options={STANDARD_DOMAIN_OPTIONS} value={domain} onChange={setDomain} />
            </label>
            <label>
              <FieldLabel hintKey="category">文档类型</FieldLabel>
              <ChipPicker options={STANDARD_CATEGORY_OPTIONS} value={category} onChange={setCategory} />
            </label>
            <div className="form-grid two-col">
              <label>
                治理负责人
                <input value={ownerName} onChange={(e) => setOwnerName(e.target.value)} placeholder="姓名或角色" />
              </label>
              <label>
                业务方
                <input value={businessOwner} onChange={(e) => setBusinessOwner(e.target.value)} placeholder="部门名称" />
              </label>
            </div>
            <label>
              <FieldLabel hintKey="policy_bundle">关联策略包（建议填写）</FieldLabel>
              <input
                value={policyBundle}
                onChange={(e) => setPolicyBundle(e.target.value)}
                placeholder={template.policy_bundle_hint}
              />
              <span className="muted small">与策略管理中 bundle 字段一致，创建后可从标准详情跳转到同包策略。</span>
            </label>
          </div>
        ) : null}

        {step === 1 ? (
          <div className="standards-wizard-body">
            <StandardConfigGuide compact steps={template.linkageSteps} policyBundleHint={policyBundle || template.policy_bundle_hint} />

            {template.ruleSections.length ? (
              template.ruleSections.map((sec) => (
                <label key={sec.key} className="standards-rule-section-field">
                  <span className="wizard-field-label">
                    {sec.title}
                    {sec.required ? <span className="wizard-field-tag is-required">必填</span> : <span className="wizard-field-tag is-optional">可选</span>}
                  </span>
                  <textarea
                    rows={sec.required ? 4 : 3}
                    value={sectionValues[sec.key] ?? ""}
                    onChange={(e) => patchSection(sec.key, e.target.value)}
                    placeholder={sec.placeholder}
                  />
                </label>
              ))
            ) : (
              <label>
                <span className="wizard-field-label">
                  规则正文
                  <span className="wizard-field-tag is-required">必填</span>
                </span>
                <textarea
                  rows={10}
                  value={sectionValues._freeform ?? ""}
                  onChange={(e) => patchSection("_freeform", e.target.value)}
                  placeholder="写清楚要做什么、边界是什么。支持换行列点。"
                />
              </label>
            )}

            <div className="form-grid two-col">
              <label>
                管理需求（一句话）
                <input
                  value={requirementSummary}
                  onChange={(e) => setRequirementSummary(e.target.value)}
                  placeholder="例如：同人同案，结论可解释"
                />
              </label>
              <label>
                预期效果（一句话）
                <input
                  value={expectedEffect}
                  onChange={(e) => setExpectedEffect(e.target.value)}
                  placeholder="例如：误伤率 ≤ 0.5%"
                />
              </label>
            </div>

            {composedRule.trim() ? (
              <details className="standards-rule-preview-details">
                <summary className="muted small">预览合并后的规则正文</summary>
                <pre className="standards-prose compact">{composedRule}</pre>
              </details>
            ) : null}
          </div>
        ) : null}

        {step === 2 ? (
          <div className="standards-wizard-body">
            <div className="wizard-summary-card">
              <h5>创建摘要</h5>
              <ul>
                <li>
                  <strong>{title.trim() || "—"}</strong>
                  <span className="muted small"> · {template.label}</span>
                </li>
                <li>
                  策略包：<code className="standards-inline-code">{policyBundle.trim() || "（未填，可在详情补充）"}</code>
                </li>
                <li>
                  关联模块：{template.related_modules.length ? template.related_modules.join("、") : "—"}
                </li>
                <li>规则分段：{template.ruleSections.filter((s) => (sectionValues[s.key] ?? "").trim()).length} / {template.ruleSections.length || 1} 已填</li>
              </ul>
            </div>

            <p className="muted small standards-post-create-hint">
              创建后为<strong>草稿版本</strong>。请在详情页使用「版本修订向导」：保存 → 提交确认 → 发布生效。
              若做人审标准，请确认策略已送人审、队列已配置，审核员在人审页按本标准裁定。
            </p>

            <label>
              计划生效日
              <input type="date" value={effectiveFrom} onChange={(e) => setEffectiveFrom(e.target.value)} />
            </label>
            <label className="standards-check-row">
              <input type="checkbox" checked={withMeeting} onChange={(e) => setWithMeeting(e.target.checked)} />
              同时记录会议纪要
            </label>
            {withMeeting ? (
              <label>
                会议主题
                <input value={meetingTitle} onChange={(e) => setMeetingTitle(e.target.value)} />
              </label>
            ) : null}
            <label className="standards-check-row">
              <input type="checkbox" checked={withEffect} onChange={(e) => setWithEffect(e.target.checked)} />
              同时添加效果跟踪项
            </label>
            {withEffect ? (
              <div className="form-grid two-col">
                <label>
                  效果指标
                  <input value={effectMetric} onChange={(e) => setEffectMetric(e.target.value)} placeholder="例如：驳回后改判占比" />
                </label>
                <label>
                  目标值
                  <input value={effectTarget} onChange={(e) => setEffectTarget(e.target.value)} placeholder="例如：≤ 5%" />
                </label>
              </div>
            ) : null}
          </div>
        ) : null}

        <div className="standards-modal-actions">
          {step > 0 ? (
            <button type="button" onClick={() => { setStepError(null); setStep((s) => s - 1); }}>
              上一步
            </button>
          ) : (
            <span />
          )}
          {step < 2 ? (
            <button type="button" className="primary" onClick={() => tryNext(step)}>
              下一步
            </button>
          ) : (
            <button type="submit" className="primary" disabled={busy || !title.trim()}>
              {busy ? "创建中…" : "创建标准"}
            </button>
          )}
        </div>
      </form>
    </div>
  );
}
