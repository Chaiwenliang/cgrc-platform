import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ContentCasePanel } from "../components/content/ContentCasePanel";
import { PageShell } from "../components/PageShell";
import { api, type ContentDrillItem, type ContentTracePayload } from "../api/client";
import { useAppContext } from "../context";
import { queueLabelFor, SCENE_LABELS } from "../lib/queue-labels";
import { GOVERNANCE_DECISION_LABELS, strategyLabelFor } from "../lib/strategy-labels";

const FILTER_LABELS: Record<string, string> = {
  governance_decision: "治理决策",
  public_visibility: "公众可见性",
  scene: "场景",
  governance_status: "治理状态",
  exposure_tier: "曝光层级",
  q: "关键词",
  content_id: "内容 ID",
  biz_content_id: "业务 ID",
  author_user_id: "作者",
  trace_id: "追踪 ID",
  hit_rule_id: "命中规则",
  policy_bundle: "策略包",
  strategy_id: "命中策略",
  created_from: "起始日期",
  created_to: "截止日期",
};

const FILTER_KEYS = [
  "q",
  "content_id",
  "biz_content_id",
  "author_user_id",
  "trace_id",
  "scene",
  "governance_decision",
  "policy_bundle",
  "hit_rule_id",
  "strategy_id",
  "created_from",
  "created_to",
] as const;

function fmtTime(value?: string) {
  if (!value) return "—";
  return value.slice(0, 19).replace("T", " ");
}

export function ContentDrilldownPage() {
  const { appId, operatorProfile } = useAppContext();
  const canEditContent = Boolean(operatorProfile?.permission_flags.manage_content);
  const [params, setParams] = useSearchParams();
  const [items, setItems] = useState<ContentDrillItem[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [searchDraft, setSearchDraft] = useState(() =>
    Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k) ?? ""])) as Record<(typeof FILTER_KEYS)[number], string>,
  );
  const [selectedId, setSelectedId] = useState<string | null>(params.get("content_id") ?? null);
  const [trace, setTrace] = useState<ContentTracePayload | null>(null);
  const [traceError, setTraceError] = useState<string | null>(null);
  const [traceLoading, setTraceLoading] = useState(false);
  const [exportBusy, setExportBusy] = useState(false);

  const filters = useMemo(
    () =>
      Object.fromEntries(
        FILTER_KEYS.map((k) => [k, params.get(k)?.trim() || undefined]),
      ) as Record<(typeof FILTER_KEYS)[number], string | undefined>,
    [params],
  );

  const load = useCallback(async () => {
    if (!appId) return;
    setError(null);
    try {
      const resp = await api.contentDrilldown(appId, filters);
      setItems(resp.items);
      setTotal(resp.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, filters]);

  const loadTrace = useCallback(
    async (contentId: string) => {
      if (!appId) return;
      setTraceLoading(true);
      setTraceError(null);
      try {
        const resp = await api.contentTrace(appId, contentId);
        setTrace(resp);
      } catch (e) {
        setTrace(null);
        setTraceError(e instanceof Error ? e.message : String(e));
      } finally {
        setTraceLoading(false);
      }
    },
    [appId],
  );

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    setSearchDraft(Object.fromEntries(FILTER_KEYS.map((k) => [k, params.get(k) ?? ""])) as typeof searchDraft);
  }, [params]);

  useEffect(() => {
    const cid = params.get("content_id");
    if (cid && cid !== selectedId) {
      setSelectedId(cid);
      void loadTrace(cid);
    }
  }, [params, selectedId, loadTrace]);

  function applySearch(e: React.FormEvent) {
    e.preventDefault();
    const next = new URLSearchParams(params);
    for (const key of FILTER_KEYS) {
      const value = searchDraft[key].trim();
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next);
    setSelectedId(null);
    setTrace(null);
  }

  function clearFilters() {
    setParams({});
    setSelectedId(null);
    setTrace(null);
  }

  function openTrace(contentId: string) {
    setSelectedId(contentId);
    void loadTrace(contentId);
  }

  async function handleExportCsv() {
    if (!appId) return;
    setExportBusy(true);
    setError(null);
    try {
      const blob = await api.downloadContentCsv(appId, filters);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `content_${appId}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setExportBusy(false);
    }
  }

  const activeFilters = Object.entries(filters).filter(([, v]) => v);

  if (!appId) {
    return <p className="muted">请先选择接入 App。</p>;
  }

  return (
    <PageShell
      title="内容明细"
      tip="按时间、场景、命中策略/规则等多维检索；点击行查看 Case 处置时间线与操作日志。平台/业务负责人可在人员管理中授予「修正内容治理结论」权限。"
      actions={
        <>
          {activeFilters.length ? (
            <button type="button" onClick={clearFilters}>
              清除筛选
            </button>
          ) : null}
          <button type="button" disabled={exportBusy} onClick={() => void handleExportCsv()}>
            {exportBusy ? "导出中…" : "导出 CSV"}
          </button>
          <button type="button" onClick={() => void load()}>
            刷新
          </button>
        </>
      }
    >
      <form className="search-form content-drill-filters" onSubmit={applySearch}>
        <input
          type="search"
          placeholder="关键词（摘要 / ID / 作者 / trace）"
          value={searchDraft.q}
          onChange={(e) => setSearchDraft((s) => ({ ...s, q: e.target.value }))}
        />
        <input
          placeholder="内容 ID"
          value={searchDraft.content_id}
          onChange={(e) => setSearchDraft((s) => ({ ...s, content_id: e.target.value }))}
        />
        <input
          placeholder="业务 ID"
          value={searchDraft.biz_content_id}
          onChange={(e) => setSearchDraft((s) => ({ ...s, biz_content_id: e.target.value }))}
        />
        <input
          placeholder="作者"
          value={searchDraft.author_user_id}
          onChange={(e) => setSearchDraft((s) => ({ ...s, author_user_id: e.target.value }))}
        />
        <select value={searchDraft.scene} onChange={(e) => setSearchDraft((s) => ({ ...s, scene: e.target.value }))}>
          <option value="">全部场景</option>
          <option value="post">图文发帖</option>
          <option value="comment">评论</option>
          <option value="ad">广告</option>
        </select>
        <select
          value={searchDraft.governance_decision}
          onChange={(e) => setSearchDraft((s) => ({ ...s, governance_decision: e.target.value }))}
        >
          <option value="">全部决策</option>
          {Object.entries(GOVERNANCE_DECISION_LABELS).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>
        <input
          placeholder="策略包"
          value={searchDraft.policy_bundle}
          onChange={(e) => setSearchDraft((s) => ({ ...s, policy_bundle: e.target.value }))}
        />
        <input
          placeholder="命中规则"
          value={searchDraft.hit_rule_id}
          onChange={(e) => setSearchDraft((s) => ({ ...s, hit_rule_id: e.target.value }))}
        />
        <input
          placeholder="命中策略 ID/名称"
          value={searchDraft.strategy_id}
          onChange={(e) => setSearchDraft((s) => ({ ...s, strategy_id: e.target.value }))}
        />
        <input
          type="date"
          title="起始日期"
          value={searchDraft.created_from}
          onChange={(e) => setSearchDraft((s) => ({ ...s, created_from: e.target.value }))}
        />
        <input
          type="date"
          title="截止日期"
          value={searchDraft.created_to}
          onChange={(e) => setSearchDraft((s) => ({ ...s, created_to: e.target.value }))}
        />
        <button type="submit">检索</button>
      </form>

      {activeFilters.length ? (
        <div className="filter-chips">
          {activeFilters.map(([k, v]) => (
            <span key={k} className="chip">
              {FILTER_LABELS[k] ?? k}: {v}
            </span>
          ))}
        </div>
      ) : null}

      <p className="muted list-meta">共 {total} 条内容</p>
      {error ? <div className="alert error">{error}</div> : null}

      <div className={`content-drill-layout${selectedId ? " has-detail" : ""}`}>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>提交时间</th>
                <th>场景</th>
                <th>作者</th>
                <th>决策</th>
                <th>命中策略</th>
                <th>规则</th>
                <th>摘要</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="muted">
                    暂无数据
                  </td>
                </tr>
              ) : (
                items.map((item) => (
                  <tr
                    key={item.content_id}
                    className={selectedId === item.content_id ? "row-selected" : "row-clickable"}
                    onClick={() => openTrace(item.content_id)}
                  >
                    <td className="mono">{fmtTime(item.created_at)}</td>
                    <td>{queueLabelFor(SCENE_LABELS, item.scene)}</td>
                    <td>{item.author_user_id}</td>
                    <td>{strategyLabelFor(GOVERNANCE_DECISION_LABELS, item.governance_decision ?? "")}</td>
                    <td>{item.strategy_name ?? item.strategy_id ?? "—"}</td>
                    <td className="mono">{item.hit_rule_id ?? "—"}</td>
                    <td className="reason">{item.text_preview || "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {selectedId ? (
          <ContentCasePanel
            appId={appId}
            contentId={selectedId}
            trace={trace}
            loading={traceLoading}
            error={traceError}
            canEdit={canEditContent}
            onClose={() => {
              setSelectedId(null);
              setTrace(null);
            }}
            onPatched={() => {
              void load();
              void loadTrace(selectedId);
            }}
          />
        ) : null}
      </div>
    </PageShell>
  );
}
