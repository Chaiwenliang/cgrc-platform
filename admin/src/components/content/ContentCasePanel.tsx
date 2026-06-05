import { FormEvent, useEffect, useState } from "react";
import { SectionTitle } from "../HelpTip";
import { api, type ContentTracePayload } from "../../api/client";
import { formatAuditAction, formatAuditOperator } from "../../lib/content-audit-labels";
import { TIMELINE_KIND_LABEL, fmtTimelineTime, timelineDetailLines } from "../../lib/governance-timeline";
import { queueLabelFor, SCENE_LABELS } from "../../lib/queue-labels";
import { GOVERNANCE_DECISION_LABELS, strategyLabelFor } from "../../lib/strategy-labels";

type Props = {
  appId: string;
  contentId: string;
  trace: ContentTracePayload | null;
  loading: boolean;
  error: string | null;
  canEdit: boolean;
  onClose: () => void;
  onPatched: () => void;
};

function fmtTime(value?: string) {
  if (!value) return "—";
  return value.slice(0, 19).replace("T", " ");
}

export function ContentCasePanel({
  appId,
  contentId,
  trace,
  loading,
  error,
  canEdit,
  onClose,
  onPatched,
}: Props) {
  const content = trace?.content ?? {};
  const resolution =
    content.governance_resolution && typeof content.governance_resolution === "object"
      ? (content.governance_resolution as Record<string, unknown>)
      : null;

  const [editOpen, setEditOpen] = useState(false);
  const [patchBusy, setPatchBusy] = useState(false);
  const [patchError, setPatchError] = useState<string | null>(null);
  const [patchForm, setPatchForm] = useState({
    governance_decision: "pass",
    public_visibility: "visible",
    exposure_tier: "L1_cold",
    note: "",
  });

  useEffect(() => {
    if (!trace?.content) return;
    const c = trace.content;
    setPatchForm({
      governance_decision: String(c.governance_decision ?? "pass"),
      public_visibility: String(c.public_visibility ?? "visible"),
      exposure_tier: String(c.exposure_tier ?? "L1_cold"),
      note: "",
    });
  }, [trace?.content]);

  async function handlePatch(e: FormEvent) {
    e.preventDefault();
    setPatchBusy(true);
    setPatchError(null);
    try {
      await api.patchContentGovernance(contentId, {
        app_id: appId,
        governance_decision: patchForm.governance_decision,
        public_visibility: patchForm.public_visibility,
        exposure_tier: patchForm.exposure_tier,
        note: patchForm.note.trim() || undefined,
      });
      setEditOpen(false);
      onPatched();
    } catch (err) {
      setPatchError(err instanceof Error ? err.message : String(err));
    } finally {
      setPatchBusy(false);
    }
  }

  const dispositionLogs = (trace?.audit_logs ?? []).filter((log) =>
    ["review_decide", "review_claim", "content_governance_patch"].includes(log.action),
  );

  return (
    <aside className="trace-panel content-case-panel">
      <div className="trace-panel-header">
        <h2>Case 详情</h2>
        <button type="button" onClick={onClose}>
          关闭
        </button>
      </div>

      {loading ? <p className="muted">加载中…</p> : null}
      {error ? <div className="alert error">{error}</div> : null}

      {trace ? (
        <>
          <section className="content-case-summary">
            <p className="content-case-preview">{String(content.text_preview ?? content.text ?? "—")}</p>
            <dl className="trace-meta content-case-meta">
              <div>
                <dt>场景</dt>
                <dd>{queueLabelFor(SCENE_LABELS, String(content.scene ?? ""))}</dd>
              </div>
              <div>
                <dt>作者</dt>
                <dd>{String(content.author_user_id ?? "—")}</dd>
              </div>
              <div>
                <dt>治理结论</dt>
                <dd>{strategyLabelFor(GOVERNANCE_DECISION_LABELS, String(content.governance_decision ?? ""))}</dd>
              </div>
              <div>
                <dt>可见性</dt>
                <dd>{String(content.public_visibility ?? "—")}</dd>
              </div>
              <div>
                <dt>命中规则</dt>
                <dd className="mono">{String(content.hit_rule_id ?? "—")}</dd>
              </div>
              <div>
                <dt>策略包</dt>
                <dd className="mono">{String(content.policy_bundle ?? "—")}</dd>
              </div>
              {resolution ? (
                <>
                  <div>
                    <dt>生效策略</dt>
                    <dd>{String(resolution.strategy_name ?? resolution.strategy_id ?? "—")}</dd>
                  </div>
                  <div>
                    <dt>人审队列</dt>
                    <dd className="mono">{String(resolution.review_queue_key ?? "—")}</dd>
                  </div>
                </>
              ) : null}
              <div>
                <dt>提交时间</dt>
                <dd className="mono">{fmtTime(String(content.created_at ?? ""))}</dd>
              </div>
            </dl>
          </section>

          <SectionTitle
            title="处置时间线"
            as="h3"
            tip="从提交到当前状态的关键步骤；含机审、人审与人工修正。"
          />
          {trace.timeline.length === 0 ? (
            <p className="muted empty-hint">暂无链路事件</p>
          ) : (
            <ol className="content-case-timeline">
              {trace.timeline.map((ev, idx) => {
                const lines = timelineDetailLines(ev);
                return (
                  <li key={`${ev.at}-${ev.kind}-${idx}`} className={`content-case-timeline-item kind-${ev.kind}`}>
                    <div className="content-case-timeline-head">
                      <span className="timeline-kind">{TIMELINE_KIND_LABEL[ev.kind] ?? ev.kind}</span>
                      <time className="timeline-at mono">{fmtTimelineTime(ev.at)}</time>
                    </div>
                    <div className="content-case-timeline-title">{ev.title}</div>
                    {lines.length ? (
                      <ul className="content-case-timeline-detail">
                        {lines.map((line) => (
                          <li key={line}>{line}</li>
                        ))}
                      </ul>
                    ) : null}
                  </li>
                );
              })}
            </ol>
          )}

          <SectionTitle title="处置日志" as="h3" tip="谁做了什么操作：认领、裁定、人工修正等。" />
          {dispositionLogs.length === 0 ? (
            <p className="muted empty-hint">暂无处置操作记录</p>
          ) : (
            <ul className="content-case-audit-list">
              {dispositionLogs.map((log) => (
                <li key={log.id} className="content-case-audit-item">
                  <div className="content-case-audit-head">
                    <strong>{formatAuditAction(log.action)}</strong>
                    <time className="mono muted small">{fmtTime(log.created_at)}</time>
                  </div>
                  <p className="muted small">{log.summary ?? "—"}</p>
                  <p className="content-case-audit-operator">操作人：{formatAuditOperator(log)}</p>
                </li>
              ))}
            </ul>
          )}

          {canEdit ? (
            <div className="content-case-edit">
              {!editOpen ? (
                <button type="button" onClick={() => setEditOpen(true)}>
                  修正治理结论
                </button>
              ) : (
                <form className="content-case-edit-form panel-inner" onSubmit={(e) => void handlePatch(e)}>
                  <SectionTitle
                    title="人工修正"
                    as="h4"
                    tip="仅平台管理员或具备「修正内容治理结论」权限的业务负责人可用。"
                  />
                  <label>
                    治理结论
                    <select
                      value={patchForm.governance_decision}
                      onChange={(e) => setPatchForm((f) => ({ ...f, governance_decision: e.target.value }))}
                    >
                      {Object.entries(GOVERNANCE_DECISION_LABELS).map(([k, label]) => (
                        <option key={k} value={k}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    公众可见性
                    <select
                      value={patchForm.public_visibility}
                      onChange={(e) => setPatchForm((f) => ({ ...f, public_visibility: e.target.value }))}
                    >
                      <option value="visible">visible · 可见</option>
                      <option value="hidden">hidden · 隐藏</option>
                      <option value="under_review">under_review · 审核中</option>
                      <option value="demoted">demoted · 降权</option>
                      <option value="folded">folded · 折叠</option>
                    </select>
                  </label>
                  <label>
                    曝光层级
                    <select
                      value={patchForm.exposure_tier}
                      onChange={(e) => setPatchForm((f) => ({ ...f, exposure_tier: e.target.value }))}
                    >
                      <option value="L0_zero">L0_zero</option>
                      <option value="L1_cold">L1_cold</option>
                      <option value="L2_normal">L2_normal</option>
                      <option value="L_neg_demote">L_neg_demote</option>
                    </select>
                  </label>
                  <label>
                    修正说明
                    <textarea
                      rows={2}
                      value={patchForm.note}
                      onChange={(e) => setPatchForm((f) => ({ ...f, note: e.target.value }))}
                      placeholder="为何修正、依据哪条标准…"
                    />
                  </label>
                  {patchError ? <div className="alert error">{patchError}</div> : null}
                  <div className="content-case-edit-actions">
                    <button type="submit" className="primary" disabled={patchBusy}>
                      {patchBusy ? "保存中…" : "保存修正"}
                    </button>
                    <button type="button" disabled={patchBusy} onClick={() => setEditOpen(false)}>
                      取消
                    </button>
                  </div>
                </form>
              )}
            </div>
          ) : null}
        </>
      ) : null}
    </aside>
  );
}
