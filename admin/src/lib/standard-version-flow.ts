/** 标准版本修订向导 — 步骤校验与文案 */

import type { StandardMeeting, StandardRequirement } from "../api/client";

export type DetailDraftLike = {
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

export const VERSION_WIZARD_STEPS = [
  {
    id: "change",
    label: "变更说明",
    hint: "版本号与本次修订摘要",
    required: true,
  },
  {
    id: "rules",
    label: "规则与目标",
    hint: "正文与管理目标",
    required: true,
  },
  {
    id: "materials",
    label: "评审材料",
    hint: "会议与效果跟踪（可选）",
    required: false,
  },
  {
    id: "publish",
    label: "确认发布",
    hint: "检查清单与流转",
    required: true,
  },
] as const;

export function suggestNextVersionLabel(versions: Array<{ version_label: string }>): string {
  if (!versions.length) return "v1.0";
  const labels = versions.map((v) => v.version_label);
  const semver = labels
    .map((l) => {
      const m = l.match(/(\d+)\.(\d+)/);
      return m ? { major: Number(m[1]), minor: Number(m[2]) } : null;
    })
    .filter(Boolean) as Array<{ major: number; minor: number }>;
  if (semver.length) {
    const last = semver.sort((a, b) => a.major - b.major || a.minor - b.minor).pop()!;
    return `v${last.major}.${last.minor + 1}`;
  }
  return `v${versions.length + 1}.0`;
}

export function validateVersionWizardStep(step: number, draft: DetailDraftLike): string | null {
  if (step === 0) {
    if (!draft.version_label.trim()) return "请填写版本标签（如 v1.1）";
    if (!draft.change_summary.trim()) return "请填写变更说明，便于后续审计与对比";
    return null;
  }
  if (step === 1) {
    if (!draft.rule_content.trim()) return "请填写规则正文";
    return null;
  }
  return null;
}

export function versionWizardChecklist(draft: DetailDraftLike, activateDate: string) {
  return [
    { key: "version_label", label: "版本标签", ok: Boolean(draft.version_label.trim()) },
    { key: "change_summary", label: "变更说明", ok: Boolean(draft.change_summary.trim()) },
    { key: "rule_content", label: "规则正文", ok: Boolean(draft.rule_content.trim()) },
    {
      key: "effective_from",
      label: "计划生效日",
      ok: Boolean(draft.effective_from.trim() || activateDate.trim()),
      optional: true,
    },
  ];
}

export function canSubmitVersion(draft: DetailDraftLike): boolean {
  return (
    Boolean(draft.version_label.trim()) &&
    Boolean(draft.change_summary.trim()) &&
    Boolean(draft.rule_content.trim())
  );
}
