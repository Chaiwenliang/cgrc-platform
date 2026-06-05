import type { ReactNode } from "react";
import { LabelWithTip } from "./HelpTip";
import {
  APPEAL_MATCH_STATUS_LABELS,
  APPEAL_SCENE_OPTIONS,
  QUEUE_FIELD_HINTS,
  REVIEW_MATCH_STATUS_LABELS,
  REVIEW_SCENE_OPTIONS,
  SCENE_LABELS,
  queueLabelFor,
} from "../lib/queue-labels";
import { POLICY_BUNDLE_PRESETS } from "../lib/strategy-labels";
import { splitCsv } from "../lib/standard-utils";

type MatchOption = { value: string; label: string };

function MatchDimension({
  title,
  fieldKey,
  hint,
  values,
  options,
  onChange,
  extra,
}: {
  title: string;
  fieldKey: string;
  hint: string;
  values: string[];
  options: MatchOption[];
  onChange: (next: string[]) => void;
  extra?: ReactNode;
}) {
  const unlimited = values.length === 0;

  function toggle(value: string) {
    onChange(values.includes(value) ? values.filter((v) => v !== value) : [...values, value]);
  }

  function selectAll() {
    onChange(options.map((o) => o.value));
  }

  function clearAll() {
    onChange([]);
  }

  return (
    <section className="match-dimension">
      <div className="match-dimension-head">
        <div className="match-dimension-title">
          <LabelWithTip tip={hint}>{title}</LabelWithTip>
          <code className="match-dimension-key">{fieldKey}</code>
        </div>
        <div className="match-dimension-actions">
          <span className={`match-dimension-summary${unlimited ? " is-unlimited" : ""}`}>
            {unlimited ? "不限（未勾选任何项）" : `已选 ${values.length} 项`}
          </span>
          <button type="button" className="match-dimension-btn" onClick={selectAll}>
            全选
          </button>
          <button type="button" className="match-dimension-btn" onClick={clearAll}>
            不限
          </button>
        </div>
      </div>

      <div className="match-tiles" role="group" aria-label={title}>
        {options.map((o) => {
          const selected = values.includes(o.value);
          return (
            <label key={o.value} className={`match-tile${selected ? " is-selected" : ""}`}>
              <input type="checkbox" checked={selected} onChange={() => toggle(o.value)} />
              <span className="match-tile-body">
                <span className="match-tile-label">{o.label}</span>
                <code className="match-tile-key">{o.value}</code>
              </span>
            </label>
          );
        })}
      </div>

      {extra}
    </section>
  );
}

export type QueueMatchDraft = {
  matchScenes: string[];
  matchPolicyBundles: string[];
  matchStatuses: string[];
  extraBundlesText: string;
  priority: number;
  enabled: boolean;
};

export const EMPTY_QUEUE_MATCH_DRAFT: QueueMatchDraft = {
  matchScenes: [],
  matchPolicyBundles: [],
  matchStatuses: [],
  extraBundlesText: "",
  priority: 100,
  enabled: true,
};

export function queueMatchDraftFromRecord(item: {
  match_scenes: string[];
  match_policy_bundles: string[];
  match_statuses: string[];
  priority: number;
  enabled: boolean;
}): QueueMatchDraft {
  const presetKeys = new Set(POLICY_BUNDLE_PRESETS.map((p) => p.value));
  const selected = item.match_policy_bundles.filter((b) => presetKeys.has(b));
  const extra = item.match_policy_bundles.filter((b) => !presetKeys.has(b));
  return {
    matchScenes: [...item.match_scenes],
    matchPolicyBundles: selected,
    matchStatuses: [...item.match_statuses],
    extraBundlesText: extra.join(", "),
    priority: item.priority,
    enabled: item.enabled,
  };
}

export function resolveQueueMatchPayload(draft: QueueMatchDraft) {
  const extra = splitCsv(draft.extraBundlesText);
  const bundles = [...new Set([...draft.matchPolicyBundles, ...extra])];
  return {
    match_scenes: draft.matchScenes,
    match_policy_bundles: bundles,
    match_statuses: draft.matchStatuses,
    priority: draft.priority,
    enabled: draft.enabled,
  };
}

type Props = {
  queueKind: string;
  draft: QueueMatchDraft;
  onChange: (patch: Partial<QueueMatchDraft>) => void;
};

export function QueueMatchFields({ queueKind, draft, onChange }: Props) {
  const isAppeal = queueKind === "appeal";
  const sceneOptions = (isAppeal ? APPEAL_SCENE_OPTIONS : REVIEW_SCENE_OPTIONS).map((value) => ({
    value,
    label: queueLabelFor(SCENE_LABELS, value),
  }));
  const statusMap = isAppeal ? APPEAL_MATCH_STATUS_LABELS : REVIEW_MATCH_STATUS_LABELS;
  const statusOptions = Object.entries(statusMap).map(([value, label]) => ({ value, label }));
  const bundleOptions = POLICY_BUNDLE_PRESETS.map((p) => ({ value: p.value, label: p.label }));

  return (
    <div className="queue-match-fields">
      <p className="muted small queue-match-intro">
        任务命中本队列需同时满足已勾选的各维度条件；<strong>某维度不勾选任何项 = 该维度不限</strong>。
      </p>

      <MatchDimension
        title="匹配场景"
        fieldKey="match_scenes"
        hint={QUEUE_FIELD_HINTS.match_scenes}
        options={sceneOptions}
        values={draft.matchScenes}
        onChange={(matchScenes) => onChange({ matchScenes })}
      />

      <MatchDimension
        title="匹配策略包"
        fieldKey="match_policy_bundles"
        hint={QUEUE_FIELD_HINTS.match_policy_bundles}
        options={bundleOptions}
        values={draft.matchPolicyBundles}
        onChange={(matchPolicyBundles) => onChange({ matchPolicyBundles })}
        extra={
          <label className="match-extra-input">
            <span className="match-extra-input-label">
              <LabelWithTip tip="不在上方预设列表中的 bundle id，逗号分隔追加匹配">其他策略包</LabelWithTip>
            </span>
            <input
              value={draft.extraBundlesText}
              onChange={(e) => onChange({ extraBundlesText: e.target.value })}
              placeholder="custom_bundle, another_bundle"
            />
          </label>
        }
      />

      <MatchDimension
        title="匹配任务状态"
        fieldKey="match_statuses"
        hint={QUEUE_FIELD_HINTS.match_statuses}
        options={statusOptions}
        values={draft.matchStatuses}
        onChange={(matchStatuses) => onChange({ matchStatuses })}
      />

      <section className="match-dimension match-dimension-inline">
        <div className="form-row-2">
          <label>
            <LabelWithTip tip={QUEUE_FIELD_HINTS.priority}>优先级</LabelWithTip>
            <code className="match-dimension-key">priority</code>
            <input
              type="number"
              min={1}
              max={9999}
              value={draft.priority}
              onChange={(e) => onChange({ priority: Number(e.target.value) || 100 })}
            />
            <span className="muted small">数值越小越优先命中</span>
          </label>
          <label className="match-enabled-toggle">
            <input
              type="checkbox"
              checked={draft.enabled}
              onChange={(e) => onChange({ enabled: e.target.checked })}
            />
            <span>
              <LabelWithTip tip={QUEUE_FIELD_HINTS.enabled}>启用队列</LabelWithTip>
              <code className="match-dimension-key">enabled</code>
            </span>
          </label>
        </div>
      </section>
    </div>
  );
}
