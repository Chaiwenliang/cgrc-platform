import { Fragment, FormEvent, useCallback, useEffect, useState } from "react";
import { CollapsibleCreateSection } from "../components/CollapsibleCreateSection";
import { LabelWithTip } from "../components/HelpTip";
import { PageShell } from "../components/PageShell";
import { api, type WordlistDrilldown, type WordlistItem } from "../api/client";
import { useAppContext } from "../context";
import { PAGE_TIPS } from "../lib/governance-intent";
import { DEMO_SEED_LABEL } from "../lib/demo-seed";

function parseWords(text: string): string[] {
  return text
    .split(/[\n,，;；]+/)
    .map((w) => w.trim())
    .filter(Boolean);
}

export function WordlistsPage() {
  const { appId, demoSeedEnabled } = useAppContext();
  const [items, setItems] = useState<WordlistItem[]>([]);
  const [stats, setStats] = useState<WordlistDrilldown | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    list_key: "",
    display_name: "",
    description: "",
    wordsText: "",
    enabled: true,
  });

  const load = useCallback(async () => {
    if (!appId) return;
    setError(null);
    try {
      const [lists, drill] = await Promise.all([
        api.listWordlists(appId),
        api.wordlistDrilldown(appId).catch(() => null),
      ]);
      setItems(lists.items);
      setStats(drill);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [appId]);

  useEffect(() => {
    void load();
  }, [load]);

  const refsByKey = new Map((stats?.items ?? []).map((row) => [row.list_key, row.strategy_refs]));

  async function handleSeed() {
    if (!appId) return;
    setError(null);
    try {
      const r = await api.seedDemoWordlists(appId);
      alert(r.created > 0 ? `已创建 ${r.created} 个演示词表` : "演示词表已存在");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!appId) return;
    setError(null);
    try {
      const words = parseWords(form.wordsText);
      if (words.length === 0) {
        setError("请至少填写一个词条");
        return;
      }
      await api.createWordlist({
        app_id: appId,
        list_key: form.list_key.trim(),
        display_name: form.display_name.trim(),
        description: form.description.trim() || undefined,
        words,
        enabled: form.enabled,
      });
      setForm({ list_key: "", display_name: "", description: "", wordsText: "", enabled: true });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function handleDelete(id: string) {
    if (!confirm("确认删除该词表？")) return;
    setError(null);
    try {
      await api.deleteWordlist(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  if (!appId) {
    return <p className="muted">请先选择接入 App。</p>;
  }

  return (
    <PageShell
      title="词库管理"
      tip={PAGE_TIPS.wordlists}
      actions={
        <>
          {demoSeedEnabled ? (
            <button type="button" onClick={() => void handleSeed()}>
              {DEMO_SEED_LABEL}（词表）
            </button>
          ) : null}
          <button type="button" onClick={() => void load()}>
            刷新
          </button>
        </>
      }
    >

      {stats ? (
        <div className="stat-grid compact">
          <div className="stat-card">
            <div className="stat-label">词库总数</div>
            <div className="stat-value">{stats.total}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">启用词库</div>
            <div className="stat-value">{stats.enabled}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">词条合计</div>
            <div className="stat-value">{stats.total_words}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">被策略引用</div>
            <div className="stat-value">{stats.referenced}</div>
          </div>
        </div>
      ) : null}

      {error ? <div className="alert error">{error}</div> : null}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Key</th>
              <th>名称</th>
              <th>词条数</th>
              <th>状态</th>
              <th>策略引用</th>
              <th>词条预览</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={7} className="muted">
                  {demoSeedEnabled
                    ? `暂无词表，请新建或点击工具栏「${DEMO_SEED_LABEL}（词表）」`
                    : "暂无词表，请展开下方「+ 新建词表」"}
                </td>
              </tr>
            ) : (
              items.map((item) => {
                const refs = refsByKey.get(item.list_key) ?? [];
                const expanded = expandedId === item.id;
                return (
                  <Fragment key={item.id}>
                    <tr>
                      <td className="mono">{item.list_key}</td>
                      <td>{item.display_name}</td>
                      <td>{item.words.length}</td>
                      <td>{item.enabled ? "启用" : "停用"}</td>
                      <td className="reason">{refs.length ? refs.join("、") : "—"}</td>
                      <td className="reason">
                        {item.words.slice(0, 6).join("、")}
                        {item.words.length > 6 ? "…" : ""}
                      </td>
                      <td className="actions">
                        <button type="button" onClick={() => setExpandedId(expanded ? null : item.id)}>
                          {expanded ? "收起" : "展开"}
                        </button>
                        <button type="button" className="danger" onClick={() => void handleDelete(item.id)}>
                          删除
                        </button>
                      </td>
                    </tr>
                    {expanded ? (
                      <tr className="sub-row">
                        <td colSpan={7} className="reason">
                          {item.words.join("、") || "（空）"}
                        </td>
                      </tr>
                    ) : null}
                  </Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      <CollapsibleCreateSection
        title="新建词表"
        tip="list_key 供策略引用；词条每行一个或逗号分隔。启用后参与机审匹配。"
        wide
        submitLabel="创建词表"
        onSubmit={handleCreate}
      >
        <label>
          词表 Key
          <input
            value={form.list_key}
            onChange={(e) => setForm((s) => ({ ...s, list_key: e.target.value }))}
            placeholder="block_words"
            pattern="[a-z][a-z0-9_]*"
            required
          />
        </label>
        <label>
          显示名称
          <input
            value={form.display_name}
            onChange={(e) => setForm((s) => ({ ...s, display_name: e.target.value }))}
            placeholder="拦截词表"
            required
          />
        </label>
        <label>
          说明
          <input
            value={form.description}
            onChange={(e) => setForm((s) => ({ ...s, description: e.target.value }))}
            placeholder="可选"
          />
        </label>
        <label>
          词条（每行一个，或用逗号分隔）
          <textarea
            className="code-input"
            rows={6}
            value={form.wordsText}
            onChange={(e) => setForm((s) => ({ ...s, wordsText: e.target.value }))}
            placeholder={"spam\n违规\nblockedword"}
            required
          />
          <span className="muted small">创建后可在列表中「展开」查看全部词条；策略规则通过 list_key 引用本词表。</span>
        </label>
        <label className="checkbox-inline">
          <input
            type="checkbox"
            checked={form.enabled}
            onChange={(e) => setForm((s) => ({ ...s, enabled: e.target.checked }))}
          />
          <LabelWithTip tip="停用后策略仍可能引用该 key，但机审匹配将不再使用此词表。">启用词表</LabelWithTip>
        </label>
      </CollapsibleCreateSection>
    </PageShell>
  );
}
