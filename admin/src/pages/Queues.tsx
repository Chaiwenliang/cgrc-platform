import { FormEvent, useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { CollapsibleCreateSection } from "../components/CollapsibleCreateSection";
import { LabelWithTip } from "../components/HelpTip";
import { PageShell } from "../components/PageShell";
import {
  EMPTY_QUEUE_MATCH_DRAFT,
  QueueMatchFields,
  queueMatchDraftFromRecord,
  resolveQueueMatchPayload,
  type QueueMatchDraft,
} from "../components/QueueMatchFields";
import { StandardReferencesPanel } from "../components/standards/StandardReferencesPanel";
import { api, type GovernanceStandardListItem, type QueueConfig } from "../api/client";
import { useAppContext } from "../context";
import { PAGE_TIPS } from "../lib/governance-intent";
import { DEMO_SEED_LABEL } from "../lib/demo-seed";
import {
  formatBundleList,
  formatSceneList,
  formatStatusList,
  QUEUE_FIELD_HINTS,
  QUEUE_KIND_LABELS,
  queueLabelFor,
} from "../lib/queue-labels";
import { findStandardsForQueue } from "../lib/standard-references";
import { formatBundleNote } from "../lib/strategy-labels";

function QueueFieldLabel({ children, hintKey }: { children: ReactNode; hintKey: keyof typeof QUEUE_FIELD_HINTS }) {
  const hint = QUEUE_FIELD_HINTS[hintKey];
  return <LabelWithTip tip={hint}>{children}</LabelWithTip>;
}

const EMPTY_BASIC = {
  queueKey: "",
  displayName: "",
  queueKind: "review",
  description: "",
};

export function QueuesPage() {
  const { appId, operatorProfile, demoSeedEnabled } = useAppContext();
  const [searchParams, setSearchParams] = useSearchParams();
  const bundleFilter = searchParams.get("bundle")?.trim() ?? "";
  const [items, setItems] = useState<QueueConfig[]>([]);
  const [standardsCatalog, setStandardsCatalog] = useState<GovernanceStandardListItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [basic, setBasic] = useState(EMPTY_BASIC);
  const [matchDraft, setMatchDraft] = useState<QueueMatchDraft>(EMPTY_QUEUE_MATCH_DRAFT);

  const load = useCallback(async () => {
    if (!appId) return;
    setError(null);
    try {
      const [resp, stdResp] = await Promise.all([
        api.listQueues(appId),
        api.listStandards(appId).catch(() => ({ items: [] as GovernanceStandardListItem[] })),
      ]);
      setItems(resp.items);
      setStandardsCatalog(stdResp.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId]);

  useEffect(() => {
    void load();
  }, [load]);

  function resetForm() {
    setEditingId(null);
    setBasic(EMPTY_BASIC);
    setMatchDraft(EMPTY_QUEUE_MATCH_DRAFT);
    setFormOpen(false);
  }

  function startEdit(item: QueueConfig) {
    setEditingId(item.id);
    setBasic({
      queueKey: item.queue_key,
      displayName: item.display_name,
      queueKind: item.queue_kind,
      description: item.description ?? "",
    });
    setMatchDraft(queueMatchDraftFromRecord(item));
    setFormOpen(true);
  }

  async function handleSeed() {
    if (!appId) return;
    setError(null);
    try {
      const r = await api.seedDemoQueues(appId);
      alert(r.created > 0 ? `已加载 ${r.created} 条演示队列（人审+申诉）` : "演示队列已存在，未重复创建");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!appId) return;
    setError(null);
    const match = resolveQueueMatchPayload(matchDraft);
    try {
      if (editingId) {
        await api.updateQueue(editingId, {
          display_name: basic.displayName.trim(),
          description: basic.description.trim() || undefined,
          ...match,
        });
      } else {
        await api.createQueue({
          app_id: appId,
          queue_key: basic.queueKey.trim(),
          display_name: basic.displayName.trim(),
          queue_kind: basic.queueKind,
          description: basic.description.trim() || undefined,
          ...match,
        });
      }
      resetForm();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function handleDelete(id: string) {
    if (!confirm("确认删除该队列配置？")) return;
    setError(null);
    try {
      await api.deleteQueue(id);
      if (editingId === id) resetForm();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const canManage = operatorProfile?.permission_flags.manage_queues;

  const editingQueue = useMemo(() => items.find((i) => i.id === editingId) ?? null, [items, editingId]);
  const queueStandardRefs = useMemo(
    () => (editingQueue ? findStandardsForQueue(standardsCatalog, editingQueue) : []),
    [standardsCatalog, editingQueue],
  );

  const displayedItems = useMemo(() => {
    if (!bundleFilter) return items;
    return items.filter(
      (q) => !q.match_policy_bundles.length || q.match_policy_bundles.includes(bundleFilter),
    );
  }, [items, bundleFilter]);

  return (
    <PageShell
      title="队列配置"
      tip={PAGE_TIPS.queues}
      actions={
        <>
          {demoSeedEnabled && canManage ? (
            <button type="button" onClick={() => void handleSeed()}>
              {DEMO_SEED_LABEL}（队列）
            </button>
          ) : null}
          <button type="button" onClick={() => void load()}>
            刷新
          </button>
        </>
      }
    >
      {error ? <div className="alert error">{error}</div> : null}

      {bundleFilter ? (
        <div className="alert standards-bundle-filter-banner">
          正在筛选匹配策略包 <code>{bundleFilter}</code>（{formatBundleNote(bundleFilter)}）的队列 · 共 {displayedItems.length} 条
          <button type="button" className="linkish" onClick={() => setSearchParams({})}>
            清除筛选
          </button>
        </div>
      ) : null}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>
                <QueueFieldLabel hintKey="queue_key">标识</QueueFieldLabel>
              </th>
              <th>名称</th>
              <th>类型</th>
              <th>
                <QueueFieldLabel hintKey="match_scenes">匹配场景</QueueFieldLabel>
              </th>
              <th>
                <QueueFieldLabel hintKey="match_policy_bundles">匹配策略包</QueueFieldLabel>
              </th>
              <th>
                <QueueFieldLabel hintKey="match_statuses">匹配状态</QueueFieldLabel>
              </th>
              <th>
                <QueueFieldLabel hintKey="priority">优先级</QueueFieldLabel>
              </th>
              <th>启用</th>
              {canManage ? <th>操作</th> : null}
            </tr>
          </thead>
          <tbody>
            {displayedItems.length === 0 ? (
              <tr>
                <td colSpan={canManage ? 9 : 8} className="muted">
                  {bundleFilter ? `暂无匹配策略包「${bundleFilter}」的队列` : "暂无队列"}
                </td>
              </tr>
            ) : (
              displayedItems.map((item) => (
                <tr
                  key={item.id}
                  className={
                    bundleFilter &&
                    item.match_policy_bundles.length > 0 &&
                    item.match_policy_bundles.includes(bundleFilter)
                      ? "row-highlight"
                      : editingId === item.id
                        ? "row-selected"
                        : undefined
                  }
                >
                  <td className="mono" title={item.queue_key}>
                    {item.queue_key}
                  </td>
                  <td>{item.display_name}</td>
                  <td title={`queue_kind = ${item.queue_kind}`}>
                    {queueLabelFor(QUEUE_KIND_LABELS, item.queue_kind)}
                    <span className="muted small"> · {item.queue_kind}</span>
                  </td>
                  <td className="small" title={item.match_scenes.join(", ") || "不限"}>
                    {formatSceneList(item.match_scenes)}
                  </td>
                  <td className="small" title={item.match_policy_bundles.join(", ") || "不限"}>
                    {formatBundleList(item.match_policy_bundles)}
                  </td>
                  <td className="small" title={item.match_statuses.join(", ") || "不限"}>
                    {formatStatusList(item.match_statuses, item.queue_kind)}
                  </td>
                  <td>{item.priority}</td>
                  <td>
                    <span className={`badge status-${item.enabled ? "active" : "inactive"}`}>{item.enabled ? "启用" : "停用"}</span>
                  </td>
                  {canManage ? (
                    <td className="actions">
                      <button type="button" onClick={() => startEdit(item)}>
                        编辑
                      </button>
                      <button type="button" className="danger" onClick={() => void handleDelete(item.id)}>
                        删除
                      </button>
                    </td>
                  ) : null}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {canManage ? (
        <CollapsibleCreateSection
          title={editingId ? "编辑队列" : "新建队列"}
          tip="可配置匹配场景、策略包、任务状态、优先级与启用状态。不勾选匹配项表示该维度不限。queue_key 创建后不可修改。"
          wide
          submitLabel={editingId ? "保存队列" : "创建队列"}
          open={formOpen}
          onOpenChange={setFormOpen}
          onSubmit={handleSubmit}
        >
          <section className="queue-form-section">
            <h4 className="queue-form-section-title">基本信息</h4>
            {editingId ? (
              <p className="muted small">
                队列标识 <code>{basic.queueKey}</code>（创建后不可改）
              </p>
            ) : (
              <label>
                <QueueFieldLabel hintKey="queue_key">队列标识</QueueFieldLabel>
                <input
                  value={basic.queueKey}
                  onChange={(e) => setBasic((s) => ({ ...s, queueKey: e.target.value }))}
                  required
                  pattern="[a-z][a-z0-9_]*"
                  placeholder="review_custom"
                />
              </label>
            )}
            <label>
              <QueueFieldLabel hintKey="display_name">显示名称</QueueFieldLabel>
              <input
                value={basic.displayName}
                onChange={(e) => setBasic((s) => ({ ...s, displayName: e.target.value }))}
                required
                placeholder="自定义人审"
              />
            </label>
            <label>
              <QueueFieldLabel hintKey="queue_kind">队列类型</QueueFieldLabel>
              <select
                value={basic.queueKind}
                disabled={Boolean(editingId)}
                onChange={(e) => {
                  const queueKind = e.target.value;
                  setBasic((s) => ({ ...s, queueKind }));
                  setMatchDraft((d) => ({ ...d, matchScenes: [], matchStatuses: [] }));
                }}
              >
                <option value="review">人审（review）</option>
                <option value="appeal">申诉（appeal）</option>
              </select>
              {editingId ? <span className="muted small">类型创建后不可修改</span> : null}
            </label>
            <label>
              <QueueFieldLabel hintKey="description">说明</QueueFieldLabel>
              <input
                value={basic.description}
                onChange={(e) => setBasic((s) => ({ ...s, description: e.target.value }))}
                placeholder="可选，管理台展示用"
              />
            </label>
          </section>

          {editingId && editingQueue ? (
            <StandardReferencesPanel
              title="引用本队列的治理标准"
              matches={queueStandardRefs}
              emptyHint="暂无标准绑定此队列。可在标准管理 → 系统关联 → 绑定人审队列 中配置。"
            />
          ) : null}
          <section className="queue-form-section">
            <h4 className="queue-form-section-title">匹配与路由规则</h4>
            <QueueMatchFields
              queueKind={basic.queueKind}
              draft={matchDraft}
              onChange={(patch) => setMatchDraft((d) => ({ ...d, ...patch }))}
            />
          </section>

          {editingId ? (
            <div className="form-actions">
              <button type="button" onClick={resetForm}>
                取消编辑
              </button>
            </div>
          ) : null}
        </CollapsibleCreateSection>
      ) : null}
    </PageShell>
  );
}
