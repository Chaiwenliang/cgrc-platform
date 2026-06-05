import { Link } from "react-router-dom";
import { useMemo } from "react";
import type { QueueConfig, StrategyItem } from "../../api/client";
import { RELATED_MODULE_LABELS, labelFor } from "../../lib/standard-labels";
import { formatBundleNote } from "../../lib/strategy-labels";
import { MODULE_LINKS, moduleHref, strategiesBundleHref } from "../../lib/module-links";
import { queueLabelFor, SCENE_LABELS } from "../../lib/queue-labels";
import { reviewQueueHref } from "../../lib/review-console";

type Props = {
  policyBundle?: string;
  boundQueueKeys?: string[];
  boundScenes?: string[];
  relatedModules?: string[];
  strategies: StrategyItem[];
  queues?: QueueConfig[];
};

export function StandardLinkagePanel({
  policyBundle,
  boundQueueKeys,
  boundScenes,
  relatedModules,
  strategies,
  queues = [],
}: Props) {
  const bundle = policyBundle?.trim() ?? "";
  const modules = relatedModules ?? [];
  const queueKeys = boundQueueKeys ?? [];
  const scenes = boundScenes ?? [];

  const bundleStrategies = useMemo(
    () => (bundle ? strategies.filter((s) => s.bundle === bundle) : []),
    [strategies, bundle],
  );

  const activeInBundle = bundleStrategies.filter((s) => s.status === "active").length;

  const missingQueues = queueKeys.filter((k) => !queues.some((q) => q.queue_key === k));

  if (!bundle && modules.length === 0 && !queueKeys.length && !scenes.length) {
    return (
      <p className="muted small standards-linkage-empty">
        填写策略包、绑定队列/场景或勾选关联模块后，可从此处快速跳转并校验配置缺口。
      </p>
    );
  }

  return (
    <div className="standards-linkage-panel">
      {queueKeys.length || scenes.length ? (
        <div className="standards-linkage-block">
          <div className="standards-linkage-block-title">C 方案显式绑定</div>
          {queueKeys.length ? (
            <>
              <p className="muted small">绑定人审队列（审核页优先匹配）</p>
              <div className="standards-linkage-module-links">
                {queueKeys.map((key) => {
                  const q = queues.find((row) => row.queue_key === key);
                  const label = q?.display_name ?? key;
                  return (
                    <Link
                      key={key}
                      to={reviewQueueHref(key)}
                      className={`standards-module-chip is-link${missingQueues.includes(key) ? " is-warn" : ""}`}
                      title={key}
                    >
                      {label} →
                    </Link>
                  );
                })}
              </div>
              {missingQueues.length ? (
                <p className="alert info small">
                  未找到队列：{missingQueues.join("、")} — 请在
                  <Link to="/queues" className="text-link">
                    队列配置
                  </Link>
                  中创建或修正 key。
                </p>
              ) : null}
            </>
          ) : null}
          {scenes.length ? (
            <p className="muted small standards-linkage-scenes">
              绑定场景：
              {scenes.map((s) => queueLabelFor(SCENE_LABELS, s)).join("、")}
            </p>
          ) : null}
        </div>
      ) : null}

      {bundle ? (
        <div className="standards-linkage-block">
          <div className="standards-linkage-block-title">策略包关联</div>
          <p className="muted small">
            <code className="standards-inline-code">{bundle}</code>
            <span> · {formatBundleNote(bundle)}</span>
          </p>
          <p className="standards-linkage-stats muted small">
            本 App 下共 {bundleStrategies.length} 条策略
            {bundleStrategies.length > 0 ? `，其中 ${activeInBundle} 条生效中` : ""}
          </p>
          <div className="standards-linkage-actions">
            <Link to={strategiesBundleHref(bundle)} className="text-link">
              查看该策略包下的策略 →
            </Link>
            {moduleHref("queues", { bundle }) ? (
              <Link to={moduleHref("queues", { bundle })!} className="text-link">
                查看匹配该策略包的队列 →
              </Link>
            ) : null}
          </div>
          {bundleStrategies.length > 0 ? (
            <ul className="standards-linkage-list muted small">
              {bundleStrategies.slice(0, 5).map((s) => (
                <li key={s.id}>
                  {s.name}
                  <span className={`badge status-${s.status} small`}> {s.status}</span>
                </li>
              ))}
              {bundleStrategies.length > 5 ? <li>… 另有 {bundleStrategies.length - 5} 条</li> : null}
            </ul>
          ) : (
            <p className="muted small">暂无同包策略，可在策略管理中创建并填写相同策略包 ID。</p>
          )}
        </div>
      ) : null}

      {modules.length > 0 ? (
        <div className="standards-linkage-block">
          <div className="standards-linkage-block-title">关联模块快捷入口</div>
          <div className="standards-linkage-module-links">
            {modules.map((key) => {
              const href = moduleHref(key, { bundle: bundle || undefined });
              const label = labelFor(RELATED_MODULE_LABELS, key, key);
              if (!href) {
                return (
                  <span key={key} className="standards-module-chip" title={`系统值：${key}`}>
                    {label}
                  </span>
                );
              }
              return (
                <Link
                  key={key}
                  to={href}
                  className="standards-module-chip is-link"
                  title={`跳转：${MODULE_LINKS[key]?.label ?? key}`}
                >
                  {label} →
                </Link>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}
