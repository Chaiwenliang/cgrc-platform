import { useCallback, useEffect, useState } from "react";
import { PageShell } from "../components/PageShell";
import { api, type WebhookDeliveryItem } from "../api/client";
import { useAppContext } from "../context";

const STATUS_OPTIONS = ["", "failed", "succeeded", "pending"];

export function WebhookDeliveriesPage() {
  const { appId } = useAppContext();
  const [items, setItems] = useState<WebhookDeliveryItem[]>([]);
  const [status, setStatus] = useState("failed");
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!appId) return;
    setError(null);
    try {
      const resp = await api.webhookDrilldown(appId, status || undefined);
      setItems(resp.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId, status]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleRetry(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await api.retryWebhookDelivery(id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <PageShell
      title="Webhook 投递明细"
      tip="治理/处罚/申诉等事件完成后向业务 Webhook 推送的记录。失败表示业务未成功接收，可重试。"
      actions={
        <>
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            {STATUS_OPTIONS.map((s) => (
              <option key={s || "all"} value={s}>
                {s || "全部状态"}
              </option>
            ))}
          </select>
          <button type="button" onClick={() => void load()}>
            刷新
          </button>
        </>
      }
    >
      {error ? <div className="alert error">{error}</div> : null}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>时间</th>
              <th>事件</th>
              <th>状态</th>
              <th>重试</th>
              <th>错误</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={6} className="muted">
                  暂无投递记录（提交内容并完成治理后可产生）
                </td>
              </tr>
            ) : (
              items.map((item) => (
                <tr key={item.id}>
                  <td className="mono">{item.created_at ? new Date(item.created_at).toLocaleString() : "—"}</td>
                  <td className="mono">{item.event_type}</td>
                  <td>
                    <span className={`badge status-${item.status}`}>{item.status}</span>
                  </td>
                  <td>{item.attempts}</td>
                  <td className="reason">{item.last_error ?? "—"}</td>
                  <td>
                    {item.status === "failed" ? (
                      <button type="button" disabled={busyId === item.id} onClick={() => void handleRetry(item.id)}>
                        重试
                      </button>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </PageShell>
  );
}
