import { useCallback, useEffect, useState } from "react";
import { PageShell } from "../components/PageShell";
import { api, type AuditLogItem } from "../api/client";
import { useAppContext } from "../context";

const ENTITY_TYPES = ["", "content", "review", "appeal", "strategy", "app", "governance_standard"];

const ACTION_OPTIONS = [
  "",
  "review_claim",
  "review_decide",
  "appeal_claim",
  "appeal_decide",
  "standard_create",
  "standard_update",
  "standard_deprecate",
  "standard_delete",
  "standard_version_create",
  "standard_version_update",
  "standard_version_submit",
  "standard_version_activate",
];

const ACTION_LABELS: Record<string, string> = {
  review_claim: "人审认领",
  review_decide: "人审裁定",
  appeal_claim: "申诉认领",
  appeal_decide: "申诉裁定",
  standard_create: "创建标准",
  standard_update: "更新标准",
  standard_deprecate: "废止标准",
  standard_delete: "删除标准",
  standard_version_create: "新建版本",
  standard_version_update: "更新版本",
  standard_version_submit: "提交确认",
  standard_version_activate: "发布生效",
};

const ENTITY_LABELS: Record<string, string> = {
  content: "内容",
  review: "人审",
  appeal: "申诉",
  strategy: "策略",
  app: "应用",
  governance_standard: "治理标准",
};

export function AuditLogsPage() {
  const { appId } = useAppContext();
  const [items, setItems] = useState<AuditLogItem[]>([]);
  const [total, setTotal] = useState(0);
  const [entityType, setEntityType] = useState("");
  const [action, setAction] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [searchDraft, setSearchDraft] = useState({
    q: "",
    entity_id: "",
    operator_id: "",
  });
  const [applied, setApplied] = useState({
    q: "",
    entity_id: "",
    operator_id: "",
  });

  const load = useCallback(async () => {
    if (!appId) return;
    setError(null);
    try {
      const resp = await api.auditLogs(appId, {
        entity_type: entityType || undefined,
        entity_id: applied.entity_id || undefined,
        action: action || undefined,
        operator_id: applied.operator_id || undefined,
        q: applied.q || undefined,
      });
      setItems(resp.items);
      setTotal(resp.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, entityType, action, applied]);

  useEffect(() => {
    void load();
  }, [load]);

  function applySearch(e: React.FormEvent) {
    e.preventDefault();
    setApplied({
      q: searchDraft.q.trim(),
      entity_id: searchDraft.entity_id.trim(),
      operator_id: searchDraft.operator_id.trim(),
    });
  }

  function clearSearch() {
    setSearchDraft({ q: "", entity_id: "", operator_id: "" });
    setApplied({ q: "", entity_id: "", operator_id: "" });
    setEntityType("");
    setAction("");
  }

  if (!appId) {
    return <p className="muted">请先选择接入 App。</p>;
  }

  return (
    <PageShell
      title="操作审计日志"
      tip="记录人审/申诉认领与裁定等关键操作。支持按关键词、实体 ID、操作人检索。"
      actions={
        <>
          <select value={entityType} onChange={(e) => setEntityType(e.target.value)}>
            {ENTITY_TYPES.map((t) => (
              <option key={t || "all"} value={t}>
                {t ? (ENTITY_LABELS[t] ?? t) : "全部实体"}
              </option>
            ))}
          </select>
          <select value={action} onChange={(e) => setAction(e.target.value)}>
            {ACTION_OPTIONS.map((a) => (
              <option key={a || "all"} value={a}>
                {a ? (ACTION_LABELS[a] ?? a) : "全部操作"}
              </option>
            ))}
          </select>
          <button type="button" onClick={() => void load()}>
            刷新
          </button>
        </>
      }
    >

      <form className="search-form" onSubmit={applySearch}>
        <input
          type="search"
          placeholder="关键词（摘要 / 操作 / 实体 / detail）"
          value={searchDraft.q}
          onChange={(e) => setSearchDraft((s) => ({ ...s, q: e.target.value }))}
        />
        <input
          placeholder="实体 ID"
          value={searchDraft.entity_id}
          onChange={(e) => setSearchDraft((s) => ({ ...s, entity_id: e.target.value }))}
        />
        <input
          placeholder="操作人 ID / 姓名"
          value={searchDraft.operator_id}
          onChange={(e) => setSearchDraft((s) => ({ ...s, operator_id: e.target.value }))}
        />
        <button type="submit">检索</button>
        {applied.q || applied.entity_id || applied.operator_id || entityType || action ? (
          <button type="button" onClick={clearSearch}>
            清除
          </button>
        ) : null}
      </form>

      <p className="muted list-meta">共 {total} 条日志</p>
      {error ? <div className="alert error">{error}</div> : null}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>时间</th>
              <th>操作</th>
              <th>实体</th>
              <th>操作人</th>
              <th>摘要</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={5} className="muted">
                  暂无日志
                </td>
              </tr>
            ) : (
              items.map((item) => (
                <tr key={item.id}>
                  <td className="mono">{item.created_at ? new Date(item.created_at).toLocaleString() : "—"}</td>
                  <td title={item.action}>{ACTION_LABELS[item.action] ?? item.action}</td>
                  <td className="mono" title={item.entity_id}>
                    {(ENTITY_LABELS[item.entity_type] ?? item.entity_type)}/{item.entity_id.slice(0, 8)}…
                  </td>
                  <td>{item.operator_name ?? item.operator_id}</td>
                  <td>{item.summary ?? "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </PageShell>
  );
}
