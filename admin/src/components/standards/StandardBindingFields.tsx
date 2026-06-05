import { FieldLabel } from "./StandardUI";
import { ModuleMultiPicker } from "./StandardUI";
import type { QueueConfig } from "../../api/client";
import { REVIEW_SCENE_OPTIONS, queueLabelFor, SCENE_LABELS } from "../../lib/queue-labels";

type Props = {
  boundQueueKeys: string[];
  boundScenes: string[];
  queues: QueueConfig[];
  readOnly?: boolean;
  onChange: (patch: { bound_queue_keys?: string[]; bound_scenes?: string[] }) => void;
};

export function StandardBindingFields({
  boundQueueKeys,
  boundScenes,
  queues,
  readOnly,
  onChange,
}: Props) {
  const reviewQueues = queues.filter((q) => q.queue_kind === "review" && q.enabled);
  const queueOptions = reviewQueues.map((q) => ({
    value: q.queue_key,
    label: q.display_name || q.queue_key,
  }));
  const sceneOptions = REVIEW_SCENE_OPTIONS.map((s) => ({
    value: s,
    label: queueLabelFor(SCENE_LABELS, s),
  }));

  const missingQueues = boundQueueKeys.filter((k) => !queues.some((q) => q.queue_key === k));

  return (
    <div className="standards-binding-fields">
      <label>
        <FieldLabel hintKey="bound_queue_keys">绑定人审队列</FieldLabel>
        {queueOptions.length ? (
          <ModuleMultiPicker
            options={queueOptions}
            values={boundQueueKeys}
            disabled={readOnly}
            onChange={(v) => onChange({ bound_queue_keys: v })}
          />
        ) : (
          <p className="muted small">暂无已启用人审队列，请先在队列配置中创建。</p>
        )}
        {missingQueues.length ? (
          <p className="alert info small standards-binding-gap">
            以下队列 key 在本 App 中未找到：{missingQueues.join("、")} — 请检查队列配置或修正绑定。
          </p>
        ) : null}
      </label>
      <label>
        <FieldLabel hintKey="bound_scenes">绑定场景</FieldLabel>
        <ModuleMultiPicker
          options={sceneOptions}
          values={boundScenes}
          disabled={readOnly}
          onChange={(v) => onChange({ bound_scenes: v })}
        />
      </label>
      <p className="muted small standards-binding-hint">
        C 方案显式绑定：审核页优先匹配此处配置的队列/场景/策略包；未配置时仍可用启发式关联。
      </p>
    </div>
  );
}
