import { Link } from "react-router-dom";
import type { QueueConfig, StrategyImpactItem, StrategyItem } from "../../api/client";
import { confidenceRoutingForAction, GOVERNANCE_INTENT_SUMMARY } from "../../lib/governance-intent";
import { parseStrategyChain, formatStrategyChainMini } from "../../lib/strategy-chain";
import type { StandardReferenceMatch } from "../../lib/standard-references";
import { reviewQueueHref } from "../../lib/review-console";
import { GOVERNANCE_DECISION_LABELS, strategyLabelFor } from "../../lib/strategy-labels";
import { queueLabelFor, SCENE_LABELS } from "../../lib/queue-labels";

type Props = {
  strategy: StrategyItem;
  impact: StrategyImpactItem | null;
  standardRefs: StandardReferenceMatch[];
  reviewQueues: QueueConfig[];
  appealQueues: QueueConfig[];
};

function queueLabel(queues: QueueConfig[], key: string | null): string {
  if (!key) return "自动匹配";
  const q = queues.find((row) => row.queue_key === key);
  return q?.display_name ?? key;
}

function modeLabel(mode: string): string | null {
  if (!mode || mode === "inherit") return null;
  const labels: Record<string, string> = {
    off: "关闭",
    shadow: "影子",
    assist: "辅助",
    gate: "门禁",
  };
  return labels[mode] ?? mode;
}

export function StrategyChainPanel({
  strategy,
  impact,
  standardRefs,
  reviewQueues,
  appealQueues,
}: Props) {
  const chain = parseStrategyChain(strategy);
  const routing = confidenceRoutingForAction(chain.action);
  const firstRuleId = impact?.rule_ids[0];
  const hitCount = impact?.hit_count ?? 0;
  const decisions = impact?.by_decision ?? {};

  const scopeParts: string[] = [];
  if (chain.scopeProducts.length) scopeParts.push(`产品 ${chain.scopeProducts.join("、")}`);
  if (chain.scopeScenes.length) {
    scopeParts.push(`场景 ${chain.scopeScenes.map((s) => queueLabelFor(SCENE_LABELS, s)).join("、")}`);
  }
  if (chain.scopeThresholds.length) scopeParts.push(chain.scopeThresholds.join(" · "));

  const aiParts = [
    modeLabel(chain.preReviewMode) ? `预审 ${modeLabel(chain.preReviewMode)}` : null,
    modeLabel(chain.contentQcMode) ? `质检 ${modeLabel(chain.contentQcMode)}` : null,
    modeLabel(chain.qcMode) ? `规则质检 ${modeLabel(chain.qcMode)}` : null,
  ].filter(Boolean);

  return (
    <section className="strategy-chain-panel" aria-label="策略治理链路">
      <div className="strategy-chain-head">
        <h4 className="strategy-chain-title">治理链路</h4>
        <p className="muted small strategy-chain-subtitle">{GOVERNANCE_INTENT_SUMMARY}</p>
      </div>

      <div className="strategy-chain-flow">
        <div className="strategy-chain-node">
          <div className="strategy-chain-card is-standards">
            <span className="strategy-chain-step">① 业务目的 / 标准</span>
            <strong>治理标准（目的提炼）</strong>
            {standardRefs.length ? (
              <ul className="strategy-chain-standards">
                {standardRefs.slice(0, 3).map(({ standard: s, reasons }) => (
                  <li key={s.id}>
                    <Link to={`/standards?id=${encodeURIComponent(s.id)}`} className="text-link">
                      {s.title}
                    </Link>
                    <span className="muted small"> · {reasons.join(" · ")}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted small strategy-chain-warn">暂无标准引用本策略包/队列</p>
            )}
            <Link to="/standards" className="text-link small">
              标准管理 →
            </Link>
          </div>
        </div>

        <span className="strategy-chain-arrow" aria-hidden>
          →
        </span>

        <div className="strategy-chain-node">
          <div className="strategy-chain-card is-trigger">
            <span className="strategy-chain-step">② 策略参数</span>
            <strong>{chain.matchSummary}</strong>
            <p className="muted small">
              标准引申的命中约束 · {chain.matchDetail}
              {chain.priorityTier ? ` · ${chain.priorityTier}` : ""}
            </p>
            <p className="strategy-chain-stat">
              策略包 <code className="standards-inline-code">{chain.bundle}</code>
              <span className="muted small"> · {chain.bundleNote}</span>
            </p>
            {scopeParts.length ? <p className="muted small">生效范围：{scopeParts.join(" · ")}</p> : null}
          </div>
        </div>

        <span className="strategy-chain-arrow" aria-hidden>
          →
        </span>

        <div className="strategy-chain-node">
          <div className="strategy-chain-card is-route">
            <span className="strategy-chain-step">③ 机审分流</span>
            <strong>{routing.label}</strong>
            <p className="muted small">{routing.hint}</p>
            <p className="strategy-chain-stat">
              处置 <strong>{chain.actionLabel}</strong>
              {chain.action === "review" ? (
                <>
                  {" "}
                  · 人审队列{" "}
                  {chain.reviewQueueKey ? (
                    <Link to={reviewQueueHref(chain.reviewQueueKey)} className="text-link">
                      {queueLabel(reviewQueues, chain.reviewQueueKey)}
                    </Link>
                  ) : (
                    <span className="muted">自动匹配</span>
                  )}
                </>
              ) : null}
            </p>
            {chain.appealQueueKey ? (
              <p className="strategy-chain-stat">
                申诉队列{" "}
                <Link to={`/appeals?queue=${encodeURIComponent(chain.appealQueueKey)}`} className="text-link">
                  {queueLabel(appealQueues, chain.appealQueueKey)}
                </Link>
              </p>
            ) : null}
            {aiParts.length ? <p className="muted small">模型：{aiParts.join(" · ")}</p> : null}
            <Link to="/queues" className="text-link small">
              队列配置 →
            </Link>
          </div>
        </div>

        <span className="strategy-chain-arrow" aria-hidden>
          →
        </span>

        <div className="strategy-chain-node">
          <div className={`strategy-chain-card is-effect${hitCount > 0 ? " has-hits" : ""}`}>
            <span className="strategy-chain-step">④ 运行效果</span>
            <strong className="strategy-chain-hit">{hitCount}</strong>
            <p className="muted small">命中内容数</p>
            {Object.keys(decisions).length ? (
              <ul className="strategy-chain-decisions">
                {Object.entries(decisions).map(([k, v]) => (
                  <li key={k}>
                    {strategyLabelFor(GOVERNANCE_DECISION_LABELS, k)} <strong>{v}</strong>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted small">暂无治理决策分布</p>
            )}
            {firstRuleId ? (
              <Link to={`/content?hit_rule_id=${encodeURIComponent(firstRuleId)}`} className="text-link small">
                查看命中明细 →
              </Link>
            ) : (
              <span className="muted small">暂无命中内容</span>
            )}
          </div>
        </div>
      </div>

      {(strategy.goal_summary || strategy.expected_effect) && (
        <div className="strategy-chain-goals">
          {strategy.goal_summary ? (
            <p>
              <span className="muted">策略目标</span> {strategy.goal_summary}
            </p>
          ) : null}
          {strategy.expected_effect ? (
            <p>
              <span className="muted">预期效果</span> {strategy.expected_effect}
            </p>
          ) : null}
        </div>
      )}
    </section>
  );
}

export function StrategyChainMini({ strategy }: { strategy: StrategyItem }) {
  const chain = parseStrategyChain(strategy);
  const routing = confidenceRoutingForAction(chain.action);
  const actionLabel = chain.action === "review" ? routing.label : chain.actionLabel;
  return (
    <div className="strategy-chain-mini mono" title={formatStrategyChainMini(chain)}>
      <span className="strategy-chain-mini-match">{chain.matchSummary}</span>
      <span className="strategy-chain-mini-sep">→</span>
      <span className="strategy-chain-mini-action">{actionLabel}</span>
      {(chain.reviewQueueKey || chain.action === "review") && (
        <>
          <span className="strategy-chain-mini-sep">→</span>
          <span className="strategy-chain-mini-queue">{chain.reviewQueueKey ?? "自动队列"}</span>
        </>
      )}
    </div>
  );
}
