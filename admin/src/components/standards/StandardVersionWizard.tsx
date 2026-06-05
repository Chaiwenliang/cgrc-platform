import { useMemo, useState } from "react";
import { FieldLabel } from "./StandardUI";
import { StandardConfigGuide } from "./StandardConfigGuide";
import { VersionChain, VersionDiffPanel } from "./VersionDiff";
import type { StandardVersion } from "../../api/client";
import {
  VERSION_WIZARD_STEPS,
  validateVersionWizardStep,
  versionWizardChecklist,
  canSubmitVersion,
  type DetailDraftLike,
} from "../../lib/standard-version-flow";
import { STANDARD_TEMPLATES } from "../../lib/standard-templates";
import { labelFor, VERSION_STATUS_LABELS } from "../../lib/standard-labels";

export type { DetailDraftLike };

type Props = {
  draft: DetailDraftLike;
  activeVersion: StandardVersion;
  versions: StandardVersion[];
  compareVersionNo: number | null;
  onCompareNoChange: (no: number | null) => void;
  onPatch: (patch: Partial<DetailDraftLike>) => void;
  operatorId: string;
  activateDate: string;
  onActivateDateChange: (value: string) => void;
  busy: boolean;
  dirty: boolean;
  onSave: () => Promise<void>;
  onSubmitForConfirm: () => Promise<void>;
  onActivate: () => Promise<void>;
  onStepChange?: (step: number) => void;
  /** 标准所属板块，用于展示配置引导 */
  standardDomain?: string;
  policyBundleHint?: string;
};

function WizardLabel({
  children,
  required,
}: {
  children: React.ReactNode;
  required?: boolean;
  optional?: boolean;
}) {
  return (
    <span className="wizard-field-label">
      {children}
      {required ? <span className="wizard-field-tag is-required">必填</span> : null}
      {!required ? <span className="wizard-field-tag is-optional">可选</span> : null}
    </span>
  );
}

export function StandardVersionWizard({
  draft,
  activeVersion,
  versions,
  compareVersionNo,
  onCompareNoChange,
  onPatch,
  operatorId,
  activateDate,
  onActivateDateChange,
  busy,
  dirty,
  onSave,
  onSubmitForConfirm,
  onActivate,
  onStepChange,
  standardDomain = "general",
  policyBundleHint,
}: Props) {
  const [step, setStep] = useState(0);
  const [stepError, setStepError] = useState<string | null>(null);

  const status = activeVersion.status;
  const isDraft = status === "draft";
  const isPending = status === "pending_confirm";
  const checklist = useMemo(() => versionWizardChecklist(draft, activateDate), [draft, activateDate]);
  const ready = canSubmitVersion(draft);
  const domainLinkage = useMemo(
    () => STANDARD_TEMPLATES.find((t) => t.domain === standardDomain && t.id !== "blank"),
    [standardDomain],
  );
  const rulePlaceholder =
    standardDomain === "review_ops"
      ? "建议按分段编写：\n## 适用范围\n…\n## 通过标准\n…\n## 驳回标准\n…\n## 升级与复审\n…"
      : "写清楚要做什么、边界是什么";

  function goTo(next: number) {
    setStep(next);
    setStepError(null);
    onStepChange?.(next);
  }

  function tryNext() {
    const err = validateVersionWizardStep(step, draft);
    if (err) {
      setStepError(err);
      return;
    }
    goTo(Math.min(step + 1, VERSION_WIZARD_STEPS.length - 1));
  }

  async function saveThen(action: () => Promise<void>) {
    if (!ready) {
      setStepError("请先完成必填项：版本标签、变更说明、规则正文");
      goTo(0);
      return;
    }
    if (dirty) await onSave();
    await action();
  }

  return (
    <section className="standards-version-wizard panel">
      <div className="standards-version-wizard-head">
        <div>
          <h3 className="standards-version-wizard-title">版本修订向导</h3>
          <p className="muted small standards-version-wizard-sub">
            当前 {activeVersion.version_label}（{labelFor(VERSION_STATUS_LABELS, status)}）· 按步骤填写，避免漏项
          </p>
        </div>
        <div className="standards-workflow" aria-label="版本流转">
          {(["draft", "pending_confirm", "active"] as const).map((key, idx) => {
            const labels = { draft: "草稿", pending_confirm: "待确认", active: "生效" };
            const activeIdx = status === "active" ? 2 : status === "pending_confirm" ? 1 : 0;
            return (
              <span
                key={key}
                className={`standards-workflow-step${idx <= activeIdx ? " done" : ""}${idx === activeIdx ? " current" : ""}`}
              >
                {labels[key]}
                {idx < 2 ? <span className="standards-workflow-arrow">→</span> : null}
              </span>
            );
          })}
        </div>
      </div>

      <nav className="wizard-stepper" aria-label="版本修订步骤">
        <ol className="wizard-stepper-list">
          {VERSION_WIZARD_STEPS.map((s, idx) => (
            <li
              key={s.id}
              className={`wizard-stepper-item${step === idx ? " is-active" : ""}${step > idx ? " is-done" : ""}`}
            >
              <button
                type="button"
                className="wizard-stepper-btn"
                disabled={idx > step && validateVersionWizardStep(step, draft) !== null}
                onClick={() => {
                  if (idx <= step) goTo(idx);
                  else tryNext();
                }}
              >
                <span className="wizard-stepper-num">{idx + 1}</span>
                <span className="wizard-stepper-text">
                  <span>{s.label}</span>
                  <span className="wizard-stepper-req">{s.required ? "必填" : "可选"}</span>
                </span>
              </button>
              {idx < VERSION_WIZARD_STEPS.length - 1 ? <span className="wizard-stepper-line" aria-hidden /> : null}
            </li>
          ))}
        </ol>
      </nav>

      {stepError ? <p className="alert error wizard-step-error">{stepError}</p> : null}

      {step === 0 ? (
        <div className="wizard-step-panel">
          <p className="muted small wizard-step-hint">说明本次修订的版本号与变更摘要，便于审计与版本对比。</p>
          <div className="form-grid two-col">
            <label>
              <WizardLabel required>
                <FieldLabel hintKey="version_label">版本标签</FieldLabel>
              </WizardLabel>
              <input
                value={draft.version_label}
                onChange={(e) => onPatch({ version_label: e.target.value })}
                placeholder="例如 v1.1"
              />
            </label>
            <label>
              <WizardLabel>计划生效日</WizardLabel>
              <input
                type="date"
                value={draft.effective_from}
                onChange={(e) => {
                  onPatch({ effective_from: e.target.value });
                  onActivateDateChange(e.target.value);
                }}
              />
            </label>
          </div>
          <label>
            <WizardLabel required>变更说明</WizardLabel>
            <textarea
              rows={4}
              value={draft.change_summary}
              onChange={(e) => onPatch({ change_summary: e.target.value })}
              placeholder="本次修订改了什么、为什么改、影响范围…"
            />
          </label>
        </div>
      ) : null}

      {step === 1 ? (
        <div className="wizard-step-panel">
          <StandardConfigGuide
            compact
            steps={domainLinkage?.linkageSteps}
            policyBundleHint={policyBundleHint}
          />
          <p className="muted small wizard-step-hint">更新规则正文与管理目标；发布后将作为该版本的正式内容。</p>
          <label>
            <WizardLabel required>规则正文</WizardLabel>
            <textarea
              rows={10}
              className="standards-rule-editor"
              value={draft.rule_content}
              onChange={(e) => onPatch({ rule_content: e.target.value })}
              placeholder={rulePlaceholder}
            />
          </label>
          <div className="form-grid two-col">
            <label>
              <WizardLabel>管理需求</WizardLabel>
              <input
                value={draft.requirement_summary}
                onChange={(e) => onPatch({ requirement_summary: e.target.value })}
                placeholder="一句话描述管理诉求"
              />
            </label>
            <label>
              <WizardLabel>预期效果</WizardLabel>
              <input
                value={draft.expected_effect}
                onChange={(e) => onPatch({ expected_effect: e.target.value })}
                placeholder="例如：误伤率 ≤ 0.5%"
              />
            </label>
          </div>
          <label>
            <WizardLabel>实际效果复盘</WizardLabel>
            <textarea
              rows={2}
              value={draft.actual_effect_notes}
              onChange={(e) => onPatch({ actual_effect_notes: e.target.value })}
              placeholder="上线后可在此记录复盘结论"
            />
          </label>
        </div>
      ) : null}

      {step === 2 ? (
        <div className="wizard-step-panel">
          <p className="muted small wizard-step-hint">可选：记录评审会议与效果跟踪项，便于确认与复盘。</p>
          <div className="standards-version-wizard-materials">
            <div>
              <div className="standards-version-wizard-materials-head">
                <strong>会议纪要</strong>
                <button
                  type="button"
                  className="standards-inline-add"
                  onClick={() =>
                    onPatch({
                      meetings: [
                        ...draft.meetings,
                        { title: "标准评审会", attendees: [], confirmed_by: operatorId },
                      ],
                    })
                  }
                >
                  + 添加
                </button>
              </div>
              {draft.meetings.length === 0 ? (
                <p className="muted small">暂无会议记录，可跳过此步。</p>
              ) : (
                draft.meetings.map((m, idx) => (
                  <div key={m.id ?? idx} className="standards-mini-card">
                    <input
                      value={m.title}
                      placeholder="会议主题"
                      onChange={(e) => {
                        const meetings = [...draft.meetings];
                        meetings[idx] = { ...meetings[idx], title: e.target.value };
                        onPatch({ meetings });
                      }}
                    />
                    <div className="form-grid two-col">
                      <input
                        value={m.held_at ?? ""}
                        placeholder="会议时间"
                        onChange={(e) => {
                          const meetings = [...draft.meetings];
                          meetings[idx] = { ...meetings[idx], held_at: e.target.value };
                          onPatch({ meetings });
                        }}
                      />
                      <input
                        value={m.confirmed_by ?? ""}
                        placeholder="确认人"
                        onChange={(e) => {
                          const meetings = [...draft.meetings];
                          meetings[idx] = { ...meetings[idx], confirmed_by: e.target.value };
                          onPatch({ meetings });
                        }}
                      />
                    </div>
                  </div>
                ))
              )}
            </div>
            <div>
              <div className="standards-version-wizard-materials-head">
                <strong>效果跟踪</strong>
                <button
                  type="button"
                  className="standards-inline-add"
                  onClick={() =>
                    onPatch({
                      requirements: [
                        ...draft.requirements,
                        { ref_code: "", title: "效果指标", status: "draft" },
                      ],
                    })
                  }
                >
                  + 添加
                </button>
              </div>
              {draft.requirements.length === 0 ? (
                <p className="muted small">暂无跟踪项，可跳过。</p>
              ) : (
                draft.requirements.map((r, idx) => (
                  <div key={r.id ?? idx} className="standards-mini-card">
                    <div className="form-grid two-col">
                      <input
                        value={r.title ?? ""}
                        placeholder="指标名称"
                        onChange={(e) => {
                          const requirements = [...draft.requirements];
                          requirements[idx] = { ...requirements[idx], title: e.target.value };
                          onPatch({ requirements });
                        }}
                      />
                      <input
                        value={r.effect_target ?? ""}
                        placeholder="目标值"
                        onChange={(e) => {
                          const requirements = [...draft.requirements];
                          requirements[idx] = { ...requirements[idx], effect_target: e.target.value };
                          onPatch({ requirements });
                        }}
                      />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      ) : null}

      {step === 3 ? (
        <div className="wizard-step-panel">
          <div className="wizard-summary-card">
            <h5>发布前检查</h5>
            <ul className="standards-version-checklist">
              {checklist.map((item) => (
                <li key={item.key} className={item.ok ? "is-ok" : item.optional ? "is-warn" : "is-missing"}>
                  {item.ok ? "✓" : item.optional ? "○" : "！"} {item.label}
                </li>
              ))}
            </ul>
          </div>

          {versions.length > 1 ? (
            <>
              <VersionChain versions={versions} />
              <VersionDiffPanel
                versions={versions}
                currentNo={activeVersion.version_no}
                compareNo={compareVersionNo}
                onCompareNoChange={onCompareNoChange}
              />
            </>
          ) : null}

          {isPending ? (
            <div className="standards-version-publish-row">
              <label>
                生效日
                <input type="date" value={activateDate} onChange={(e) => onActivateDateChange(e.target.value)} />
              </label>
              <p className="muted small">版本已提交确认，核对无误后选择生效日并发布。</p>
            </div>
          ) : null}

          <div className="standards-version-wizard-actions">
            <button type="button" disabled={busy || !ready} onClick={() => void onSave()}>
              {busy ? "保存中…" : dirty ? "保存草稿" : "已保存"}
            </button>
            {isDraft ? (
              <button
                type="button"
                className="btn-primary"
                disabled={busy || !ready}
                onClick={() => void saveThen(onSubmitForConfirm)}
              >
                提交确认
              </button>
            ) : null}
            {isPending ? (
              <button
                type="button"
                className="btn-primary"
                disabled={busy || !ready}
                onClick={() => void saveThen(onActivate)}
              >
                发布生效
              </button>
            ) : null}
          </div>
          <p className="muted small">
            草稿 → 提交确认（待业务确认）→ 发布生效。每步会先保存当前内容。
          </p>
        </div>
      ) : null}

      <div className="standards-modal-actions">
        {step > 0 ? (
          <button type="button" onClick={() => goTo(step - 1)}>
            上一步
          </button>
        ) : (
          <span />
        )}
        {step < VERSION_WIZARD_STEPS.length - 1 ? (
          <button type="button" className="primary" onClick={tryNext}>
            下一步
          </button>
        ) : null}
      </div>
    </section>
  );
}
