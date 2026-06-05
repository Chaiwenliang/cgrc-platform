import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { SectionTitle } from "./HelpTip";
import { api, type AppIntegrationConfig, type AppProduct, type QueueConfig } from "../api/client";
import { APP_GOVERNANCE_PIPELINE, formatProductScenes } from "../lib/app-integration-labels";

type Props = {
  appKey: string;
  products: AppProduct[];
  integration: AppIntegrationConfig;
};

type PipelineStats = {
  wordlists: number;
  strategiesActive: number;
  strategiesTotal: number;
  reviewQueues: QueueConfig[];
  appealQueues: QueueConfig[];
};

function normalizePath(path: string, fallback: string): string {
  const p = path.trim() || fallback;
  return p.startsWith("/") ? p : `/${p}`;
}

export function AppIntegrationPipelinePanel({ appKey, products, integration }: Props) {
  const [stats, setStats] = useState<PipelineStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reviewPath = normalizePath(integration.operator_console?.review_path ?? "/reviews", "/reviews");
  const appealPath = normalizePath(integration.operator_console?.appeal_path ?? "/appeals", "/appeals");

  const load = useCallback(async () => {
    if (!appKey) return;
    setError(null);
    try {
      const [wl, strategies, rq, aq] = await Promise.all([
        api.listWordlists(appKey).catch(() => ({ items: [] })),
        api.listStrategies(appKey).catch(() => ({ items: [] })),
        api.listQueues(appKey, "review").catch(() => ({ items: [] as QueueConfig[] })),
        api.listQueues(appKey, "appeal").catch(() => ({ items: [] as QueueConfig[] })),
      ]);
      const active = strategies.items.filter((s) => s.status === "active").length;
      setStats({
        wordlists: wl.items.length,
        strategiesActive: active,
        strategiesTotal: strategies.items.length,
        reviewQueues: rq.items.filter((q) => q.enabled !== false),
        appealQueues: aq.items.filter((q) => q.enabled !== false),
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStats(null);
    }
  }, [appKey]);

  useEffect(() => {
    void load();
  }, [load]);

  const scenes = [...new Set(products.flatMap((p) => (p.enabled !== false ? p.scenes : [])))];
  const contentTypesOk = products.some((p) => p.enabled !== false && p.scenes.length > 0);

  return (
    <section className="user-form-section app-pipeline-panel">
      <SectionTitle
        title="治理链路概览"
        as="h4"
        tip="自上而下：内容类型 → 标准 → 词表/策略机审 → 队列 → 人审/申诉运营页。"
      />
      {error ? <p className="alert error">{error}</p> : null}

      <div className="app-pipeline-flow">
        {APP_GOVERNANCE_PIPELINE.map((node, idx) => (
          <div key={node.id} className="app-pipeline-node">
            {idx > 0 ? <span className="app-pipeline-arrow" aria-hidden>→</span> : null}
            <div className="app-pipeline-card">
              <strong>{node.title}</strong>
              <p className="muted small">{node.detail}</p>
              {node.id === "content_types" ? (
                <p className="app-pipeline-stat">
                  {contentTypesOk ? (
                    <>
                      已登记 {products.filter((p) => p.enabled !== false).length} 个产品 · 场景{" "}
                      {formatProductScenes(scenes)}
                    </>
                  ) : (
                    <span className="app-pipeline-warn">请先配置产品与 scene</span>
                  )}
                </p>
              ) : null}
              {node.id === "standards" && "link" in node && node.link ? (
                <Link to={node.link} className="text-link small">
                  {node.linkLabel} →
                </Link>
              ) : null}
              {node.id === "wordlists" && stats ? (
                <p className="app-pipeline-stat">
                  {stats.wordlists > 0 ? (
                    <>
                      {stats.wordlists} 个词表 ·{" "}
                      <Link to="/wordlists" className="text-link">
                        词库管理
                      </Link>
                    </>
                  ) : (
                    <span className="app-pipeline-warn">暂无词表</span>
                  )}
                </p>
              ) : null}
              {node.id === "strategies" && stats ? (
                <p className="app-pipeline-stat">
                  共 {stats.strategiesTotal} 条 · 生效 {stats.strategiesActive} ·{" "}
                  <Link to="/strategies" className="text-link">
                    策略管理
                  </Link>
                </p>
              ) : null}
              {node.id === "review" && stats ? (
                <p className="app-pipeline-stat">
                  {stats.reviewQueues.length > 0 ? (
                    <>
                      {stats.reviewQueues.length} 个人审队列 ·{" "}
                      <Link to={reviewPath} className="text-link">
                        审核页面
                      </Link>
                      {" · "}
                      <Link to="/queues" className="text-link">
                        队列配置
                      </Link>
                    </>
                  ) : (
                    <span className="app-pipeline-warn">未配置 review 队列</span>
                  )}
                </p>
              ) : null}
              {node.id === "appeal" && stats ? (
                <p className="app-pipeline-stat">
                  机审{integration.appeal_machine_review?.enabled !== false ? "已启用" : "已关闭"} ·{" "}
                  {stats.appealQueues.length} 个申诉队列 ·{" "}
                  <Link to={appealPath} className="text-link">
                    申诉页面
                  </Link>
                </p>
              ) : null}
              {node.id === "governance" ? (
                <Link to="/models" className="text-link small">
                  模型配置 →
                </Link>
              ) : null}
              {"link" in node && node.link && !["wordlists", "strategies", "review", "appeal", "governance", "content_types", "standards"].includes(node.id) ? (
                <Link to={node.link} className="text-link small">
                  {"linkLabel" in node ? node.linkLabel : "前往配置"} →
                </Link>
              ) : null}
            </div>
          </div>
        ))}
      </div>

      <div className="app-pipeline-foot muted small">
        <span>
          模型预审/质检见
          <Link to="/models" className="text-link">
            模型配置
          </Link>
        </span>
        <button type="button" className="linkish" onClick={() => void load()}>
          刷新链路状态
        </button>
      </div>
    </section>
  );
}
