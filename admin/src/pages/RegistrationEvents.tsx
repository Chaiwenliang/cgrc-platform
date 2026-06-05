import { useCallback, useEffect, useState } from "react";
import { PageShell } from "../components/PageShell";
import { SectionPanel } from "../components/SectionPanel";
import { api, type BreakdownBlock, type RegistrationEventItem } from "../api/client";
import { useAppContext } from "../context";

export function RegistrationEventsPage() {
  const { appId } = useAppContext();
  const [items, setItems] = useState<RegistrationEventItem[]>([]);
  const [byDecision, setByDecision] = useState<BreakdownBlock | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!appId) return;
    setError(null);
    try {
      const resp = await api.registrationDrilldown(appId);
      setItems(resp.items);
      setByDecision(resp.by_decision);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <PageShell
      title="注册事件明细"
      tip="业务调用 POST /v1/register/notify 上报的注册完成记录（不含 register/check 预检）。"
      actions={
        <button type="button" onClick={() => void load()}>
          刷新
        </button>
      }
    >
      {error ? <div className="alert error">{error}</div> : null}

      {byDecision && Object.keys(byDecision.counts ?? {}).length > 0 ? (
        <SectionPanel title="决策分布" as="h3" variant="neutral">
          <ul className="breakdown">
            {Object.entries(byDecision.counts).map(([k, v]) => (
              <li key={k}>
                <span>{k}</span>
                <span className="breakdown-metrics">
                  <strong>{v}</strong>
                  <em>{byDecision.percentages?.[k] ?? 0}%</em>
                </span>
              </li>
            ))}
          </ul>
        </SectionPanel>
      ) : null}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>时间</th>
              <th>用户 ID</th>
              <th>决策</th>
              <th>IP</th>
              <th>渠道</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={5} className="muted">
                  暂无注册事件（业务需调用 register/notify 上报）
                </td>
              </tr>
            ) : (
              items.map((item) => (
                <tr key={item.id}>
                  <td className="mono">{item.created_at ? new Date(item.created_at).toLocaleString() : "—"}</td>
                  <td className="mono">{item.user_id}</td>
                  <td>{item.decision ?? "—"}</td>
                  <td className="mono">{item.ip ?? "—"}</td>
                  <td>{item.channel ?? "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </PageShell>
  );
}
