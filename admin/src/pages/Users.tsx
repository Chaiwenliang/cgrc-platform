import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { CollapsibleCreateSection } from "../components/CollapsibleCreateSection";
import { PageShell } from "../components/PageShell";
import { LabelWithTip } from "../components/HelpTip";
import { PermissionPicker } from "../components/PermissionPicker";
import { api, type PermissionCatalogItem, type ReviewerAccount } from "../api/client";
import { useAppContext } from "../context";
import {
  effectivePermissionKeys,
  formatPermissionSummary,
  groupCatalog,
  roleDefaultPermissions,
} from "../lib/permission-labels";

const ROLES = [
  { value: "platform_admin", label: "平台管理员", tip: "全平台 App 与全部权限；app_ids 留空。" },
  { value: "app_admin", label: "业务管理员", tip: "管理指定 App 的策略、队列、标准、模型配置等。" },
  { value: "supervisor", label: "主管", tip: "查看与处理人审/申诉，无策略与配置写权限。" },
  { value: "reviewer", label: "审核员", tip: "仅认领与裁定分配队列内的人审/申诉任务。" },
];

const BATCH_PLACEHOLDER = `[
  {"reviewer_id": "biz-admin", "display_name": "业务负责人", "role": "app_admin", "app_ids": ["app_demo"]},
  {"reviewer_id": "reviewer-1", "display_name": "审核员甲", "role": "reviewer", "app_ids": ["app_demo"], "queue_keys": ["review_post_default"]}
]`;

const ROLE_LABELS: Record<string, string> = Object.fromEntries(ROLES.map((r) => [r.value, r.label]));

function PermissionBadges({
  catalog,
  role,
  custom,
}: {
  catalog: PermissionCatalogItem[];
  role: string;
  custom: string[] | undefined | null;
}) {
  const keys = effectivePermissionKeys(role, custom);
  const grouped = groupCatalog(catalog);

  if (!custom?.length) {
    return <span className="permission-summary-default">角色默认 · {keys.length} 项</span>;
  }

  return (
    <div className="permission-badges-wrap">
      {grouped.map(({ group, items }) => {
        const active = items.filter((p) => keys.includes(p.key));
        if (!active.length) return null;
        return (
          <div key={group} className="permission-badge-row">
            <span className="permission-badge-group">{group}</span>
            {active.map((p) => (
              <span key={p.key} className="badge permission-badge">
                {p.label}
              </span>
            ))}
          </div>
        );
      })}
    </div>
  );
}

export function UsersPage() {
  const { operatorProfile, reloadMeta, apps } = useAppContext();
  const [items, setItems] = useState<ReviewerAccount[]>([]);
  const [catalog, setCatalog] = useState<PermissionCatalogItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [batchJson, setBatchJson] = useState(BATCH_PLACEHOLDER);
  const [replaceExisting, setReplaceExisting] = useState(false);
  const [newRole, setNewRole] = useState("reviewer");
  const [customPerms, setCustomPerms] = useState<string[]>([]);

  const appOptions = useMemo(() => apps.map((a) => a.app_key).join(", "), [apps]);
  const selectedRole = ROLES.find((r) => r.value === newRole);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [users, cat] = await Promise.all([api.listReviewers(), api.permissionsCatalog()]);
      setItems(users.items);
      setCatalog(cat.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  if (!operatorProfile?.permission_flags.manage_users) {
    return <p className="muted">需要「用户管理」权限。请联系平台管理员开通。</p>;
  }

  async function handleBatch(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const parsed = JSON.parse(batchJson) as Array<{
        reviewer_id: string;
        display_name: string;
        role?: string;
        app_ids: string[];
        permissions?: string[];
        queue_keys?: string[];
      }>;
      if (!Array.isArray(parsed) || parsed.length === 0) throw new Error("批量 JSON 必须是非空数组");
      const result = await api.batchReviewers(parsed, replaceExisting);
      alert(`导入完成：新增 ${result.created}，更新 ${result.updated}，跳过 ${result.skipped}`);
      await load();
      await reloadMeta();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function handleQuickAdd(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    setError(null);
    try {
      await api.createReviewer({
        reviewer_id: String(fd.get("reviewer_id")),
        display_name: String(fd.get("display_name")),
        role: newRole,
        app_ids: String(fd.get("app_ids") || "")
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        queue_keys: String(fd.get("queue_keys") || "")
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        permissions: customPerms,
      });
      e.currentTarget.reset();
      setCustomPerms([]);
      setNewRole("reviewer");
      await load();
      await reloadMeta();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function handleDelete(id: string) {
    setError(null);
    try {
      await api.deleteReviewer(id);
      await load();
      await reloadMeta();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <PageShell
      title="用户管理"
      tip="四类角色 + 可选自定义权限。数据范围由授权 App/队列控制；权限决定可访问的管理页与操作。"
      actions={
        <button type="button" onClick={() => void load()}>
          刷新
        </button>
      }
    >
      {error ? <div className="alert error">{error}</div> : null}

      <div className="table-wrap">
        <table className="users-table">
          <thead>
            <tr>
              <th>用户 ID</th>
              <th>姓名</th>
              <th>角色</th>
              <th>授权 App</th>
              <th>授权队列</th>
              <th>权限</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={7} className="muted">
                  暂无用户
                </td>
              </tr>
            ) : (
              items.map((item) => (
                <tr key={item.id}>
                  <td className="mono">{item.reviewer_id}</td>
                  <td>{item.display_name}</td>
                  <td>{ROLE_LABELS[item.role] ?? item.role}</td>
                  <td>{item.app_ids.length ? item.app_ids.join(", ") : "全部"}</td>
                  <td>{item.queue_keys?.length ? item.queue_keys.join(", ") : "全部"}</td>
                  <td className="users-perm-cell">
                    <PermissionBadges catalog={catalog} role={item.role} custom={item.permissions} />
                    {item.permissions?.length ? (
                      <span className="muted small users-perm-keys" title={item.permissions.join(", ")}>
                        自定义：{formatPermissionSummary(catalog, item.role, item.permissions)}
                      </span>
                    ) : null}
                  </td>
                  <td>
                    <button type="button" className="danger" onClick={() => void handleDelete(item.id)}>
                      删除
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="collapsible-create-stack">
        <CollapsibleCreateSection
          title="新增用户"
          tip="先选角色与数据范围，再按需微调权限。留空自定义权限则使用角色默认。"
          wide
          submitLabel="添加用户"
          onSubmit={handleQuickAdd}
        >
          <section className="user-form-section">
            <h4 className="user-form-section-title">基本信息</h4>
            <div className="form-row-2">
              <label>
                <LabelWithTip tip="登录标识，全局唯一，建议英文 slug">用户 ID</LabelWithTip>
                <input name="reviewer_id" required placeholder="user-001" pattern="[a-zA-Z0-9_-]+" />
              </label>
              <label>
                姓名
                <input name="display_name" required placeholder="张三" />
              </label>
            </div>
            <label>
              <LabelWithTip tip={selectedRole?.tip ?? ""}>角色</LabelWithTip>
              <select
                value={newRole}
                onChange={(e) => {
                  setNewRole(e.target.value);
                  setCustomPerms([]);
                }}
              >
                {ROLES.map((r) => (
                  <option key={r.value} value={r.value} title={r.tip}>
                    {r.label}
                  </option>
                ))}
              </select>
              <span className="muted small standards-field-hint">
                默认含 {roleDefaultPermissions(newRole).length} 项权限
                {newRole === "platform_admin" ? "（全量）" : ""}
              </span>
            </label>
          </section>

          <section className="user-form-section">
            <h4 className="user-form-section-title">数据范围</h4>
            <p className="muted small user-form-section-desc">
              限制该用户可见的 App 与队列；平台管理员 App 留空表示全平台。
            </p>
            <div className="form-row-2">
              <label>
                <LabelWithTip tip="逗号分隔 app_key；业务/主管/审核员必填至少一个">授权 App</LabelWithTip>
                <input name="app_ids" placeholder={appOptions || "app_demo,app_live"} list="user-app-keys" />
                <datalist id="user-app-keys">
                  {apps.map((a) => (
                    <option key={a.id} value={a.app_key}>
                      {a.display_name}
                    </option>
                  ))}
                </datalist>
              </label>
              <label>
                <LabelWithTip tip="逗号分隔 queue_key；留空表示角色可见 App 下全部队列">授权队列</LabelWithTip>
                <input name="queue_keys" placeholder="review_post_default,appeal_penalty" />
              </label>
            </div>
          </section>

          <section className="user-form-section">
            <h4 className="user-form-section-title">权限覆盖（可选）</h4>
            <PermissionPicker catalog={catalog} role={newRole} value={customPerms} onChange={setCustomPerms} />
          </section>
        </CollapsibleCreateSection>

        <CollapsibleCreateSection
          title="批量录入 / 更新（JSON）"
          tip="JSON 数组批量导入；permissions 字段可覆盖角色默认。"
          wide
          submitLabel="执行批量导入"
          onSubmit={handleBatch}
        >
          <textarea value={batchJson} onChange={(e) => setBatchJson(e.target.value)} rows={8} className="code-input" />
          <label className="checkbox-inline">
            <input type="checkbox" checked={replaceExisting} onChange={(e) => setReplaceExisting(e.target.checked)} />
            已存在时更新（replace_existing）
          </label>
        </CollapsibleCreateSection>
      </div>
    </PageShell>
  );
}
